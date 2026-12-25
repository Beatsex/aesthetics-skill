import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "aesthetics-director" / "scripts" / "check_page.cjs"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")


def check(tmp_path, *args):
    return subprocess.run(["node", str(SCRIPT), *args], cwd=tmp_path, capture_output=True, text=True, timeout=90)


def test_usage_and_missing_file(tmp_path):
    assert check(tmp_path).returncode == 2
    result = check(tmp_path, "nope.html")
    assert result.returncode == 2 and "no such file" in result.stdout


def test_reports_overflow_or_says_it_could_not_check(tmp_path):
    (tmp_path / "ok.html").write_text("<body style='font-family:serif;background:#eee'><p>Hello</p></body>")
    (tmp_path / "wide.html").write_text("<body style='font-family:serif'><div style='width:2000px'>x</div></body>")
    result = check(tmp_path, "ok.html")
    if result.returncode == 3:                      # Playwright or Chromium is optional
        assert "not checked" in result.stdout
        pytest.skip("Playwright is not installed")
    assert result.returncode == 0, result.stdout
    (tmp_path / "gap.html").write_text("<style>html{background:#000}body{background:#fff}</style><body>x</body>")
    assert "body covers" in check(tmp_path, "gap.html").stdout
    result = check(tmp_path, "wide.html")
    assert result.returncode == 1 and "horizontal overflow" in result.stdout
