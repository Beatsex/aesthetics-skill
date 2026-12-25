#!/usr/bin/env python3
"""Rank of the first expected aesthetic for each query in queries.jsonl. Needs aesthetics.db.

Run:  uv run python eval/run.py
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
import server  # noqa: E402

conn = server.connect()
hits: dict[str, list[bool]] = {}
for line in (HERE / "queries.jsonl").read_text().splitlines():
    q = json.loads(line)
    found = [r["slug"] for r in server.search(conn, q["query"], limit=5)]
    rank = next((i for i, slug in enumerate(found, 1) if slug in q["expect"]), None)
    hits.setdefault(q["lang"], []).append(rank is not None)
    print(q["lang"], rank or "-", q["query"], "->", found[:3])
for lang, h in hits.items():
    print(f"{lang}: {sum(h)}/{len(h)} in the top 5")
