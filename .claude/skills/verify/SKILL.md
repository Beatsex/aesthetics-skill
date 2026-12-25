---
name: verify
description: Prove a change to aesthetics-skill works before calling it done. Use after editing anything in src/, tests/, skills/ or examples/.
---

# Verify

Report what you ran and what it printed. "Should work" is not a result.

1. **Tests:** `uv run --extra dev pytest -q`. A bug fix comes with a test that fails without it.
2. **Real server, over stdio** (for changes in `src/`): `uv run python .claude/skills/verify/smoke.py`.
   It builds a tiny database from the test fixture, starts `src/server.py` and calls it through an MCP client.
   Extend it when you add a tool.
3. **Real data** (for changes to parsing or ranking): if `data/aesthetics_pages_current.xml` exists, run
   `uv run src/ingest.py`, compare the printed counts with those in `README.md` and try one search for the case
   you changed. If the dump is missing, say that this step was skipped.
4. **Skill changes** (`skills/aesthetics-director/`): run one realistic brief with the MCP server connected and
   check the answer against "Output structure" and "Rules" in the skill. The tests only check names and frontmatter.
5. **Demo pages** (`examples/`): open the page in a browser, take a screenshot at desktop and phone width, look at
   both, and check them against `docs/DESIGN.md`.
