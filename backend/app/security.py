"""Request guards for a single-user app with no login.

Atlas trusts whoever can reach it, so these guards decide which requests are allowed to reach it:

* **Host check** (DNS-rebinding guard). A hostile website can point its own domain at 127.0.0.1 and
  then talk to Atlas as if it were same-origin. The browser still sends that domain in the ``Host``
  header, so only loopback names, IP literals (which cannot be rebound) and hosts listed in
  ``ATLAS_ALLOWED_HOSTS`` are accepted.
* **Origin check** (cross-site request guard). Browsers send ``multipart/form-data`` and similar
  "simple" POSTs to other sites without a CORS preflight. Any request that changes state must come
  from Atlas's own origin, the Vite dev server, or an origin listed in ``ATLAS_ALLOWED_ORIGINS``.
  Requests with no ``Origin`` header (curl, scripts) are allowed unless the browser marks them
  ``Sec-Fetch-Site: cross-site``.
"""

from __future__ import annotations

import ipaddress
import json
import os
from typing import Any, Awaitable, Callable
from urllib.parse import urlsplit

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
DEV_ORIGINS = frozenset({"http://localhost:5173", "http://127.0.0.1:5173"})
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def _env_list(name: str) -> list[str]:
    return [item.strip() for item in os.environ.get(name, "").split(",") if item.strip()]


def _strip_port(host: str) -> str:
    host = host.strip().lower()
    if host.startswith("["):  # [::1]:8000
        end = host.find("]")
        return host[1:end] if end != -1 else host
    if host.count(":") == 1:  # name:port or v4:port; bare IPv6 has several colons
        host = host.split(":", 1)[0]
    return host.rstrip(".")


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def is_loopback_host(host: str) -> bool:
    """True for names/addresses that only accept connections from this machine."""
    host = _strip_port(host)
    if host in LOOPBACK_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


class RequestGuard:
    """Pure ASGI middleware applying the Host and Origin checks described above."""

    def __init__(self, app: Callable[..., Awaitable[Any]], allowed_hosts: list[str] | None = None,
                 allowed_origins: list[str] | None = None) -> None:
        self.app = app
        hosts = _env_list("ATLAS_ALLOWED_HOSTS") if allowed_hosts is None else allowed_hosts
        self.any_host = "*" in hosts
        self.allowed_hosts = LOOPBACK_HOSTS | {_strip_port(h) for h in hosts if h != "*"}
        origins = _env_list("ATLAS_ALLOWED_ORIGINS") if allowed_origins is None else allowed_origins
        self.allowed_origins = DEV_ORIGINS | {o.rstrip("/").lower() for o in origins}

    def host_allowed(self, host_header: str) -> bool:
        host = _strip_port(host_header)
        if not host:
            return False
        return self.any_host or host in self.allowed_hosts or _is_ip_literal(host)

    def origin_allowed(self, method: str, host_header: str, origin: str | None, fetch_site: str | None) -> bool:
        if method in SAFE_METHODS:
            return True
        if origin is None:
            return (fetch_site or "").lower() != "cross-site"
        origin = origin.strip().rstrip("/").lower()
        if origin in self.allowed_origins:
            return True
        parts = urlsplit(origin)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            return False  # includes the opaque "null" origin
        return parts.netloc == host_header.strip().lower()

    async def __call__(self, scope: dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
        host = headers.get("host", "")
        if not self.host_allowed(host):
            await _reject(scope, send, 400, "Host not allowed. Add it to ATLAS_ALLOWED_HOSTS to reach Atlas through this name.")
            return
        method = scope.get("method", "GET").upper() if scope["type"] == "http" else "GET"
        if scope["type"] == "websocket":
            method = "POST"  # treat a websocket handshake as state-changing
        if not self.origin_allowed(method, host, headers.get("origin"), headers.get("sec-fetch-site")):
            await _reject(scope, send, 403, "Cross-site request blocked. Add the site to ATLAS_ALLOWED_ORIGINS if you trust it.")
            return
        await self.app(scope, receive, send)


async def _reject(scope: dict[str, Any], send: Callable, status: int, detail: str) -> None:
    if scope["type"] == "websocket":
        await send({"type": "websocket.close", "code": 1008})
        return
    body = json.dumps({"detail": detail}).encode()
    await send({
        "type": "http.response.start",
        "status": status,
        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
    })
    await send({"type": "http.response.body", "body": body})
