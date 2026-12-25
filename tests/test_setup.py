import json
from pathlib import Path

import pytest

import setup_data

ROOT = Path(__file__).resolve().parents[1]


def test_plugin_manifests_agree():
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
    market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    assert market["plugins"][0]["name"] == plugin["name"]
    server = plugin["mcpServers"]["aesthetics-wiki"]
    assert (ROOT / server["args"][-1].replace("${CLAUDE_PLUGIN_ROOT}/", "")).is_file()


def test_failed_download_leaves_no_database(tmp_path, monkeypatch):
    def boom(*a, **k):
        raise OSError("offline")

    monkeypatch.setattr(setup_data.httpx, "stream", boom)
    with pytest.raises(OSError):
        setup_data.download_and_build(tmp_path / "x.db")
    assert list(tmp_path.iterdir()) == []
