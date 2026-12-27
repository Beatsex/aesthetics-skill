import json
import sqlite3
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


def _set_meta(db, sql):
    conn = sqlite3.connect(db)
    conn.execute(sql)
    conn.commit()
    conn.close()


def test_outdated_index_is_rebuilt_once_then_used_even_if_that_fails(fixture_db, monkeypatch):
    db = Path(fixture_db[0])
    assert not setup_data.outdated(db)
    _set_meta(db, "DELETE FROM meta WHERE key='index_version'")   # as built before 0.1.2
    assert setup_data.outdated(db)

    calls = []

    def fail(path):
        calls.append(path)
        raise OSError("offline")

    monkeypatch.setattr(setup_data, "download_and_build", fail)
    monkeypatch.setattr(setup_data, "_thread", None)
    monkeypatch.setattr(setup_data, "_error", None)
    monkeypatch.setattr(setup_data, "_updating", False)
    assert "updated" in setup_data.update(db)
    setup_data._thread.join(5)
    assert setup_data.update(db) is None
    assert calls == [db]


def test_index_with_embeddings_is_not_replaced(fixture_db):
    db = Path(fixture_db[0])
    _set_meta(db, "DELETE FROM meta WHERE key='index_version'")
    _set_meta(db, "INSERT INTO meta VALUES ('embed_model', 'x')")
    assert not setup_data.outdated(db)
