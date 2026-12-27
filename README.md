<div align="center">

# aesthetics-skill

**Art direction for AI-built design: name a feel, get a real aesthetic with its palette, motifs and sources.**

A Claude Code plugin with a design skill and a local, read-only MCP server over the
[Aesthetics Wiki](https://aesthetics.fandom.com). No API key, no hosting.

[![License: MIT](https://img.shields.io/badge/code-MIT-blue)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![MCP server: stdio, read-only](https://img.shields.io/badge/MCP-stdio%2C%20read--only-6f42c1)
![Claude Code plugin](https://img.shields.io/badge/Claude%20Code-plugin-d97757)

[Install](#install) · [Use it](#use-it) · [How it works](#how-it-works) · [Tools](#tools) · [Limits](#limits)

<img src="docs/images/showcase.jpg" width="100%" alt="Two test pages built by Claude: a record shop in a Gen X Soft Club style and a bar night in a Mob Wife style">

<sub>Two test pages built by Claude with invented businesses. Left: Gen X Soft Club. Right: Mob Wife.
<a href="docs/images/CREDITS.md">Image credits</a></sub>

</div>

## Why

Ask an AI for a page and you tend to get the same page: a big headline, rounded cards and a gradient. This skill makes
Claude start somewhere specific:

- **A named aesthetic**, found by search and checked against its neighbours.
- **Colours from a tool**, not from memory. If it cannot read the images, the answer says so.
- **Concrete motifs, type, light and composition** from the wiki and from reference lists that ship with the skill.
- **A page check** that renders the result on desktop and phone and reports overflow, contrast and font problems.
- **Sources** on every direction, with image licences respected.

## Install

You need [uv](https://docs.astral.sh/uv/).

### Claude Code (recommended)

```
/plugin marketplace add Beatsex/aesthetics-skill
/plugin install aesthetics-director@aesthetics-skill
```

This installs the skill and the MCP server. On its first start the server installs its Python packages, downloads the
official wiki dump and builds the index in the plugin's data folder. Until that is done, the tools answer with "retry in
about a minute". To get newer wiki data, delete `aesthetics.db` from that folder.
After a plugin update that changes how the index is built, it is downloaded and built again by itself; if that fails,
the old index stays in use.

### OpenCode, Codex, ChatGPT desktop, Antigravity, Grok Build

```bash
git clone https://github.com/Beatsex/aesthetics-skill && cd aesthetics-skill
uv run src/install_apps.py
```

This sets up server and skill for every supported app it finds. What was checked in which app:
[docs/APPS.md](docs/APPS.md).

## Use it

Describe what you want in plain words:

> Build a page for my record shop. It should feel like a night train in the rain in the 90s.

> Which aesthetics are close to cottagecore, and how do they differ?

> Give me a palette and lighting for a dark academia photo shoot.

Claude searches, compares the candidates and answers with a direction: **pick, alternatives, palette, motifs,
application, sources**. If you asked for a page, it builds and checks it.

## How it works

```
wiki dump ──> ingest.py ──> aesthetics.db (SQLite + FTS5) ──> MCP server ──> aesthetics-director skill
```

Everything runs on your machine. The index holds 1,177 articles and about 9,300 relations between them.

## Tools

| Tool | What it does |
| --- | --- |
| `search_aesthetics(query?, decade?, color?, category?, limit=5)` | Full-text search, plus semantic search if you built that index. Filters also work without a query. |
| `get_aesthetic_profile(slug, sections=["profile","visuals"])` | Infobox facts, relations and only the sections you ask for. Accepts slug, title or alias. |
| `traverse_aesthetic_graph(slug, relations?, max_depth=2)` | Related styles, subgenres, parents, predecessors and successors. |
| `compare_aesthetics(slug_a, slug_b)` | Shared and unique colours, motifs and values. |
| `get_moodboard_images(slug, limit=4, width=448, include_image_blocks=False)` | Image URLs with licence tag and a `redistributable` flag. |
| `extract_color_palette(slug? \| image_url? \| local_path?, k=5)` | Dominant colours as hex, with share and nearest Tailwind colour. |

The skill works with these and also ships lists that need no server: style families, light, angles, composition, type,
colour, materials, visual and iconic styles, directors and edit effects, in
[`skills/aesthetics-director/references/`](skills/aesthetics-director/references/).

## Limits

- **Search in English.** German queries often miss without the semantic index. The skill translates the brief for you.
- **Wiki images can be blocked.** The image host sometimes refuses automated downloads. The skill then takes the
  colours named in the wiki text and marks its hex values as its own judgement.
- **Images are mostly reference only.** Few carry a licence; the rest are treated as not reusable.
- **Local apps only.** ChatGPT in the browser and grok.com cannot use it, because the server is never exposed to a
  network.

## Manual setup

<details>
<summary>Build the index yourself and register the server</summary>

```bash
uv sync                                   # core dependencies
mkdir -p data
# official dump (generated by Fandom, no scraping):
curl -o data/aesthetics_pages_current.xml.7z \
  https://s3.amazonaws.com/wikia_xml_dumps/a/ae/aesthetics_pages_current.xml.7z
uv run --with py7zr python -c "import py7zr; py7zr.SevenZipFile('data/aesthetics_pages_current.xml.7z').extractall('data')"
# (or download via https://aesthetics.fandom.com/wiki/Special:Statistics and extract with 7-Zip)
uv run src/ingest.py                      # ~5 s -> aesthetics.db
```

Use **absolute paths** to register it. Claude Code:

```bash
claude mcp add aesthetics-wiki -- uv run --project /ABS/PATH/aesthetics-skill python /ABS/PATH/aesthetics-skill/src/server.py
```

Claude Desktop (`claude_desktop_config.json`, then fully restart):

```json
{
  "mcpServers": {
    "aesthetics-wiki": {
      "command": "uv",
      "args": ["run", "--project", "/ABS/PATH/aesthetics-skill", "python", "/ABS/PATH/aesthetics-skill/src/server.py"]
    }
  }
}
```

`AESTHETICS_DB` overrides the database path.

To add the skill on its own: `cp -r skills/aesthetics-director ~/.claude/skills/`, or zip that folder and upload it
under **Customize → Skills** in Claude Desktop or on the web.

</details>

<details>
<summary>Optional semantic search</summary>

```bash
uv sync --extra embed && uv run src/ingest.py --embed
```

This builds a local multilingual-e5-base / sqlite-vec index over all ~12.5k chunks on the CPU (measured: ~35 min on
4 cores, ~2.5 GB one-time torch download, database grows to ~64 MB, queries ≈ 60 ms). Without it the server uses
full-text search only. The plugin install does not use it.

</details>

<details>
<summary>Page check, search check and tests</summary>

- `node skills/aesthetics-director/scripts/check_page.cjs page.html` renders a page at 1280 px and 390 px, prints a
  short report and writes a screenshot per width. It exits 1 on errors such as horizontal overflow or missing fonts.
  Needs Node and Playwright (`npm i -D playwright && npx playwright install chromium`).
- `uv run python eval/run.py` runs the English and German queries in `eval/queries.jsonl` against your `aesthetics.db`.
- `uv run --extra dev pytest` runs the tests on a small fixture, no dump needed.

Behind a TLS-inspecting proxy, set `SSL_CERT_FILE` to your CA bundle and do not disable verification.

</details>

<details>
<summary>What is in the database</summary>

Tables: `aesthetics`, `aliases` (redirects and other names), `chunks` + `chunks_fts`, `chunks_vec` (only with
`--embed`), `aesthetic_edges`, `aesthetic_images`, `meta`.

Facts checked against the real dump, which differ from what the wiki UI suggests:

- Infobox parameters are `decade_of_origin`, `key_colours`, `key_motifs`, `key_values`, `other_names`,
  `related_aesthetics`, `subgenres`, `preceded_by`, `succeeded_by` (once misspelt `suceded_by`), `overlaps_with`.
- 1,177 articles (1,145 with an infobox) after dropping 1,299 redirects; ~12.5k chunks, ~9.3k edges.
- Only ~1.3k of the ~27.5k `File:` pages carry a licence template. The rest are stored as `unknown` and treated as
  **not redistributable**.
- The dump contains no image URLs and `Special:FilePath` is blocked for non-browser clients, so the image path is
  rebuilt from the MD5 of the file name.

</details>

## Security

The MCP tools only read. Image inputs are a local path or an `http(s)` URL, never base64. URLs are checked against
server-side request forgery (public addresses only, ports 80 and 443, every redirect re-checked, 8 MB cap, images
only). Details and the one remaining risk: [docs/SECURITY.md](docs/SECURITY.md).

## Licence and attribution

The code is MIT, see [LICENSE](LICENSE). Wiki content is © Aesthetics Wiki contributors under **CC BY-SA 3.0**. Every
tool result carries the wiki URL and an `attribution` field; keep it when you pass content on. The repository ships no
wiki text and no wiki images. This project is not affiliated with Fandom or the Aesthetics Wiki.
