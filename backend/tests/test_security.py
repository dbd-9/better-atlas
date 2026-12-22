from __future__ import annotations

import socket

import pytest
from fastapi.testclient import TestClient

from app import ai, config
from app.config import DATA_DIR
from app.main import app
from app.python_runner import run_code
from app.security import RequestGuard, is_loopback_host


@pytest.fixture
def guard() -> RequestGuard:
    async def noop(scope, receive, send):  # pragma: no cover - never called by these checks
        return None
    return RequestGuard(noop, allowed_hosts=["atlas.tailnet.ts.net"], allowed_origins=["https://atlas.home"])


@pytest.mark.parametrize("host, allowed", [
    ("127.0.0.1:8000", True), ("localhost:8000", True), ("[::1]:8000", True), ("192.168.1.20:8000", True),
    ("atlas.tailnet.ts.net", True), ("ATLAS.tailnet.ts.net.:443", True),
    ("rebind.attacker.example:8000", False), ("", False),
])
def test_host_check_blocks_dns_rebinding_names(guard, host, allowed):
    assert guard.host_allowed(host) is allowed


@pytest.mark.parametrize("method, origin, fetch_site, allowed", [
    ("GET", "https://evil.example", "cross-site", True),       # reads are never blocked by Origin
    ("POST", None, None, True),                                 # curl / scripts
    ("POST", None, "cross-site", False),
    ("POST", "http://127.0.0.1:8000", "same-origin", True),
    ("POST", "http://localhost:5173", "same-site", True),       # Vite dev proxy
    ("POST", "https://atlas.home", "cross-site", True),         # configured reverse proxy
    ("POST", "https://evil.example", "cross-site", False),
    ("DELETE", "http://127.0.0.1:9999", "same-site", False),    # another local dev server
    ("POST", "null", "cross-site", False),
])
def test_origin_check_blocks_cross_site_changes(guard, method, origin, fetch_site, allowed):
    assert guard.origin_allowed(method, "127.0.0.1:8000", origin, fetch_site) is allowed


def test_guards_apply_to_real_requests():
    with TestClient(app, base_url="http://rebind.attacker.example") as api:
        assert api.get("/api/health").status_code == 400
    with TestClient(app) as api:
        blocked = api.post("/api/practice/python/run", json={"code": "print(1)"}, headers={"Origin": "https://evil.example"})
        assert blocked.status_code == 403
        form = api.post("/api/review/upload", files={"file": ("x.txt", b"hi")}, headers={"Sec-Fetch-Site": "cross-site"})
        assert form.status_code == 403
        assert api.post("/api/practice/python/run", json={"code": "print(1)"}).json()["stdout"].strip() == "1"


def test_loopback_detection():
    assert is_loopback_host("127.0.0.1") and is_loopback_host("localhost:8000") and is_loopback_host("[::1]")
    assert not is_loopback_host("0.0.0.0") and not is_loopback_host("192.168.1.20")


def test_code_run_can_be_switched_off(monkeypatch, client):
    monkeypatch.setattr(config, "CODE_RUN_ENABLED", False)
    res = client.post("/api/practice/python/run", json={"code": "print(1)"})
    assert res.status_code == 403 and "ATLAS_ALLOW_CODE_RUN" in res.json()["detail"]
    assert client.post("/api/practice/python/check", json={"scenario_id": "py-bands", "code": "print(1)"}).status_code == 403
    assert client.get("/api/practice/python/scenarios").json()["code_run_enabled"] is False


@pytest.mark.parametrize("code", [
    f"print(open({str(DATA_DIR / 'atlas.db')!r}, 'rb').read(4))",
    "print(open('/etc/hosts').read())",
    "import os; os.open('../escape.txt', os.O_WRONLY | os.O_CREAT)",
    "import os; print(os.listdir('/'))",
    "import socket; socket.create_connection(('127.0.0.1', 8000))",
    "import os; os.system('echo hi')",
    "import subprocess",
    "import ctypes",
])
def test_sandbox_blocks_escape_attempts(code):
    res = run_code(code)
    assert res["exit_code"] != 0
    assert "Atlas Python lab" in res["stderr"]


def test_sandbox_keeps_normal_programs_working():
    code = (
        "import csv, datetime, json, math, pathlib, random, statistics, zoneinfo\n"
        "n = int(input())\n"
        "with open('quotation.txt', 'a') as fh: fh.write(f'{n * 2}\\n')\n"
        "print(open('quotation.txt').read().strip(), math.isqrt(n * n))\n"
    )
    res = run_code(code, "21\n")
    assert res["exit_code"] == 0, res["stderr"]
    assert res["stdout"].split() == ["42", "21"]
    tb = run_code("def f():\n    return 1 / 0\nf()")["stderr"]
    assert 'File "main.py", line 3' in tb and "sandbox_boot" not in tb


def test_sandbox_caps_console_output():
    res = run_code("while True:\n    print('x' * 1000)")
    assert len(res["stdout"]) <= 20_000


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:8000/api/settings", "http://localhost/", "http://192.168.1.1/", "http://169.254.169.254/latest/",
    "http://[::1]/", "http://0.0.0.0/", "http://2130706433/", "http://printer.local/", "file:///etc/passwd",
    "http://user:pw@example.com/",
])
def test_tutor_refuses_private_urls(url):
    assert ai._is_public_url(url) is False
    assert ai._fetch_page_text(url) == (url, "")


def test_tutor_rechecks_redirect_targets(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [(0, 0, 0, "", ("93.184.216.34" if host == "public.example" else "127.0.0.1", 0))])

    class Resp:
        def __init__(self, location):
            self.is_redirect = True
            self.headers = {"location": location}

    class Client:
        calls: list[str] = []

        def get(self, url):
            Client.calls.append(url)
            return Resp("http://internal.example/admin")

    assert ai._get_public(Client(), "http://public.example/") is None
    assert Client.calls == ["http://public.example/"]
