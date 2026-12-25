"""Start src/server.py on a tiny fixture database and call it over stdio, like a real MCP client."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

import ingest  # noqa: E402
from conftest import FIXTURE_XML  # noqa: E402

# offline tools only; the two image tools would download from the wiki CDN
CALLS = [
    ("search_aesthetics", {"query": "pink hearts"}),
    ("get_aesthetic_profile", {"slug": "alpha-core"}),
    ("traverse_aesthetic_graph", {"slug": "alpha-core"}),
    ("compare_aesthetics", {"slug_a": "alpha-core", "slug_b": "beta-wave"}),
]


async def run(db: Path) -> int:
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "src" / "server.py")],
                                   env={**os.environ, "AESTHETICS_DB": str(db)})
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        print("tools:", ", ".join(t.name for t in (await session.list_tools()).tools))
        failed = 0
        for name, args in CALLS:
            result = await session.call_tool(name, args)
            text = result.content[0].text if result.content else ""
            ok = not result.isError and "alpha" in text.lower()
            failed += not ok
            print("ok  " if ok else "FAIL", name, "" if ok else text[:200])
        return failed


with tempfile.TemporaryDirectory() as tmp:
    xml, db = Path(tmp, "dump.xml"), Path(tmp, "aesthetics.db")
    xml.write_text(FIXTURE_XML, encoding="utf-8")
    ingest.build(xml, db, verbose=False)
    sys.exit(1 if asyncio.run(run(db)) else 0)
