"""A2A (Agent2Agent) adapter for AEGIS delta packets.

One skill, zero effects: a remote agent sends a delta packet (or a chain of
them) and gets back the verification and reconciliation result. Nothing is
stored, executed or merged. Inbound A2A traffic is untrusted input, so the only
thing this adapter can do with it is verify it.

Wire compatibility:
  * `message/send` and `tasks/get` (A2A 0.2/0.3 JSON-RPC names) — checked
    against published docs.
  * `SendMessage` / `GetTask` (A2A 1.0 binding headings) are accepted as
    aliases; their exact wire strings are NOT verified here.
  * Parts are read as `{"kind":"data","data":...}` or member-style `{"data":...}`.

Transport security: if AEGIS_A2A_TOKEN is set every JSON-RPC call needs
`Authorization: Bearer <token>`. Without a token the server refuses to bind a
non-loopback address.
"""
from __future__ import annotations

import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

from harness.sdk import delta_packet as dp

PROTOCOL_VERSION = "0.3.0"
MAX_BODY_BYTES = 1_048_576
MAX_PACKETS = 64
SEND = {"message/send", "SendMessage"}
GET_TASK = {"tasks/get", "GetTask"}

# JSON-RPC 2.0 standard codes plus the A2A TaskNotFound code.
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS = -32700, -32600, -32601, -32602
TASK_NOT_FOUND = -32001


def agent_card(url: str, *, bearer: bool = False) -> dict:
    card: dict[str, Any] = {
        "protocolVersion": PROTOCOL_VERSION,
        "name": "AEGIS delta-packet verifier",
        "description": ("Verifies and reconciles AEGIS delta packets: hash-chained, evidence-bound "
                        "work records exchanged between assistants. Read-only: it has no effects."),
        "url": url,
        "preferredTransport": "JSONRPC",
        "version": "1.0.0",
        "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": [{
            "id": "verify-delta-packets",
            "name": "Verify and reconcile delta packets",
            "description": ("Send a data part holding one packet, a list of packets, or "
                            "{\"packets\": [...], \"anchor\": <prev_hash>}. Returns chain verification "
                            "and a claim reconciliation. Conflicts are reported, never resolved by vote."),
            "tags": ["verification", "evidence", "provenance"],
            "inputModes": ["application/json"],
            "outputModes": ["application/json"],
        }],
    }
    if bearer:
        card["securitySchemes"] = {"bearer": {"type": "http", "scheme": "bearer"}}
        card["security"] = [{"bearer": []}]
    return card


def _error(rpc_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": rpc_id, "error": {"code": code, "message": message}}


def _data_parts(message: Any) -> list[Any]:
    parts = message.get("parts") if isinstance(message, dict) else None
    if not isinstance(parts, list):
        return []
    return [p["data"] for p in parts if isinstance(p, dict) and "data" in p
            and p.get("kind", "data") == "data"]


def process(data: Any) -> dict:
    """Core, transport-free: packets in, verification + reconciliation out."""
    anchor = dp.GENESIS
    if isinstance(data, dict) and "packets" in data:
        anchor = data.get("anchor", dp.GENESIS)
        packets = data["packets"]
    else:
        packets = data
    if isinstance(packets, dict):
        packets = [packets]
    if not isinstance(packets, list) or not packets:
        raise ValueError("expected a packet, a list of packets, or {packets: [...]}")
    if len(packets) > MAX_PACKETS:
        raise ValueError(f"at most {MAX_PACKETS} packets per message")
    if not (isinstance(anchor, str) and len(anchor) == 64):
        raise ValueError("anchor must be a 64-char hex hash")
    chain = dp.verify_chain(packets, anchor)
    return {"effects": "NONE", "chain": chain.as_dict(), "reconciliation": dp.reconcile(packets)}


def handle_rpc(payload: Any) -> dict:
    """JSON-RPC 2.0 dispatch. Always returns a response object."""
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0" or not isinstance(payload.get("method"), str):
        return _error(payload.get("id") if isinstance(payload, dict) else None, INVALID_REQUEST, "invalid request")
    rpc_id, method, params = payload.get("id"), payload["method"], payload.get("params")
    if method in GET_TASK:
        return _error(rpc_id, TASK_NOT_FOUND, "this agent keeps no tasks")
    if method not in SEND:
        return _error(rpc_id, METHOD_NOT_FOUND, f"unsupported method: {method}")
    message = params.get("message") if isinstance(params, dict) else None
    parts = _data_parts(message)
    if len(parts) != 1:
        return _error(rpc_id, INVALID_PARAMS, "message must carry exactly one data part")
    try:
        result = process(parts[0])
    except ValueError as exc:
        return _error(rpc_id, INVALID_PARAMS, str(exc))
    reply_id = dp.sha256_hex(dp.canon(result))[:32]
    return {"jsonrpc": "2.0", "id": rpc_id, "result": {
        "kind": "message", "role": "agent", "messageId": reply_id,
        "parts": [{"kind": "data", "data": result}],
    }}


def make_handler(token: Optional[str], card_url: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "aegis-a2a/1"

        def _send(self, status: int, body: dict) -> None:
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            if self.path in ("/.well-known/agent-card.json", "/.well-known/agent.json"):
                self._send(200, agent_card(card_url, bearer=bool(token)))
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if token:
                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied.encode(), f"Bearer {token}".encode()):
                    return self._send(401, {"error": "unauthorized"})
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self._send(400, _error(None, INVALID_REQUEST, "bad content-length"))
            if length <= 0 or length > MAX_BODY_BYTES:
                return self._send(413, _error(None, INVALID_REQUEST, "body size out of range"))
            try:
                payload = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeDecodeError):
                return self._send(400, _error(None, PARSE_ERROR, "parse error"))
            return self._send(200, handle_rpc(payload))

        def log_message(self, *_a: Any) -> None:  # keep stdout clean
            pass

    return Handler


def serve(host: str = "127.0.0.1", port: int = 7891) -> ThreadingHTTPServer:
    token = os.environ.get("AEGIS_A2A_TOKEN") or None
    if not token and host not in ("127.0.0.1", "::1", "localhost"):
        raise RuntimeError("refusing to bind a non-loopback address without AEGIS_A2A_TOKEN")
    server = ThreadingHTTPServer((host, port), make_handler(token, f"http://{host}:{port}/"))
    return server


if __name__ == "__main__":
    srv = serve(os.environ.get("AEGIS_A2A_HOST", "127.0.0.1"), int(os.environ.get("AEGIS_A2A_PORT", "7891")))
    srv.serve_forever()
