#!/usr/bin/env python3
"""Connect the MCP server and the skill to other agent apps on this machine.

Run:  uv run src/install_apps.py                  (every app that is found)
      uv run src/install_apps.py codex opencode   (only these)

Builds the index if it is missing, copies the skill to ~/.agents/skills (all supported apps read it)
and adds one `aesthetics-wiki` entry to each app's MCP config. Other entries stay as they are and a
changed config file is backed up to <name>.bak first. A file that cannot be edited safely is left
alone and the entry to add by hand is printed. Run it again after moving the repository.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / "skills" / "aesthetics-director"
NAME = "aesthetics-wiki"
TIMEOUT_S = 60   # Codex allows 10 s by default, too short for a first `uv run`


class Manual(Exception):
    """The config cannot be edited safely; the message says what to add by hand."""


def server_command() -> list[str]:
    # Absolute path to uv: apps started from the desktop often have a shorter PATH than the terminal.
    return [shutil.which("uv") or "uv", "run", "--project", str(REPO), "python", str(REPO / "src" / "server.py")]


def server_env() -> dict[str, str]:
    db = os.environ.get("AESTHETICS_DB")
    return {"AESTHETICS_DB": str(Path(db).resolve())} if db else {}


def write(path: Path, text: str) -> str:
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            return f"{path} already up to date"
        shutil.copy2(path, path.with_name(path.name + ".bak"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return f"added to {path}"


def add_json(path: Path, keys: tuple[str, ...], entry: dict) -> str:
    by_hand = entry
    for key in reversed((*keys, NAME)):
        by_hand = {key: by_hand}
    manual = Manual(f"{path} is not plain JSON (comments?). Add this to it yourself:\n{json.dumps(by_hand, indent=2)}")
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        config = json.loads(old) if old.strip() else {}
        node = config
        for key in keys:
            node = node.setdefault(key, {})
        if node.get(NAME) == entry:
            return f"{path} already up to date"
        node[NAME] = entry
    except (ValueError, AttributeError, TypeError) as exc:
        raise manual from exc
    return write(path, json.dumps(config, indent=2, ensure_ascii=False) + "\n")


def add_toml(path: Path, timeout_key: str) -> str:
    command, *args = server_command()
    entry = {"command": command, "args": args, timeout_key: TIMEOUT_S}
    block = f"[mcp_servers.{NAME}]\n" + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in entry.items())
    if env := server_env():
        entry["env"] = env
        block += f"env = {{ {', '.join(f'{k} = {json.dumps(v, ensure_ascii=False)}' for k, v in env.items())} }}\n"
    manual = Manual(f"{path} could not be edited. Put this into it yourself:\n{block}")
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    try:
        if tomllib.loads(old).get("mcp_servers", {}).get(NAME) == entry:
            return f"{path} already up to date"
        # drop an older entry of ours, including its sub-tables, up to the next other table
        rest = re.sub(rf'(?ms)^\[mcp_servers\.["\']?{NAME}["\']?[\].].*?(?=^\[|\Z)', "", old).rstrip()
        new = f"{rest}\n\n{block}" if rest else block
        if tomllib.loads(new)["mcp_servers"][NAME] != entry:
            raise manual
    except (ValueError, AttributeError) as exc:
        raise manual from exc
    return write(path, new)


def codex_home(home: Path) -> Path:
    return Path(os.environ.get("CODEX_HOME") or home / ".codex")


def opencode_home(home: Path) -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "opencode"


def add_opencode(home: Path) -> str:
    folder = opencode_home(home)
    path = next((p for p in (folder / "opencode.jsonc", folder / "opencode.json") if p.exists()),
                folder / "opencode.json")
    entry: dict = {"type": "local", "command": server_command()}
    if env := server_env():
        entry["environment"] = env
    # OpenCode 2 nests servers under mcp.servers but still reads the older flat form.
    try:
        nested = "servers" in json.loads(path.read_text(encoding="utf-8")).get("mcp", {})
    except (OSError, ValueError, AttributeError, TypeError):
        nested = False
    return add_json(path, ("mcp", "servers") if nested else ("mcp",), entry)


def add_antigravity(home: Path) -> str:
    command, *args = server_command()
    entry: dict = {"command": command, "args": args}
    if env := server_env():
        entry["env"] = env
    return add_json(home / ".gemini" / "config" / "mcp_config.json", ("mcpServers",), entry)


# name -> (command line program, config folder, writer)
APPS = {
    "codex": ("codex", codex_home, lambda h: add_toml(codex_home(h) / "config.toml", "startup_timeout_sec")),
    "opencode": ("opencode", opencode_home, add_opencode),
    "antigravity": ("agy", lambda h: h / ".gemini", add_antigravity),
    "grok": ("grok", lambda h: h / ".grok", lambda h: add_toml(h / ".grok" / "config.toml", "startup_timeout_sec")),
}


def detected(home: Path) -> list[str]:
    return [n for n, (program, folder, _) in APPS.items() if folder(home).is_dir() or shutil.which(program)]


def copy_skill(home: Path) -> Path:
    target = home / ".agents" / "skills" / SKILL.name
    shutil.copytree(SKILL, target, dirs_exist_ok=True)
    return target


def install(apps: list[str], home: Path) -> bool:
    """Set up the given apps; False if one of them needs a manual step."""
    print(f"skill: copied to {copy_skill(home)}")
    ok = True
    for name in apps:
        try:
            print(f"{name}: {APPS[name][2](home)}")
        except (Manual, OSError) as exc:
            ok = False
            print(f"{name}: {exc}")
    return ok


def ensure_index() -> None:
    db = Path(os.environ.get("AESTHETICS_DB") or REPO / "aesthetics.db")
    if not db.exists():
        import setup_data
        print("index: downloading the wiki dump and building the index (once) ...")
        setup_data.download_and_build(db)
    print(f"index: {db}")


def main(argv: list[str]) -> int:
    unknown = [a for a in argv if a not in APPS]
    if unknown:
        print(f"usage: uv run src/install_apps.py [{' '.join(APPS)}]")
        return 0 if unknown[0] in ("-h", "--help") else 2
    home = Path.home()
    apps = argv or detected(home)
    if not apps:
        print(f"No supported app found. Name one: {', '.join(APPS)}")
        return 1
    ensure_index()
    ok = install(apps, home)
    print("Restart the app, then ask it for an aesthetic.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
