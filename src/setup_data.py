"""First-run setup: download the official wiki dump and build the index in the background."""
from __future__ import annotations

import os
import shutil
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
