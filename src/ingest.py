#!/usr/bin/env python3
"""Build ``aesthetics.db`` from the official Aesthetics Wiki (Fandom) XML dump.

Usage:
    uv run src/ingest.py [--xml data/aesthetics_pages_current.xml] [--db aesthetics.db] [--embed]

Everything runs offline against the dump: no live scraping of Fandom.

Tables
------
aesthetics         one row per article (slug, title, decade, colours, motifs, categories, ...)
aliases            redirect titles + "other names" -> aesthetic (for slug resolution)
chunks             section chunks (profile, visuals, fashion, music, history, ...)
chunks_fts         external-content FTS5 (porter unicode61) over chunks(title, text)
chunks_vec         sqlite-vec vec0 table (only with --embed), rowid == chunks.id
aesthetic_edges    related / subgenre / preceded_by / succeeded_by / overlaps
aesthetic_images   image filename, URL, caption, license tag, is_hero
meta               build info
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import mwparserfromhell as mwp

NS = "{http://www.mediawiki.org/xml/export-0.11/}"
WIKI_BASE = "https://aesthetics.fandom.com/wiki/"
CDN_BASE = "https://static.wikia.nocookie.net/aesthetics/images"
CDN_SAFE = "()!,'~-_.$"
EMBED_MODEL = "intfloat/multilingual-e5-base"
EMBED_DIM = 768

# Infobox parameter names verified against the real dump (they differ from what one
# would guess: ``decade_of_origin``, ``key_colours``, ``suceded_by`` typo exists once).
EDGE_FIELDS = {
    "related_aesthetics": "related",
    "subgenres": "subgenre",
    "preceded_by": "preceded_by",
    "succeeded_by": "succeeded_by",
    "suceded_by": "succeeded_by",
    "overlaps_with": "overlaps",
}
LIST_FIELDS = ("key_colours", "key_motifs", "key_values", "other_names")

# Heading (lower-cased) -> canonical section name. Unlisted headings keep their own name.
SECTION_ALIASES = {
    "visual": "visuals",
    "visuals": "visuals",
    "visual style": "visuals",
    "history": "history",
    "origins": "history",
    "origin": "history",
    "fashion": "fashion",
    "music": "music",
}
# Sections that carry no useful prose (images / navigation / bibliography).
SKIP_SECTIONS = {
    "gallery", "references", "navigation", "resources", "external links",
    "see also", "notes", "videos", "footnotes", "sources",
}

LICENSE_TAGS = {
    "fairuse": ("Fairuse", 0),
    "pd": ("PD", 1),
    "cc-by-sa": ("CC-BY-SA", 1),
    "self": ("Self", 1),
    "from wikimedia": ("Wikimedia", 1),
    "other free": ("OtherFree", 1),
    "permission": ("Permission", 0),
}

INDEX_VERSION = 2   # bump when a build writes different rows; installed plugins then rebuild
CHUNK_TARGET = 900   # characters; paragraphs are packed up to this size
BR_TAG = re.compile(r"</?br\b[^>]*>", re.I)   # <br>, <br />, <br/> and the wiki's </br>
CHUNK_MAX = 1400     # hard cap, long paragraphs are split on sentence ends

SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE aesthetics (
    id INTEGER PRIMARY KEY,
    slug TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    decade TEXT,
    colors_json TEXT NOT NULL DEFAULT '[]',
    motifs_json TEXT NOT NULL DEFAULT '[]',
    values_json TEXT NOT NULL DEFAULT '[]',
    other_names_json TEXT NOT NULL DEFAULT '[]',
    categories_json TEXT NOT NULL DEFAULT '[]',
    infobox_json TEXT NOT NULL DEFAULT '{}',
    has_infobox INTEGER NOT NULL DEFAULT 0,
    wiki_url TEXT NOT NULL
);

CREATE TABLE aliases (
    alias TEXT PRIMARY KEY,
    aesthetic_id INTEGER NOT NULL REFERENCES aesthetics(id)
);

CREATE TABLE chunks (
    id INTEGER PRIMARY KEY,
    aesthetic_id INTEGER NOT NULL REFERENCES aesthetics(id),
    title TEXT NOT NULL,
    section TEXT NOT NULL,
    idx INTEGER NOT NULL,
    text TEXT NOT NULL
);
CREATE INDEX idx_chunks_aesthetic ON chunks(aesthetic_id, section, idx);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
    title, text,
    content='chunks', content_rowid='id',
    tokenize='porter unicode61'
);

CREATE TABLE aesthetic_edges (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES aesthetics(id),
    target_id INTEGER REFERENCES aesthetics(id),   -- NULL when the target has no article
    target_text TEXT NOT NULL,
    relation TEXT NOT NULL
);
CREATE INDEX idx_edges_source ON aesthetic_edges(source_id);
CREATE INDEX idx_edges_target ON aesthetic_edges(target_id);
CREATE INDEX idx_edges_relation ON aesthetic_edges(relation);

CREATE TABLE aesthetic_images (
    id INTEGER PRIMARY KEY,
    aesthetic_id INTEGER NOT NULL REFERENCES aesthetics(id),
    filename TEXT NOT NULL,
    image_url TEXT NOT NULL,
    caption TEXT,
    license_tag TEXT NOT NULL,
    redistributable INTEGER NOT NULL DEFAULT 0,
    is_hero INTEGER NOT NULL DEFAULT 0,
    UNIQUE (aesthetic_id, image_url)      -- "x.jpg" and "X.jpg" are one file
);
CREATE INDEX idx_images_aesthetic ON aesthetic_images(aesthetic_id);

CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
"""


# --------------------------------------------------------------------------- helpers
def slugify(title: str) -> str:
    s = re.sub(r"[^\w]+", "-", title.strip().lower(), flags=re.UNICODE).strip("-_")
    return s or "untitled"


def clean_filename(raw: str) -> str | None:
    """Filename from a gallery line / infobox value; tolerates ``[[File:x.jpg|thumb]]`` debris."""
    name = raw.strip().strip("[]").split("|", 1)[0].strip()
    name = re.sub(r"^(file|image):", "", name, flags=re.I).strip()
    if not name or re.search(r"[<>\n]", name) or "." not in name:
        return None
    return name


def norm_filename(name: str) -> str:
    """Normalise a MediaWiki file name for dictionary lookup."""
    name = re.sub(r"^(file|image):", "", name.strip(), flags=re.I)
    return name.replace("_", " ").strip().lower()


def image_url(filename: str) -> str:
    """Fandom CDN URL of the current revision.

    The dump has no CDN URLs, but MediaWiki stores uploads under a path derived from the MD5 of the
    file name (``<h[0]>/<h[:2]>/<name>``), so it can be rebuilt offline. Scaled copies are available
    by appending ``/scale-to-width-down/<px>`` (see ``server.scaled``). Going through
    ``Special:FilePath`` instead is blocked (HTTP 403) for non-browser clients.
    """
    name = filename.strip().replace(" ", "_")
    name = name[:1].upper() + name[1:]   # MediaWiki stores every file under a capital first letter
    h = hashlib.md5(name.encode("utf-8")).hexdigest()
    return f"{CDN_BASE}/{h[0]}/{h[:2]}/{quote(name, safe=CDN_SAFE)}/revision/latest"


def wiki_url(title: str) -> str:
    return WIKI_BASE + quote(title.replace(" ", "_"), safe="_()',:")


def clean_text(code: mwp.wikicode.Wikicode) -> str:
    # strip_code drops <br> without a trace, which glues the words on both sides together
    code = mwp.parse(BR_TAG.sub("\n", str(code)))
    text = code.strip_code(normalize=True, collapse=True)
    text = re.sub(r"<[^>]+>", " ", text)          # stray html (<br>, <small>, ...)
    text = re.sub(r"\[\[|\]\]", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def split_values(raw: str) -> list[str]:
    """Split a free-text infobox value ("Red, pink<br>white") into clean items."""
    raw = BR_TAG.sub(",", raw)
    code = mwp.parse(raw)
    text = clean_text(code)
    # '"Old Money," understated class': the comma before a closing quote separates the two items
    text = re.sub(r'([,;])(["”])(?=[\s),;|]|$)', r"\2\1", text)
    # split on , ; newline bullets - but not inside parentheses: "tones (brown, moss green)"
    parts, depth, cur = [], 0, []
    for ch in text:
        depth += (ch == "(") - (ch == ")" and depth > 0)
        if depth == 0 and ch in ",;\n•·":
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip(" .*") for p in parts if p.strip(" .*")]


def link_targets(value: mwp.wikicode.Wikicode) -> list[str]:
    """Targets of a relation field: wikilinks first, plain-text items as fallback."""
    out: list[str] = []
    for link in value.filter_wikilinks():
        title = str(link.title).split("#")[0].strip()
        if title and not re.match(r"(file|image|category):", title, re.I):
            out.append(title)
    if out:
        return out
    return split_values(str(value))


def chunk_text(text: str) -> list[str]:
    """Pack paragraphs into ~CHUNK_TARGET sized chunks; split oversized paragraphs."""
    pieces: list[str] = []
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        while len(para) > CHUNK_MAX:
            cut = para.rfind(". ", 0, CHUNK_MAX)
            cut = cut + 1 if cut > CHUNK_TARGET // 2 else CHUNK_MAX
            pieces.append(para[:cut].strip())
            para = para[cut:].strip()
        if para:
            pieces.append(para)
    chunks: list[str] = []
    cur = ""
    for p in pieces:
        if cur and len(cur) + len(p) + 2 > CHUNK_TARGET:
            chunks.append(cur)
            cur = p
        else:
            cur = f"{cur}\n\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


# --------------------------------------------------------------------------- dump reading
@dataclass
class Page:
    ns: int
    title: str
    text: str
    redirect: str | None = None


def iter_pages(xml_path: Path) -> Iterator[Page]:
    for _, el in ET.iterparse(xml_path):
        if el.tag != NS + "page":
            continue
        redirect = el.find(NS + "redirect")
        yield Page(
            ns=int(el.findtext(NS + "ns") or 0),
            title=(el.findtext(NS + "title") or "").strip(),
            text=el.findtext(f"{NS}revision/{NS}text") or "",
            redirect=redirect.get("title") if redirect is not None else None,
        )
        el.clear()


def file_license(text: str) -> tuple[str, int]:
    """License tag + redistributable flag from a ``File:`` page's templates."""
    for tpl in mwp.parse(text).filter_templates(recursive=False):
        key = str(tpl.name).strip().lower()
        if key in LICENSE_TAGS:
            return LICENSE_TAGS[key]
    return ("unknown", 0)


# --------------------------------------------------------------------------- article parsing
@dataclass
class Article:
    title: str
    slug: str
    infobox: dict[str, str] = field(default_factory=dict)
    relations: list[tuple[str, str]] = field(default_factory=list)   # (relation, target title)
    categories: list[str] = field(default_factory=list)
    sections: list[tuple[str, str]] = field(default_factory=list)    # (section, text)
    images: list[tuple[str, str, bool]] = field(default_factory=list)  # (filename, caption, is_hero)


def _infobox(code: mwp.wikicode.Wikicode):
    for tpl in code.filter_templates(recursive=False):
        if str(tpl.name).strip().lower() == "aesthetic":
            return tpl
    return None


def _remove(code: mwp.wikicode.Wikicode, node) -> None:
    try:
        code.remove(node)
    except ValueError:   # already gone: it was nested inside a node removed earlier
        pass


def parse_article(title: str, text: str) -> Article:
    art = Article(title=title, slug=slugify(title))
    code = mwp.parse(text)
    if _infobox(code) is None and re.search(r"\{\{\s*aesthetic\s*[|}]", text, re.I):
        # Unbalanced bold quotes inside the infobox make the parser give up on the whole template.
        code = mwp.parse(re.sub(r"'{2,}", "", text))

    # categories
    for link in code.filter_wikilinks():
        t = str(link.title).strip()
        if t.lower().startswith("category:"):
            art.categories.append(t.split(":", 1)[1].strip())

    # infobox
    infobox = _infobox(code)
    if infobox is not None:
        seen_images: dict[str, str] = {}
        for p in infobox.params:
            name = str(p.name).strip().lower()
            value: mwp.wikicode.Wikicode = p.value
            if name in EDGE_FIELDS:
                for target in link_targets(value):
                    art.relations.append((EDGE_FIELDS[name], target))
                art.infobox[name] = clean_text(value)
                continue
            m = re.fullmatch(r"image(\d*)", name)
            if m:
                fn = clean_filename(str(value))
                if fn:
                    seen_images.setdefault(m.group(1) or "1", fn)
                continue
            art.infobox[name] = clean_text(value)
        for idx, fn in seen_images.items():
            caption = art.infobox.pop(f"caption{idx}", "")
            art.images.append((fn, caption, idx == "1"))
        for k in [k for k in art.infobox if re.fullmatch(r"caption\d*", k)]:
            art.infobox.pop(k)
        for k in [k for k in art.infobox if re.fullmatch(r"title\d*", k)]:
            art.infobox.pop(k)
        code.remove(infobox)

    # footnotes: strip_code() would keep the <ref> body (source URLs, citation text) in the prose
    for tag in list(code.filter_tags(matches=lambda t: str(t.tag).strip().lower() in ("ref", "references"))):
        _remove(code, tag)

    # galleries + inline images (harvest filenames, then drop them from the prose)
    for tag in list(code.filter_tags(matches=lambda t: str(t.tag).strip().lower() == "gallery")):
        for line in str(tag.contents or "").splitlines():
            line = line.strip()
            if not line:
                continue
            fn, _, cap = line.partition("|")
            fn = clean_filename(fn)
            if fn:
                art.images.append((fn, cap.strip(), False))
        code.remove(tag)
    for link in list(code.filter_wikilinks()):
        t = str(link.title).strip()
        if re.match(r"(file|image):", t, re.I):
            parts = [str(x) for x in str(link)[2:-2].split("|")]
            caption = parts[-1].strip() if len(parts) > 1 and not re.fullmatch(r"\d+px|thumb|left|right|center|link=.*", parts[-1].strip()) else ""
            fn = clean_filename(t)
            if fn:
                art.images.append((fn, caption, False))
            _remove(code, link)
        elif t.lower().startswith("category:"):
            _remove(code, link)

    # sections (level 2; sub-sections stay inside their parent)
    for sec in code.get_sections(levels=[2], include_lead=True, flat=False):
        heads = sec.filter_headings()
        if heads and heads[0].level == 2:
            name = clean_text(heads[0].title).strip().lower()
            sec.remove(heads[0])
        else:
            name = "profile"
        name = SECTION_ALIASES.get(name, name)
        if name in SKIP_SECTIONS or name.startswith("references"):
            continue
        body = clean_text(sec)
        if body:
            art.sections.append((name, body))
    return art


def infobox_summary(art: Article) -> str:
    """Searchable one-paragraph digest of the infobox (colours/motifs/era/names)."""
    bits = [art.title + "."]
    labels = [
        ("other_names", "Also known as"), ("decade_of_origin", "Origin"),
        ("key_colours", "Key colours"), ("key_motifs", "Key motifs"), ("key_values", "Key values"),
    ]
    for key, label in labels:
        if art.infobox.get(key):
            bits.append(f"{label}: {art.infobox[key]}.")
    return " ".join(bits)


# --------------------------------------------------------------------------- build
def build(xml_path: Path, db_path: Path, embed: bool = False, verbose: bool = True) -> dict:
    log = (lambda *a: print(*a, file=sys.stderr)) if verbose else (lambda *a: None)

    log(f"reading {xml_path} ...")
    articles: list[Article] = []
    redirects: dict[str, str] = {}
    licenses: dict[str, tuple[str, int]] = {}
    for page in iter_pages(xml_path):
        if page.ns == 0 and page.redirect:
            redirects[page.title] = page.redirect
        elif page.ns == 0:
            articles.append(parse_article(page.title, page.text))
        elif page.ns == 6:
            licenses[norm_filename(page.title)] = file_license(page.text)
    log(f"  {len(articles)} articles, {len(redirects)} redirects, {len(licenses)} file pages")

    if db_path.exists():
        db_path.unlink()
    for suffix in ("-wal", "-shm"):
        Path(str(db_path) + suffix).unlink(missing_ok=True)
    conn = sqlite3.connect(db_path)
    conn.executescript(SCHEMA)

    # --- aesthetics + slug index
    slug_to_id: dict[str, int] = {}
    for art in articles:
        ib = art.infobox
        cur = conn.execute(
            "INSERT INTO aesthetics(slug,title,decade,colors_json,motifs_json,values_json,"
            "other_names_json,categories_json,infobox_json,has_infobox,wiki_url) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                art.slug, art.title, ib.get("decade_of_origin") or None,
                json.dumps(split_values(ib.get("key_colours", ""))),
                json.dumps(split_values(ib.get("key_motifs", ""))),
                json.dumps(split_values(ib.get("key_values", ""))),
                json.dumps(split_values(ib.get("other_names", ""))),
                json.dumps(art.categories),
                json.dumps(ib, ensure_ascii=False),
                int(bool(ib)), wiki_url(art.title),
            ),
        )
        slug_to_id[art.slug] = cur.lastrowid

    # --- aliases: redirects first (authoritative), then "other names" that do not collide
    def resolve_title(t: str) -> int | None:
        s = slugify(t)
        if s in slug_to_id:
            return slug_to_id[s]
        seen = set()
        while t in redirects and t not in seen:   # follow redirect chains
            seen.add(t)
            t = redirects[t]
            if slugify(t) in slug_to_id:
                return slug_to_id[slugify(t)]
        return None

    n_alias = 0
    for src in redirects:
        target_id = resolve_title(src)
        s = slugify(src)
        if target_id and s not in slug_to_id:
            n_alias += conn.execute("INSERT OR IGNORE INTO aliases VALUES (?,?)", (s, target_id)).rowcount
    for art in articles:
        for name in split_values(art.infobox.get("other_names", "")):
            s = slugify(name)
            if s not in slug_to_id:
                n_alias += conn.execute("INSERT OR IGNORE INTO aliases VALUES (?,?)", (s, slug_to_id[art.slug])).rowcount
    alias_to_id = dict(conn.execute("SELECT alias, aesthetic_id FROM aliases"))

    def resolve_target(t: str) -> int | None:
        s = slugify(t)
        return slug_to_id.get(s) or alias_to_id.get(s) or resolve_title(t)

    # --- chunks, edges, images
    n_chunks = n_edges = n_unresolved = n_images = 0
    for art in articles:
        aid = slug_to_id[art.slug]
        idx = 0
        summary = infobox_summary(art)
        if art.infobox:
            conn.execute("INSERT INTO chunks(aesthetic_id,title,section,idx,text) VALUES (?,?,?,?,?)",
                         (aid, art.title, "infobox", idx, summary))
            idx += 1
            n_chunks += 1
        for section, body in art.sections:
            for piece in chunk_text(body):
                conn.execute("INSERT INTO chunks(aesthetic_id,title,section,idx,text) VALUES (?,?,?,?,?)",
                             (aid, art.title, section, idx, piece))
                idx += 1
                n_chunks += 1

        seen_edges: set[tuple[str, str]] = set()
        for relation, target in art.relations:
            tid = resolve_target(target)
            if tid == aid or (relation, slugify(target)) in seen_edges:
                continue
            seen_edges.add((relation, slugify(target)))
            conn.execute("INSERT INTO aesthetic_edges(source_id,target_id,target_text,relation) VALUES (?,?,?,?)",
                         (aid, tid, target, relation))
            n_edges += 1
            n_unresolved += tid is None

        for fn, caption, is_hero in art.images:
            tag, free = licenses.get(norm_filename(fn), ("unknown", 0))
            n_images += conn.execute(
                "INSERT OR IGNORE INTO aesthetic_images(aesthetic_id,filename,image_url,caption,license_tag,redistributable,is_hero)"
                " VALUES (?,?,?,?,?,?,?)",
                (aid, fn.strip(), image_url(fn), caption or None, tag, free, int(is_hero)),
            ).rowcount

    conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")
    stats = {
        "articles": len(articles), "redirects": len(redirects), "aliases": n_alias,
        "chunks": n_chunks, "edges": n_edges, "edges_unresolved": n_unresolved, "images": n_images,
    }
    conn.executemany("INSERT INTO meta VALUES (?,?)", [(k, str(v)) for k, v in stats.items()])
    conn.executemany("INSERT INTO meta VALUES (?,?)", [
        ("source", str(xml_path.name)), ("index_version", str(INDEX_VERSION)), ("license", "CC BY-SA 3.0 (Aesthetics Wiki contributors)"),
    ])
    conn.commit()
    log("  " + ", ".join(f"{k}={v}" for k, v in stats.items()))

    if embed:
        add_embeddings(conn, log)
    conn.execute("PRAGMA optimize")
    conn.commit()
    conn.close()
    return stats


def add_embeddings(conn: sqlite3.Connection, log=print, batch_size: int = 32) -> None:
    """Embed every chunk with multilingual-e5-base into a sqlite-vec table (local, CPU)."""
    try:
        import sqlite_vec
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:  # pragma: no cover - depends on optional extra
        raise SystemExit(f"--embed needs the 'embed' extra: uv sync --extra embed ({exc})")

    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    log(f"loading {EMBED_MODEL} ...")
    model = SentenceTransformer(EMBED_MODEL, device="cpu")
    conn.execute(f"CREATE VIRTUAL TABLE chunks_vec USING vec0(embedding float[{EMBED_DIM}])")
    rows = conn.execute("SELECT id, title, section, text FROM chunks ORDER BY id").fetchall()
    log(f"embedding {len(rows)} chunks ...")
    for i in range(0, len(rows), batch_size):
        batch = rows[i:i + batch_size]
        # e5 expects the "passage: " prefix on documents ("query: " on queries).
        vecs = model.encode([f"passage: {t} - {s}: {x}" for _, t, s, x in batch],
                            normalize_embeddings=True, batch_size=batch_size)
        conn.executemany(
            "INSERT INTO chunks_vec(rowid, embedding) VALUES (?, ?)",
            [(r[0], sqlite_vec.serialize_float32(v.tolist())) for r, v in zip(batch, vecs)],
        )
        if (i // batch_size) % 20 == 0:
            log(f"  {i + len(batch)}/{len(rows)}")
            conn.commit()
    conn.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)",
                     [("embed_model", EMBED_MODEL), ("embed_dim", str(EMBED_DIM))])
    conn.commit()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--xml", type=Path, default=Path("data/aesthetics_pages_current.xml"))
    ap.add_argument("--db", type=Path, default=Path("aesthetics.db"))
    ap.add_argument("--embed", action="store_true", help="also build the local sqlite-vec semantic index")
    args = ap.parse_args()
    if not args.xml.exists():
        raise SystemExit(f"dump not found: {args.xml}")
    build(args.xml, args.db, embed=args.embed)


if __name__ == "__main__":
    main()
