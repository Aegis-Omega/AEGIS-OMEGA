"""Executes worker-src/index.ts in Node with a mocked model; never touches the network."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

WORKER = Path(__file__).resolve().parents[1] / "worker-src/index.ts"

NODE_TEST = r"""
import { pathToFileURL } from 'node:url';
const worker = (await import(pathToFileURL(process.argv[1]).href)).default;
const { turns, path, method, body, key } = JSON.parse(process.argv[2]);
const sent = [];
globalThis.fetch = async (url, opts) => {
  sent.push(JSON.parse(opts.body));
  const turn = turns[Math.min(sent.length - 1, turns.length - 1)];
  return new Response(JSON.stringify(turn), { status: turn.http ?? 200 });
};
console.error = () => {};
const request = new Request('https://example.test' + path, {
  method, headers: key ? { 'x-api-key': key } : {}, ...(body === null ? {} : { body }),
});
const env = { ASSETS: { fetch: async () => new Response('ASSET') },
  ANTHROPIC_API_KEY: 'model-fixture', AEGIS_PLATFORM_API_KEY: 'operator-fixture' };
const res = await worker.fetch(request, env);
console.log(JSON.stringify({ status: res.status, text: await res.text(), sent }));
"""


def turn(stop_reason, *content, **extra):
    return {"stop_reason": stop_reason, "content": list(content),
            "usage": {"input_tokens": 1, "output_tokens": 2}, **extra}


def text(value, url=None):
    block = {"type": "text", "text": value}
    if url:
        block["citations"] = [{"url": url, "title": "T"}]
    return block


def call(turns=(), path="/platform/agent", method="POST", body='{"task":"x"}', key="operator-fixture"):
    if shutil.which("node") is None:
        raise AssertionError("Node.js required to execute the Worker")
    spec = {"turns": list(turns), "path": path, "method": method, "body": body, "key": key}
    result = subprocess.run(
        ["node", "--experimental-strip-types", "--input-type=module", "-e", NODE_TEST,
         str(WORKER), json.dumps(spec)],
        capture_output=True, text=True, timeout=25, check=True,
    )
    out = json.loads(result.stdout.strip().splitlines()[-1])
    if out["text"].startswith("{"):
        out["body"] = json.loads(out["text"])
    return out


class AgentEndpointTests(unittest.TestCase):
    def test_resumes_paused_turn_and_keeps_container(self):
        out = call([
            turn("pause_turn", text("a "), container={"id": "c1"}),
            turn("end_turn", text("b", "https://example.test/s")),
        ])
        data = out["body"]["data"]
        self.assertEqual(out["status"], 200)
        self.assertEqual(data["answer"], "a b")
        self.assertTrue(data["complete"])
        self.assertEqual(data["usage"], {"input_tokens": 2, "output_tokens": 4, "requests": 2})
        self.assertEqual(data["sources"], [{"url": "https://example.test/s", "title": "T"}])
        self.assertEqual(out["sent"][1]["container"], "c1")
        self.assertEqual(out["sent"][1]["messages"][-1]["role"], "assistant")

    def test_fetched_page_is_listed_as_a_source(self):
        page = {"type": "web_fetch_tool_result", "content": {
            "type": "web_fetch_result", "url": "https://example.test/p",
            "content": {"type": "document", "title": "Page"}}}
        failed = {"type": "web_fetch_tool_result", "content": {
            "type": "web_fetch_tool_result_error", "error_code": "url_not_accessible"}}
        data = call([turn("end_turn", failed, page, text("summary"))])["body"]["data"]
        self.assertEqual(data["sources"], [{"url": "https://example.test/p", "title": "Page"}])

    def test_resumes_are_capped(self):
        out = call([turn("pause_turn", text("."))])
        self.assertEqual(len(out["sent"]), 5)
        self.assertFalse(out["body"]["data"]["complete"])

    def test_refusal_returns_no_partial_answer(self):
        data = call([turn("refusal", text("partial"))])["body"]["data"]
        self.assertEqual(data["answer"], "")
        self.assertEqual(data["stop_reason"], "refusal")

    def test_wrong_key_and_bad_input_never_reach_the_model(self):
        for kwargs, status in (({"key": "wrong"}, 401), ({"key": None}, 401),
                               ({"body": "nope"}, 400), ({"body": '{"task":""}'}, 400),
                               ({"body": json.dumps({"task": "x" * 20001})}, 400)):
            with self.subTest(kwargs=str(kwargs)[:40]):
                out = call(**kwargs)
                self.assertEqual(out["status"], status)
                self.assertEqual(out["sent"], [])

    def test_upstream_error_body_is_not_leaked(self):
        out = call([{"http": 400, "error": "secret-detail"}])
        self.assertEqual(out["status"], 502)
        self.assertNotIn("secret-detail", out["text"])

    def test_app_page_is_served(self):
        out = call(path="/app", method="GET", body=None, key=None)
        self.assertEqual(out["status"], 200)
        self.assertIn("/platform/agent", out["text"])


if __name__ == "__main__":
    unittest.main()
