"""First-run setup: download the official wiki dump and build the index in the background."""
from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import threading
from pathlib import Path

import httpx
import py7zr

import ingest

DUMP_URL = "https://s3.amazonaws.com/wikia_xml_dumps/a/ae/aesthetics_pages_current.xml.7z"
XML_NAME = "aesthetics_pages_current.xml"

_lock = threading.Lock()
_thread: threading.Thread | None = None
_error: str | None = None
_updating = False


def download_and_build(db_path: Path, url: str = DUMP_URL) -> None:
    """Build into a temporary directory and move the finished database into place in one step."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=db_path.parent) as tmp:
        archive = Path(tmp) / "dump.7z"
        with httpx.stream("GET", url, timeout=60) as r, archive.open("wb") as f:
            r.raise_for_status()
            shutil.copyfileobj(_Reader(r.iter_bytes()), f)
        with py7zr.SevenZipFile(archive) as z:
            z.extract(path=tmp, targets=[XML_NAME])
        built = Path(tmp) / "aesthetics.db"
        ingest.build(Path(tmp) / XML_NAME, built, verbose=False)
        os.replace(built, db_path)


def outdated(db_path: Path) -> bool:
    """True when an older ingest.py built the index. One with embeddings is never replaced unasked."""
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        try:   # closed before a rebuild: Windows cannot replace a file that is open
            meta = dict(conn.execute("SELECT key, value FROM meta"))
        finally:
            conn.close()
        return "embed_model" not in meta and int(meta.get("index_version", 1)) < ingest.INDEX_VERSION
    except (sqlite3.Error, ValueError):
        return False


def update(db_path: Path) -> str | None:
    """Rebuild an outdated index, once per process. Returns what to tell the caller while that runs,
    and None when the existing index is the one to use: it is current, or the rebuild failed."""
    global _updating
    if _updating:
        if _thread is not None and _thread.is_alive():
            return "The wiki index is being updated. Retry in about a minute."
        return None
    if not outdated(db_path):
        return None
    _updating = True
    start(db_path)
    return "The wiki index is being updated. Retry in about a minute."


class _Reader:
    """File-like view of an iterator of byte chunks."""

    def __init__(self, chunks):
        self.chunks = chunks

    def read(self, _size: int = -1) -> bytes:
        return next(self.chunks, b"")


def _run(db_path: Path) -> None:
    global _error
    try:
        download_and_build(db_path)
    except Exception as exc:
        _error = f"{type(exc).__name__}: {exc}"


def start(db_path: Path) -> str:
    """Start the setup once (again after a failure) and say what is going on."""
    global _thread, _error
    with _lock:
        if _thread is None or not _thread.is_alive():
            previous, _error = _error, None
            _thread = threading.Thread(target=_run, args=(db_path,), daemon=True)
            _thread.start()
            if previous:
                return f"Setting up the index failed ({previous}). Trying again - retry in a minute."
    return "First run: the wiki index is being downloaded and built. Retry in about a minute."
