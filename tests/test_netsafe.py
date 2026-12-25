import io
import socket

import httpx
import pytest
from PIL import Image

import netsafe
import server


def resolver_for(ip):
    def r(host, port, type=None):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]
    return r


PUBLIC = resolver_for("93.184.216.34")


@pytest.mark.parametrize("url", [
    "file:///etc/passwd", "ftp://example.com/x.png", "gopher://example.com", "http://", "javascript:alert(1)",
    "http://user:pw@example.com/x.png", "http://example.com:8080/x.png", "http://example.com:22/",
])
def test_rejects_bad_urls(url):
    with pytest.raises(netsafe.UnsafeURL):
        netsafe.check_url(url, PUBLIC)


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.1", "172.16.0.1", "169.254.169.254",
                                "0.0.0.0", "::1", "fe80::1", "fc00::1", "::ffff:127.0.0.1", "100.64.0.1"])
def test_rejects_non_public_addresses(ip):
    with pytest.raises(netsafe.UnsafeURL):
        netsafe.check_url("https://evil.example/x.png", resolver_for(ip))


def test_rejects_if_any_resolved_address_is_private():
    def mixed(host, port, type=None):
        return [(socket.AF_INET, 1, 6, "", ("93.184.216.34", port)), (socket.AF_INET, 1, 6, "", ("127.0.0.1", port))]
    with pytest.raises(netsafe.UnsafeURL):
        netsafe.check_url("https://rebind.example/x.png", mixed)


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (32, 32), (10, 200, 30)).save(buf, "PNG")
    return buf.getvalue()


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), follow_redirects=False)


def test_fetch_ok_and_size_cap():
    ok = client(lambda req: httpx.Response(200, content=png_bytes(), headers={"content-type": "image/png"}))
    data, ctype = netsafe.fetch_bytes("https://cdn.example/a.png", resolver=PUBLIC, client=ok)
    assert ctype == "image/png" and data.startswith(b"\x89PNG")
    with pytest.raises(ValueError, match="too large"):
        netsafe.fetch_bytes("https://cdn.example/a.png", max_bytes=100, resolver=PUBLIC, client=ok)


def test_fetch_rejects_non_images():
    html = client(lambda req: httpx.Response(200, content=b"<html>", headers={"content-type": "text/html"}))
    with pytest.raises(ValueError, match="not an image"):
        netsafe.fetch_bytes("https://cdn.example/", resolver=PUBLIC, client=html)


def test_redirect_to_private_host_is_blocked_and_loops_capped():
    def resolver(host, port, type=None):
        return resolver_for("127.0.0.1" if host == "internal.example" else "93.184.216.34")(host, port)

    hop = client(lambda req: httpx.Response(302, headers={"location": "http://internal.example/secret.png"}))
    with pytest.raises(netsafe.UnsafeURL):
        netsafe.fetch_bytes("https://cdn.example/a.png", resolver=resolver, client=hop)
    loop = client(lambda req: httpx.Response(302, headers={"location": "https://cdn.example/again.png"}))
    with pytest.raises(netsafe.UnsafeURL, match="redirects"):
        netsafe.fetch_bytes("https://cdn.example/a.png", resolver=PUBLIC, client=loop)


def test_palette_tool_inputs(conn, tmp_path):
    img = tmp_path / "x.png"
    Image.new("RGB", (40, 40), (255, 128, 0)).save(img)
    res = server.palette_result(conn, None, None, str(img), 3)
    assert res["palette"][0]["hex"] == "#ff8000" and res["palette"][0]["tailwind"]["name"].startswith(("orange", "amber"))
    for args in [(None, None, None), ("alpha-core", None, str(img)), (None, "https://a.example/x.png", str(img))]:
        with pytest.raises(ValueError, match="exactly one"):
            server.palette_result(conn, *args, 3)
    with pytest.raises(ValueError, match="not a file"):
        server.palette_result(conn, None, None, str(tmp_path / "missing.png"), 3)
    (tmp_path / "t.txt").write_text("hello")
    with pytest.raises(ValueError, match="not a readable image"):
        server.palette_result(conn, None, None, str(tmp_path / "t.txt"), 3)
    with pytest.raises(netsafe.UnsafeURL):
        server.palette_result(conn, None, "http://127.0.0.1/x.png", None, 3)


def test_palette_skips_a_deleted_hero_image(conn, monkeypatch):
    asked = []

    def fetch(url):
        asked.append(url)
        if len(asked) == 1:
            req = httpx.Request("GET", url)
            raise httpx.HTTPStatusError("404", request=req, response=httpx.Response(404, request=req))
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), (255, 128, 0)).save(buf, "PNG")
        return buf.getvalue(), "image/png"

    monkeypatch.setattr(netsafe, "fetch_bytes", fetch)
    res = server.palette_result(conn, "alpha-core", None, None, 1)
    assert len(asked) == 2 and res["source_image"] == "Alpha2.jpg"
    assert res["palette"][0]["hex"] == "#ff8000"


@pytest.mark.parametrize("second, chosen, hexcode", [((255, 128, 0), "Alpha2.jpg", "#ff8000"),
                                                    ((255, 255, 255), None, "#ffffff")])
def test_palette_passes_over_a_mostly_white_image(conn, monkeypatch, second, chosen, hexcode):
    colours = iter([(255, 255, 255)])
    asked = []

    def fetch(url):
        asked.append(url)
        buf = io.BytesIO()
        Image.new("RGB", (8, 8), next(colours, second)).save(buf, "PNG")
        return buf.getvalue(), "image/png"

    monkeypatch.setattr(netsafe, "fetch_bytes", fetch)
    res = server.palette_result(conn, "alpha-core", None, None, 1)
    assert res["palette"][0]["hex"] == hexcode
    if chosen:
        assert res["source_image"] == chosen
    else:                      # everything is white: the first image stays
        assert res["source_image"] != "Alpha2.jpg"


def test_resized_jpeg_shrinks():
    big = Image.new("RGB", (2000, 1000), (1, 2, 3))
    out = Image.open(io.BytesIO(server.resized_jpeg(big, 448)))
    assert out.size == (448, 224) and out.format == "JPEG"
