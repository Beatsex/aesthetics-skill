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


def test_warns_when_blocks_touch_but_not_for_full_width_bands(tmp_path):
    head = "<style>body{margin:0;font-family:serif}section{margin:0 40px}p{margin:0}</style>"
    box = "<section style='background:#ddd'><p>Box</p></section>"
    (tmp_path / "glued.html").write_text(head + "<section style='border-bottom:1px solid'><p>List</p></section>" + box)
    (tmp_path / "spaced.html").write_text(head + "<section><p>List</p></section>"
                                          + box.replace("background", "margin-top:40px;background"))
    (tmp_path / "bands.html").write_text(head + "<section style='margin:0;background:#ddd'><p>A</p></section>"
                                         "<section style='margin:0;background:#bbb'><p>B</p></section>")
    result = check(tmp_path, "glued.html")
    if result.returncode == 3:
        pytest.skip("Playwright is not installed")
    assert "blocks touch" in result.stdout, result.stdout
    for name in ("spaced.html", "bands.html"):
        assert "blocks touch" not in check(tmp_path, name).stdout


def test_warns_when_a_headline_is_clipped_by_its_box(tmp_path):
    box = "<div style='width:200px;overflow:hidden;font-family:serif'><h1 style='font-size:60px;white-space:nowrap'>"
    (tmp_path / "cut.html").write_text(box + "CONCETTA</h1></div>")
    (tmp_path / "fits.html").write_text(box + "Bar</h1></div>")
    result = check(tmp_path, "cut.html")
    if result.returncode == 3:
        pytest.skip("Playwright is not installed")
    assert "text cut off" in result.stdout, result.stdout
    assert "text cut off" not in check(tmp_path, "fits.html").stdout


def test_system_font_is_a_warning_but_a_missing_webfont_is_an_error(tmp_path):
    (tmp_path / "system.html").write_text("<p style='font-family:Georgia,serif'>Hello</p>")
    (tmp_path / "missing.html").write_text("<p style='font-family:Fraunces,serif'>Hello</p>")
    (tmp_path / "declared.html").write_text("<style>@font-face{font-family:Georgia;src:local('no-such-face')}</style>"
                                            "<p style='font-family:Georgia,serif'>Hello</p>")
    result = check(tmp_path, "system.html")
    if result.returncode == 3:
        pytest.skip("Playwright is not installed")
    assert result.returncode == 0 and 'system font "Georgia"' in result.stdout, result.stdout
    for name in ("missing.html", "declared.html"):
        result = check(tmp_path, name)
        assert result.returncode == 1 and "not loaded" in result.stdout, result.stdout
