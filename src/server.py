#!/usr/bin/env python3
"""Local, read-only Aesthetics Wiki MCP server (stdio).

Run:  uv run src/server.py          (env AESTHETICS_DB overrides the database path)

Tools: search_aesthetics, get_aesthetic_profile, traverse_aesthetic_graph,
compare_aesthetics, get_moodboard_images, extract_color_palette.

Content comes from the Aesthetics Wiki and is licensed CC BY-SA 3.0; every
result carries the wiki URL so answers can attribute it.
"""
from __future__ import annotations

import difflib
import io
import json
import os
import re
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from mcp.server.fastmcp import FastMCP, Image as McpImage
from PIL import Image as PILImage

import colors
import netsafe
from ingest import EMBED_MODEL, SECTION_ALIASES, slugify

DB_PATH = Path(os.environ.get("AESTHETICS_DB", Path(__file__).resolve().parents[1] / "aesthetics.db"))
ATTRIBUTION = "Aesthetics Wiki contributors, CC BY-SA 3.0 (https://aesthetics.fandom.com)"
RRF_K = 60
PILImage.MAX_IMAGE_PIXELS = 50_000_000     # decompression-bomb guard
MAX_LOCAL_FILE = 25_000_000

INVERSE = {"subgenre": "parent_genre", "preceded_by": "succeeded_by", "succeeded_by": "preceded_by"}
RELATIONS = {"related", "subgenre", "parent_genre", "preceded_by", "succeeded_by", "overlaps"}


# --------------------------------------------------------------------------- db
def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"{p} not found - run `uv run src/ingest.py` first")
    conn = sqlite3.connect(f"file:{p}?mode=ro", uri=True, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TEMP VIEW IF NOT EXISTS nbr AS
        SELECT source_id AS src, target_id AS nid, relation AS rel FROM aesthetic_edges WHERE target_id IS NOT NULL
        UNION ALL
        SELECT target_id, source_id,
               CASE relation WHEN 'subgenre' THEN 'parent_genre' WHEN 'preceded_by' THEN 'succeeded_by'
                             WHEN 'succeeded_by' THEN 'preceded_by' ELSE relation END
        FROM aesthetic_edges WHERE target_id IS NOT NULL""")
    return conn


_conn: sqlite3.Connection | None = None


def auto_download() -> bool:
    return os.environ.get("AESTHETICS_AUTO_DOWNLOAD") == "1"


def db() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        if auto_download():
            import setup_data
            if not DB_PATH.exists():
                raise RuntimeError(setup_data.start(DB_PATH))
            if message := setup_data.update(DB_PATH):
                raise RuntimeError(message)
        _conn = connect()
    return _conn


def resolve(conn: sqlite3.Connection, name: str) -> sqlite3.Row:
    """Find an aesthetic by slug, title, redirect or 'other name'."""
    s = slugify(name)
    row = conn.execute("SELECT * FROM aesthetics WHERE slug=?", (s,)).fetchone()
    if row is None:
        row = conn.execute(
            "SELECT a.* FROM aliases al JOIN aesthetics a ON a.id=al.aesthetic_id WHERE al.alias=?", (s,)
        ).fetchone()
    if row is None:
        near = [r["slug"] for r in conn.execute(
            "SELECT slug FROM aesthetics WHERE slug LIKE ? ORDER BY length(slug) LIMIT 5", (f"%{s}%",))]
        if not near:   # misspelt: closest slugs and aliases
            names = dict(conn.execute("SELECT al.alias, a.slug FROM aliases al JOIN aesthetics a ON a.id=al.aesthetic_id "
                                      "UNION ALL SELECT slug, slug FROM aesthetics"))
            near = list(dict.fromkeys(names[m] for m in difflib.get_close_matches(s, names, n=5, cutoff=0.75)))
        hint = f" Did you mean: {', '.join(near)}?" if near else " Try search_aesthetics."
        raise ValueError(f"No aesthetic '{name}'.{hint}")
    return row


def _j(row: sqlite3.Row, col: str) -> list[str]:
    return json.loads(row[col] or "[]")


# --------------------------------------------------------------------------- search
# Filler words that match nearly every article and drown the words that describe a vibe.
STOPWORDS = frozenset("""a an and are as at by for from in into is it its like of on or some something that the
their this to very with aber als am an auf aus bei das dem den der des die ein eine einem einen einer für im in
ist mit nach oder sehr so und viel vom von wie zu zum zur""".split())


def fts_query(q: str) -> str:
    """Turn arbitrary user text into a safe FTS5 MATCH expression (OR of quoted tokens)."""
    tokens = re.findall(r"\w+", q, flags=re.UNICODE)
    tokens = ([t for t in tokens if t.lower() not in STOPWORDS] or tokens)[:12]
    return " OR ".join(f'"{t}"' for t in tokens)


_embedder: Any = False   # False = not tried yet, None = unavailable


def _semantic_ready(conn: sqlite3.Connection) -> bool:
    global _embedder
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='chunks_vec'").fetchone():
        return False
    if _embedder is False:
        try:
            import sqlite_vec
            from sentence_transformers import SentenceTransformer
            conn.enable_load_extension(True)
            sqlite_vec.load(conn)
            conn.enable_load_extension(False)
            _embedder = SentenceTransformer(EMBED_MODEL, device="cpu")
        except Exception:   # optional extra missing -> FTS-only
            _embedder = None
    return _embedder is not None


def _vec_candidates(conn: sqlite3.Connection, query: str, n: int) -> list[int]:
    import sqlite_vec
    vec = _embedder.encode([f"query: {query}"], normalize_embeddings=True)[0]
    rows = conn.execute("SELECT rowid FROM chunks_vec WHERE embedding MATCH ? AND k = ? ORDER BY distance",
                        (sqlite_vec.serialize_float32(vec.tolist()), n)).fetchall()
    return [r[0] for r in rows]


def _filter_ids(conn: sqlite3.Connection, decade: str | None, color: str | None, category: str | None) -> list[int]:
    def has(needle: str | None, values: list[str]) -> bool:
        return not needle or any(needle.lower() in v.lower() for v in values)

    return [a["id"] for a in conn.execute("SELECT id, decade, colors_json, categories_json FROM aesthetics")
            if has(decade, [a["decade"] or ""]) and has(color, _j(a, "colors_json"))
            and has(category, _j(a, "categories_json"))]


def search(conn: sqlite3.Connection, query: str, decade: str | None = None, color: str | None = None,
           category: str | None = None, limit: int = 5, semantic: bool = True) -> list[dict]:
    limit = max(1, min(int(limit), 25))
    filtered = bool(decade or color or category)
    n = 200 if filtered else 60

    # Filter before ranking, so a match far down the list is not cut off.
    allowed = json.dumps(_filter_ids(conn, decade, color, category)) if filtered else None

    ranks: dict[str, dict[int, int]] = {"fts": {}, "semantic": {}}
    q = fts_query(query)
    if q:
        rows = conn.execute(
            "SELECT f.rowid FROM chunks_fts f JOIN chunks c ON c.id = f.rowid WHERE chunks_fts MATCH ?1 "
            "AND (?2 IS NULL OR c.aesthetic_id IN (SELECT value FROM json_each(?2))) "
            "ORDER BY bm25(chunks_fts, 4.0, 1.0) LIMIT ?3", (q, allowed, n)
        ).fetchall()
        ranks["fts"] = {r[0]: i for i, r in enumerate(rows)}
    elif filtered:   # no words to rank by: the aesthetics most articles link to come first
        rows = conn.execute(
            "SELECT MIN(c.id) FROM chunks c WHERE c.aesthetic_id IN (SELECT value FROM json_each(?)) GROUP BY c.aesthetic_id "
            "ORDER BY (SELECT COUNT(*) FROM aesthetic_edges e WHERE e.target_id = c.aesthetic_id) DESC, c.aesthetic_id LIMIT ?",
            (allowed, n)).fetchall()
        ranks["filter"] = {r[0]: i for i, r in enumerate(rows)}
    if semantic and query.strip() and _semantic_ready(conn):
        ranks["semantic"] = {cid: i for i, cid in enumerate(_vec_candidates(conn, query, n))}

    # Reciprocal Rank Fusion over chunks (k = 60)
    fused: dict[int, float] = {}
    for table in ranks.values():
        for cid, rank in table.items():
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
    if not fused:
        return []

    marks = ",".join("?" * len(fused))
    chunks = {r["id"]: r for r in conn.execute(
        f"SELECT id, aesthetic_id, section, text FROM chunks WHERE id IN ({marks})", list(fused))}
    per_aesthetic: dict[int, list[tuple[float, int]]] = {}
    for cid, score in fused.items():
        per_aesthetic.setdefault(chunks[cid]["aesthetic_id"], []).append((score, cid))

    scored = []
    for aid, items in per_aesthetic.items():
        items.sort(reverse=True)
        total = sum(s * w for (s, _), w in zip(items[:3], (1.0, 0.5, 0.25)))   # best chunk dominates
        scored.append((total, aid, items[0][1]))
    scored.sort(reverse=True)

    out: list[dict] = []
    allowed_ids = set(json.loads(allowed)) if filtered else None
    for total, aid, best in scored:
        if allowed_ids is not None and aid not in allowed_ids:   # semantic hits are not filtered yet
            continue
        a = conn.execute("SELECT * FROM aesthetics WHERE id=?", (aid,)).fetchone()
        text = chunks[best]["text"]
        out.append({
            "slug": a["slug"], "title": a["title"], "decade": a["decade"],
            "key_colours": _j(a, "colors_json")[:6],
            "matched_section": chunks[best]["section"],
            "snippet": (text[:140] + "...") if len(text) > 140 else text,
            "matched_by": [name for name, t in ranks.items() if any(c == best for c in t)],
            "score": round(total * 100, 3),
            "url": a["wiki_url"],
        })
        if len(out) >= limit:
            break
    return out


# --------------------------------------------------------------------------- profile / graph / compare
def canonical_section(name: str) -> str:
    n = name.strip().lower()
    return SECTION_ALIASES.get(n, n)


def profile(conn: sqlite3.Connection, slug: str, sections: list[str] | None = None, max_chars: int = 2500) -> dict:
    a = resolve(conn, slug)
    wanted = [canonical_section(s) for s in (sections or ["profile", "visuals"])]
    available = [r[0] for r in conn.execute(
        "SELECT section FROM chunks WHERE aesthetic_id=? AND section<>'infobox' GROUP BY section ORDER BY MIN(idx)", (a["id"],))]
    if "all" in wanted:
        wanted = available
    body: dict[str, str] = {}
    for sec in wanted:
        text = "\n\n".join(r[0] for r in conn.execute(
            "SELECT text FROM chunks WHERE aesthetic_id=? AND section=? ORDER BY idx", (a["id"], sec)))
        if text:
            body[sec] = text if len(text) <= max_chars else text[:max_chars].rsplit(" ", 1)[0] + " ... [truncated]"
    rels: dict[str, list[str]] = {}
    for r in conn.execute(
            "SELECT e.relation, COALESCE(t.title, e.target_text) AS name FROM aesthetic_edges e "
            "LEFT JOIN aesthetics t ON t.id=e.target_id WHERE e.source_id=? ORDER BY name", (a["id"],)):
        rels.setdefault(r["relation"], []).append(r["name"])
    infobox = json.loads(a["infobox_json"])
    known = {"decade_of_origin", "key_colours", "key_motifs", "key_values", "other_names", *rels, "related_aesthetics",
             "subgenres", "preceded_by", "succeeded_by", "suceded_by", "overlaps_with"}
    return {
        "slug": a["slug"], "title": a["title"], "url": a["wiki_url"], "decade": a["decade"],
        "other_names": _j(a, "other_names_json"), "key_colours": _j(a, "colors_json"),
        "key_motifs": _j(a, "motifs_json"), "key_values": _j(a, "values_json"),
        "categories": _j(a, "categories_json"),
        "extra": {k: v for k, v in infobox.items() if k not in known and v},
        "relations": rels, "sections": body,
        "available_sections": available,
        "attribution": ATTRIBUTION,
    }


def traverse(conn: sqlite3.Connection, slug: str, relations: list[str] | None = None,
             max_depth: int = 2, limit: int = 20) -> dict:
    a = resolve(conn, slug)
    depth = max(1, min(int(max_depth), 3))
    rels = [r.strip().lower() for r in (relations or [])]
    bad = [r for r in rels if r not in RELATIONS]
    if bad:
        raise ValueError(f"unknown relation(s) {bad}; choose from {sorted(RELATIONS)}")
    rel_names = {f"r{i}": r for i, r in enumerate(rels)}
    rel_sql = f"AND n.rel IN ({','.join(':' + k for k in rel_names)})" if rels else ""
    # Set-based BFS: UNION dedups (node, depth, via, parent) rows, the depth bound ends cycles,
    # and immediate back-tracking / returning to the start is excluded. Dense 'related' hubs
    # therefore cannot explode into path enumeration.
    sql = f"""
    WITH RECURSIVE walk(node, depth, via, parent) AS (
        SELECT :start, 0, NULL, NULL
        UNION
        SELECT n.nid, w.depth + 1, n.rel, w.node
        FROM walk w JOIN nbr n ON n.src = w.node
        WHERE w.depth < :depth AND n.nid <> :start AND n.nid IS NOT w.parent {rel_sql}
    )
    SELECT t.slug, t.title, MIN(w.depth) AS depth, w.via, p.slug AS from_slug
    FROM walk w JOIN aesthetics t ON t.id = w.node LEFT JOIN aesthetics p ON p.id = w.parent
    WHERE w.depth > 0 GROUP BY w.node ORDER BY depth, t.title LIMIT :limit"""
    rows = conn.execute(sql, {"start": a["id"], "depth": depth, "limit": max(1, min(int(limit), 100)), **rel_names}).fetchall()
    return {
        "start": {"slug": a["slug"], "title": a["title"]}, "max_depth": depth,
        "nodes": [{"slug": r["slug"], "title": r["title"], "depth": r["depth"],
                   "via": r["via"], "from": r["from_slug"]} for r in rows],
        "attribution": ATTRIBUTION,
    }


def compare(conn: sqlite3.Connection, slug_a: str, slug_b: str) -> dict:
    a, b = resolve(conn, slug_a), resolve(conn, slug_b)

    def norm(items: list[str]) -> dict[str, str]:
        return {i.strip().lower(): i for i in items}

    def side(col: str):
        da, db_ = norm(_j(a, col)), norm(_j(b, col))
        shared = sorted(da.keys() & db_.keys())
        return {"shared": [da[k] for k in shared],
                "only_a": [v for k, v in da.items() if k not in db_],
                "only_b": [v for k, v in db_.items() if k not in da]}

    direct = [{"from": r["a"], "relation": r["rel"], "to": r["b"]} for r in conn.execute(
        "SELECT DISTINCT sa.slug AS a, n.rel, sb.slug AS b FROM nbr n JOIN aesthetics sa ON sa.id=n.src "
        "JOIN aesthetics sb ON sb.id=n.nid WHERE n.src=? AND n.nid=?", (a["id"], b["id"]))]
    shared_nbrs = [r["title"] for r in conn.execute(
        "SELECT DISTINCT t.title FROM nbr x JOIN nbr y ON x.nid=y.nid JOIN aesthetics t ON t.id=x.nid "
        "WHERE x.src=? AND y.src=? ORDER BY t.title", (a["id"], b["id"]))]
    return {
        "a": {"slug": a["slug"], "title": a["title"], "decade": a["decade"], "url": a["wiki_url"]},
        "b": {"slug": b["slug"], "title": b["title"], "decade": b["decade"], "url": b["wiki_url"]},
        "colours": side("colors_json"), "motifs": side("motifs_json"), "values": side("values_json"),
        "direct_relations": direct, "shared_neighbours": shared_nbrs,
        "attribution": ATTRIBUTION,
    }


# --------------------------------------------------------------------------- images
def scaled(url: str, width: int) -> str:
    """Server-side downscaled variant of a Fandom CDN URL (saves bandwidth and context tokens)."""
    width = max(64, min(int(width), 1024))
    return f"{url}/scale-to-width-down/{width}" if url.endswith("/revision/latest") else url


def _images_for(conn: sqlite3.Connection, a: sqlite3.Row, limit: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM aesthetic_images WHERE aesthetic_id=? ORDER BY is_hero DESC, redistributable DESC, id LIMIT ?",
        (a["id"], limit)).fetchall()


def _image_item(r: sqlite3.Row, width: int) -> dict:
    return {"filename": r["filename"], "url": r["image_url"], "thumb_url": scaled(r["image_url"], width),
            "caption": r["caption"], "license": r["license_tag"],
            "redistributable": bool(r["redistributable"]), "is_hero": bool(r["is_hero"])}


def moodboard(conn: sqlite3.Connection, slug: str, limit: int = 4, width: int = 448) -> dict:
    a = resolve(conn, slug)
    rows = _images_for(conn, a, max(1, min(int(limit), 8)))
    return {
        "slug": a["slug"], "title": a["title"], "page": a["wiki_url"],
        "images": [_image_item(r, width) for r in rows],
        "note": "Images are shown for reference/critique only. Only redistributable=true images (PD, CC-BY-SA, "
                "self, Wikimedia, other-free) may be reused; Fairuse/Permission/unknown must not be redistributed.",
        "attribution": ATTRIBUTION,
    }


class ImageBlocked(ValueError):
    """The image host answered with a bot check. We report it and do not work around it."""


def load_image(url: str | None = None, local_path: str | None = None) -> PILImage.Image:
    """Open an image from an SSRF-checked URL or a local path (never base64)."""
    if bool(url) == bool(local_path):
        raise ValueError("give exactly one of image_url / local_path")
    if url:
        try:
            data, _ = netsafe.fetch_bytes(url)
        except httpx.HTTPStatusError as exc:
            if exc.response.headers.get("cf-mitigated") != "challenge":
                raise
            raise ImageBlocked("the image server blocks automated downloads (bot check)") from exc
    else:
        p = Path(local_path).expanduser().resolve()
        if not p.is_file():
            raise ValueError(f"not a file: {p}")
        if p.stat().st_size > MAX_LOCAL_FILE:
            raise ValueError("file too large")
        data = p.read_bytes()
    try:
        img = PILImage.open(io.BytesIO(data))
        img.load()
    except Exception as exc:
        raise ValueError(f"not a readable image: {exc}") from exc
    return img


def resized_jpeg(img: PILImage.Image, width: int) -> bytes:
    width = max(64, min(int(width), 1024))
    img = img.convert("RGB")
    if img.width > width:
        img = img.resize((width, max(1, round(img.height * width / img.width))), PILImage.Resampling.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


def _jpeg_or_error(item: dict, width: int) -> bytes | Exception:
    try:
        return resized_jpeg(load_image(url=item["thumb_url"]), width)
    except Exception as exc:   # one bad image must not sink the board
        return exc


def moodboard_pictures(conn: sqlite3.Connection, slug: str, limit: int = 4, width: int = 448) -> tuple[dict, list[bytes]]:
    """The moodboard plus its pictures, downloaded at the same time. Files the wiki has deleted are
    made up for with later images, so one call gives as many pictures as asked for."""
    meta = moodboard(conn, slug, limit, width)
    items = meta["images"]
    wanted = len(items)
    spares = [_image_item(r, width) for r in _images_for(conn, resolve(conn, slug), wanted + 4)[wanted:]]
    pictures: list[bytes] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        batch = items[:]
        while batch:
            for item, got in zip(batch, pool.map(lambda i: _jpeg_or_error(i, width), batch)):
                item["included"] = isinstance(got, bytes)
                if item["included"]:
                    pictures.append(got)
                else:
                    item["error"] = str(got)[:160]
                    if isinstance(got, ImageBlocked):
                        spares = []   # same server: no point asking for more
            batch = spares[:wanted - len(pictures)]
            spares = spares[len(batch):]
            items.extend(batch)
    return meta, pictures


def _near_white_share(img: PILImage.Image) -> float:
    small = img.convert("RGBA")
    small.thumbnail((64, 64))
    px = np.asarray(small)
    visible = px[px[..., 3] > 127]
    return float((visible[:, :3].min(axis=1) >= 245).mean()) if len(visible) else 1.0


def _first_loadable(conn: sqlite3.Connection, a: sqlite3.Row) -> tuple[sqlite3.Row, PILImage.Image]:
    """The hero image, or a later one when the wiki has deleted it, it cannot be decoded or it is mostly white."""
    rows = _images_for(conn, a, 4)
    if not rows:
        raise ValueError(f"{a['title']} has no images in the index")
    mostly_white = None
    for row in rows:
        try:
            img = load_image(url=scaled(row["image_url"], 256))   # a small copy is plenty for clustering
        except ImageBlocked:   # the other images live on the same server: do not keep knocking
            raise
        except (httpx.HTTPStatusError, ValueError) as exc:   # an unreachable host still fails at once
            error = exc
            continue
        if _near_white_share(img) <= 0.5:
            return row, img
        mostly_white = mostly_white or (row, img)
    if mostly_white:   # a white aesthetic, or nothing better: keep the first one that loaded
        return mostly_white
    raise error


def palette_result(conn: sqlite3.Connection, slug: str | None, image_url: str | None,
                   local_path: str | None, k: int) -> dict:
    sources = [x for x in (slug, image_url, local_path) if x]
    if len(sources) != 1:
        raise ValueError("give exactly one of slug / image_url / local_path")
    result: dict[str, Any] = {}
    if slug:
        a = resolve(conn, slug)
        result.update({"aesthetic": a["slug"], "declared_key_colours": _j(a, "colors_json"), "page": a["wiki_url"]})
        try:
            row, img = _first_loadable(conn, a)
        except ImageBlocked as exc:
            return result | {"palette": [], "error": f"{exc}. No colours were extracted; use declared_key_colours."}
        result["source_image"] = row["filename"]
    else:
        img = load_image(url=image_url, local_path=local_path)
    result["palette"] = colors.extract_palette(img, k=k)
    result["method"] = "K-Means (seeded) in CIELAB; Tailwind v3 match by CIEDE2000"
    return result


# --------------------------------------------------------------------------- MCP wiring
mcp = FastMCP("aesthetics-wiki")


def compact(result: Any) -> str:
    """JSON without indentation: every space in a tool result costs the user tokens."""
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))


@mcp.tool(structured_output=False)
def search_aesthetics(query: str = "", decade: str | None = None, color: str | None = None,
                      category: str | None = None, limit: int = 5) -> str:
    """Find aesthetics by keywords or a vibe description.

    Write the query in English: the wiki is English, and other languages only match if the optional
    local embedding index was built. Translate the user's brief first.

    Hybrid full-text + semantic search (semantic only if the local embedding index was built),
    fused with Reciprocal Rank Fusion. Optional filters: decade (e.g. "1980s"), color
    (e.g. "pink"), category (substring of a wiki category). Filters also work without a query.
    """
    return compact(search(db(), query, decade, color, category, limit))


@mcp.tool(structured_output=False)
def get_aesthetic_profile(slug: str, sections: list[str] | None = None, max_chars_per_section: int = 1800) -> str:
    """Infobox facts, relations and the requested sections of one aesthetic.

    sections defaults to ["profile", "visuals"]; others: fashion, music, history, media, philosophy,
    criticism ... or ["all"]. The result lists available_sections. Accepts slug, title or an alias.
    """
    return compact(profile(db(), slug, sections, max_chars_per_section))


@mcp.tool(structured_output=False)
def traverse_aesthetic_graph(slug: str, relations: list[str] | None = None, max_depth: int = 2, limit: int = 20) -> str:
    """Walk the aesthetic graph (max_depth 1-3). relations: related, subgenre, parent_genre,
    preceded_by, succeeded_by, overlaps. Use subgenre/preceded_by/succeeded_by for lineage.
    via = how the node relates to 'from' (parent_genre: node is the parent; succeeded_by: node came after)."""
    return compact(traverse(db(), slug, relations, max_depth, limit))


@mcp.tool(structured_output=False)
def compare_aesthetics(slug_a: str, slug_b: str) -> str:
    """Side-by-side comparison: shared/unique colours, motifs and values, direct relation, shared neighbours."""
    return compact(compare(db(), slug_a, slug_b))


@mcp.tool(structured_output=False)
def get_moodboard_images(slug: str, limit: int = 4, width: int = 448, include_image_blocks: bool = False):
    """Image list (URL, caption, licence) for an aesthetic. With include_image_blocks=true the images are
    downloaded, shrunk locally to `width` px and returned as image blocks (costs context - use sparingly)."""
    if not include_image_blocks:
        return compact(moodboard(db(), slug, limit, width))
    meta, pictures = moodboard_pictures(db(), slug, limit, width)
    return [compact(meta), *(McpImage(data=p, format="jpeg") for p in pictures)]


@mcp.tool(structured_output=False)
def extract_color_palette(slug: str | None = None, image_url: str | None = None,
                          local_path: str | None = None, k: int = 5) -> dict:
    """Dominant colours (hex, share, Tailwind match) of an aesthetic's hero image, an image URL, or a local
    file. Give exactly one of slug / image_url / local_path. Never pass base64."""
    return compact(palette_result(db(), slug, image_url, local_path, k))


if __name__ == "__main__":
    if auto_download():
        import setup_data
        if DB_PATH.exists():
            setup_data.update(DB_PATH)
        else:
            setup_data.start(DB_PATH)
    mcp.run(transport="stdio")
