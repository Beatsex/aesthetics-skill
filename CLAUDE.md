# aesthetics-skill

Local, offline index of the Aesthetics Wiki, a read-only MCP server (stdio) and the `aesthetics-director` skill.
Read `docs/PRODUCT.md` before adding features, `docs/DESIGN.md` before changing tool output or the skill,
and `docs/SECURITY.md` before touching downloads, file access or the database.

## Commands

```bash
uv sync --extra dev                 # install, including pytest
uv run --extra dev pytest           # tests, no wiki dump needed
uv run src/ingest.py [--embed]      # data/aesthetics_pages_current.xml -> aesthetics.db
uv run src/server.py                # MCP server on stdio
```

Getting the dump and registering the server: see `README.md`.

## Layout

- `src/` – `server.py` (MCP tools), `ingest.py` (dump to SQLite), `colors.py`, `netsafe.py`, `setup_data.py` (first-run download), `install_apps.py` (setup for other apps), `tailwind_colors.json`
- `.claude-plugin/` – plugin and marketplace manifest
- `tests/` – pytest, with a tiny wiki fixture in `conftest.py`
- `skills/aesthetics-director/` – the skill that ships to users
- `.claude/skills/verify/` – how to prove a change works
- `docs/` – product, design and security

## Conventions

- `src/` holds flat modules, not a package. They import each other by name (`import colors`).
- A change to the rows `ingest.py` writes bumps `INDEX_VERSION` there, so installed plugins rebuild their index.
  Users only get a change once the version in `pyproject.toml` and `plugin.json` goes up.
- MCP tools stay read-only. Logic lives in plain functions that take `conn`, the `@mcp.tool()` wrappers stay thin,
  so tests can call the functions directly.
- Core dependencies stay light. Anything heavy goes in an optional extra and the server works without it.
- A new or renamed tool is also added to `README.md`, the skill and `tests/test_skill.py`.
- Never commit `data/` or `*.db`.
- Before calling work done, run the `verify` skill.
