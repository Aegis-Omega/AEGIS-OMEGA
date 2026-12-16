from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from harness.sdk import a2a_adapter as a2a
from harness.tests.test_delta_packet import _packet


def _rpc(method="message/send", packets=None, rpc_id=1, part=None):
    data = packets if packets is not None else [_packet()]
    return {"jsonrpc": "2.0", "id": rpc_id, "method": method,
            "params": {"message": {"role": "user", "messageId": "m1", "parts": [part or {"kind": "data", "data": data}]}}}


def test_send_verifies_chain_and_has_no_effects():
    res = a2a.handle_rpc(_rpc())["result"]["parts"][0]["data"]
    assert res["effects"] == "NONE"
    assert res["chain"]["ok"] is True
    assert res["reconciliation"]["claims"]["ci"]["status"] == "VERIFIED"


def test_alias_and_member_style_part_are_accepted():
    r = a2a.handle_rpc(_rpc(method="SendMessage", part={"data": [_packet()]}))
    assert "result" in r


def test_tampered_packet_is_reported_not_trusted():
    p = _packet()
    p["claims"][0]["value"] = "red"
    res = a2a.handle_rpc(_rpc(packets=[p]))["result"]["parts"][0]["data"]
    assert res["chain"]["ok"] is False
    assert res["reconciliation"]["rejected"]


@pytest.mark.parametrize("payload,code", [
    ("nope", a2a.INVALID_REQUEST),
    ({"jsonrpc": "2.0", "id": 1, "method": "tasks/cancel"}, a2a.METHOD_NOT_FOUND),
    ({"jsonrpc": "2.0", "id": 1, "method": []}, a2a.INVALID_REQUEST),
    ({"jsonrpc": "2.0", "id": 1, "method": {"a": 1}}, a2a.INVALID_REQUEST),
    ({"jsonrpc": "2.0", "id": 1, "method": "tasks/get", "params": {"id": "x"}}, a2a.TASK_NOT_FOUND),
    ({"jsonrpc": "2.0", "id": 1, "method": "message/send", "params": {}}, a2a.INVALID_PARAMS),
])
def test_error_codes(payload, code):
    assert a2a.handle_rpc(payload)["error"]["code"] == code


def test_too_many_packets_rejected():
    r = a2a.handle_rpc(_rpc(packets=[_packet()] * (a2a.MAX_PACKETS + 1)))
    assert r["error"]["code"] == a2a.INVALID_PARAMS


def test_refuses_public_bind_without_token(monkeypatch):
    monkeypatch.delenv("AEGIS_A2A_TOKEN", raising=False)
    with pytest.raises(RuntimeError):
        a2a.serve("0.0.0.0", 0)


def _call(url, body=None, token=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_http_card_auth_and_roundtrip(monkeypatch):
    monkeypatch.setenv("AEGIS_A2A_TOKEN", "s3cret")
    srv = a2a.serve("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        status, card = _call(base + "/.well-known/agent-card.json")
        assert status == 200 and card["skills"][0]["id"] == "verify-delta-packets"
        assert card["security"] == [{"bearer": []}]
        assert _call(base + "/", _rpc())[0] == 401
        status, body = _call(base + "/", _rpc(), token="s3cret")
        assert status == 200 and body["result"]["parts"][0]["data"]["chain"]["ok"]
    finally:
        srv.shutdown()
        srv.server_close()
