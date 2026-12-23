from __future__ import annotations

import asyncio
import socket
import sys

import pytest

from agents import tools


def run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize("url,expect", [
    ("file:///etc/passwd", "only http/https"),
    ("ftp://example.com/x", "only http/https"),
    ("http://127.0.0.1:6379/", "non-public"),
    ("http://localhost/", "non-public"),
    ("http://169.254.169.254/latest/meta-data/", "non-public"),
    ("http://10.0.0.5/", "non-public"),
    ("http://[::1]/", "non-public"),
])
def test_fetch_url_refuses_non_public_targets(url, expect):
    assert expect in run(tools.fetch_url(url))


def test_redirect_to_private_address_is_blocked(monkeypatch):
    calls = []

    class Resp:
        def __init__(self, status, headers=None, text=""):
            self.status_code, self.headers, self.text = status, headers or {}, text
            self.is_redirect = status in (301, 302)

    class Client:
        def __init__(self, *a, **k): ...
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, headers=None):
            calls.append(url)
            return Resp(302, {"location": "http://169.254.169.254/"}) if "public.example" in url else Resp(200, text="secret")

    async def fake_getaddrinfo(self, host, port, **kw):
        ip = "93.184.216.34" if host == "public.example" else host
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port))]

    monkeypatch.setattr(tools.httpx, "AsyncClient", Client)
    monkeypatch.setattr("asyncio.base_events.BaseEventLoop.getaddrinfo", fake_getaddrinfo)
    out = run(tools.fetch_url("http://public.example/"))
    assert "non-public" in out
    assert calls == ["http://public.example/"]  # the private hop was never requested


def test_run_python_cannot_see_secrets(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-should-not-leak")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/secret.json")
    out = run(tools.run_python("import os;print(sorted(k for k in os.environ if 'KEY' in k or 'GOOGLE' in k))"))
    assert out == "[]"


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="rlimits are POSIX")
def test_run_python_is_resource_limited():
    out = run(tools.run_python("x = bytearray(2 * 1024**3)\nprint('allocated')"))
    assert "allocated" not in out


@pytest.mark.parametrize("key", ["", "a:b", "../x", "x" * 65, "sp ace", "a\nb"])
def test_memory_keys_are_validated(key):
    assert run(tools.read_memory("ns", key)) == "memory_key_invalid"
    assert run(tools.write_memory("ns", key, "v")) == "memory_key_invalid"


def test_unknown_tool_and_missing_args_do_not_raise():
    assert run(tools.execute_tool("rm_rf", {})) == "unknown_tool: rm_rf"
    assert run(tools.execute_tool("web_search", {})).startswith("tool_error(web_search)")


def test_every_role_tool_exists_and_roles_never_get_unknown_tools():
    names = {s["name"] for s in tools.TOOL_SCHEMAS}
    for role, allowed in tools.ROLE_TOOLS.items():
        assert set(allowed) <= names, role
    assert [t["name"] for t in tools.tools_for_role("no_such_role")] == [
        n for n in tools.ROLE_TOOLS["_default"] if n in names]
