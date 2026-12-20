"""SSRF-safe image download for the MCP tools.

Rules: http/https only, ports 80/443 only, every hop (including redirects) must
resolve exclusively to public IPs, hard size cap, hard timeout, no base64 inputs.

Residual risk (documented): the hostname is resolved once for validation and again
by the HTTP client, so a DNS-rebinding attacker could in theory flip the answer in
between. For a local, single-user stdio server fed by the user's own prompts that
trade-off is accepted; pin IPs via a custom transport if this is ever exposed remotely.
"""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

import httpx

MAX_BYTES = 8_000_000
MAX_REDIRECTS = 4
ALLOWED_PORTS = {80, 443}


class UnsafeURL(ValueError):
    """The URL is not allowed to be fetched."""


def _is_public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip.split("%")[0])
    if getattr(addr, "ipv4_mapped", None):
        addr = addr.ipv4_mapped
    return addr.is_global and not (addr.is_multicast or addr.is_reserved or addr.is_link_local)


def check_url(url: str, resolver=socket.getaddrinfo) -> str:
    """Validate ``url``; return it unchanged or raise :class:`UnsafeURL`."""
    parts = urlsplit(url.strip())
    if parts.scheme not in ("http", "https"):
        raise UnsafeURL("only http/https URLs are allowed")
    if not parts.hostname:
        raise UnsafeURL("URL has no host")
    if parts.username or parts.password:
        raise UnsafeURL("credentials in URLs are not allowed")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    if port not in ALLOWED_PORTS:
        raise UnsafeURL(f"port {port} is not allowed")
    try:
        infos = resolver(parts.hostname, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UnsafeURL(f"cannot resolve {parts.hostname}: {exc}") from exc
    ips = {info[4][0] for info in infos}
    if not ips or not all(_is_public(ip) for ip in ips):
        raise UnsafeURL(f"{parts.hostname} resolves to a non-public address")
    return url.strip()


def fetch_bytes(url: str, max_bytes: int = MAX_BYTES, timeout: float = 15.0,
                resolver=socket.getaddrinfo, client: httpx.Client | None = None) -> tuple[bytes, str]:
    """Download an image. Returns ``(data, content_type)``."""
    own = client is None
    client = client or httpx.Client(follow_redirects=False, timeout=timeout,
                                    headers={"User-Agent": "aesthetics-local-mcp/0.1"})
    try:
        for _ in range(MAX_REDIRECTS + 1):
            check_url(url, resolver)
            with client.stream("GET", url) as resp:
                if resp.is_redirect:
                    location = resp.headers.get("location")
                    if not location:
                        raise UnsafeURL("redirect without Location header")
                    url = urljoin(url, location)
                    continue
                resp.raise_for_status()
                ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
                if not ctype.startswith("image/"):
                    raise ValueError(f"not an image (content-type {ctype or 'unknown'})")
                length = resp.headers.get("content-length")
                if length and length.isdigit() and int(length) > max_bytes:
                    raise ValueError(f"image too large ({length} bytes > {max_bytes})")
                buf = bytearray()
                for chunk in resp.iter_bytes():
                    buf.extend(chunk)
                    if len(buf) > max_bytes:
                        raise ValueError(f"image too large (> {max_bytes} bytes)")
                return bytes(buf), ctype
        raise UnsafeURL("too many redirects")
    finally:
        if own:
            client.close()
