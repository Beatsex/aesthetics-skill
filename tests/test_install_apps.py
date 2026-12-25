import json
import tomllib

import pytest

import install_apps as ia


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ("AESTHETICS_DB", "CODEX_HOME", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(var, raising=False)


def read(home, *parts):
    text = home.joinpath(*parts).read_text()
    return tomllib.loads(text) if parts[-1].endswith(".toml") else json.loads(text)


def test_installs_skill_and_server_for_every_app(tmp_path):
    assert ia.install(list(ia.APPS), tmp_path)
    assert (tmp_path / ".agents/skills/aesthetics-director/references/web-design.md").is_file()
    command, *args = ia.server_command()
    for parts in ((".codex", "config.toml"), (".grok", "config.toml")):
        entry = read(tmp_path, *parts)["mcp_servers"][ia.NAME]
        assert (entry["command"], entry["args"], entry["startup_timeout_sec"]) == (command, args, 60)
    assert read(tmp_path, ".config", "opencode", "opencode.json")["mcp"][ia.NAME]["command"] == [command, *args]
    assert read(tmp_path, ".gemini", "config", "mcp_config.json")["mcpServers"][ia.NAME]["args"] == args


def test_keeps_other_settings_backs_up_and_is_repeatable(tmp_path, monkeypatch):
    toml = tmp_path / ".codex" / "config.toml"
    toml.parent.mkdir()
    before = 'model = "x"\n\n[mcp_servers.aesthetics-wiki]\ncommand = "old"\n\n[mcp_servers.aesthetics-wiki.env]\nA = "1"\n\n[mcp_servers.other]\ncommand = "y"\n'
    toml.write_text(before)
    oc = tmp_path / ".config" / "opencode" / "opencode.json"
    oc.parent.mkdir(parents=True)
    oc.write_text('{"model": "m", "mcp": {"servers": {"other": {}}}}')

    assert ia.install(["codex", "opencode"], tmp_path)
    data = tomllib.loads(toml.read_text())
    assert data["model"] == "x" and data["mcp_servers"]["other"] == {"command": "y"}
    assert "env" not in data["mcp_servers"][ia.NAME]
    assert toml.with_name("config.toml.bak").read_text() == before
    assert set(json.loads(oc.read_text())["mcp"]["servers"]) == {"other", ia.NAME}

    after = toml.read_text()
    assert ia.install(["codex", "opencode"], tmp_path)
    assert toml.read_text() == after and toml.with_name("config.toml.bak").read_text() == before


def test_database_override_reaches_every_app(tmp_path, monkeypatch):
    monkeypatch.setenv("AESTHETICS_DB", str(tmp_path / "x.db"))
    assert ia.install(list(ia.APPS), tmp_path)
    assert read(tmp_path, ".codex", "config.toml")["mcp_servers"][ia.NAME]["env"] == ia.server_env()
    assert read(tmp_path, ".config", "opencode", "opencode.json")["mcp"][ia.NAME]["environment"] == ia.server_env()


@pytest.mark.parametrize("app,path,content", [
    ("opencode", ".config/opencode/opencode.jsonc", '{\n  // mine\n  "model": "m"\n}\n'),
    ("antigravity", ".gemini/config/mcp_config.json", "[1]"),
    ("codex", ".codex/config.toml", "mcp_servers = {}\n"),
    ("grok", ".grok/config.toml", "not toml ["),
])
def test_leaves_a_file_it_cannot_edit(tmp_path, capsys, app, path, content):
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_text(content)
    assert not ia.install([app], tmp_path)
    assert file.read_text() == content
    assert "yourself" in capsys.readouterr().out
