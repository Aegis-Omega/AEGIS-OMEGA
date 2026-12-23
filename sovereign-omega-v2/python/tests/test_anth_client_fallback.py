"""create_message routes direct-API calls through server-side refusal fallbacks.

Run: python python/tests/test_anth_client_fallback.py
"""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import anth_client as ac  # noqa: E402


class _Recorder:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return types.SimpleNamespace(content=[], stop_reason='end_turn')


class _Client:
    def __init__(self):
        self.messages = _Recorder()
        self.beta = types.SimpleNamespace(messages=_Recorder())


class CreateMessageTest(unittest.TestCase):
    def setUp(self):
        self._is_vertex = ac.is_vertex

    def tearDown(self):
        ac.is_vertex = self._is_vertex

    def test_direct_api_uses_beta_with_default_fallbacks(self):
        ac.is_vertex = lambda _c: False
        client = _Client()
        ac.create_message(client, model='claude-opus-5-6', max_tokens=10, messages=[])
        self.assertEqual(client.messages.calls, [])
        (call,) = client.beta.messages.calls
        self.assertEqual(call['betas'], [ac.REFUSAL_FALLBACK_BETA])
        self.assertEqual(call['fallbacks'], 'default')
        self.assertEqual(call['model'], 'claude-opus-5-6')
        self.assertEqual(call['max_tokens'], 10)

    def test_vertex_gets_plain_call_without_fallbacks(self):
        ac.is_vertex = lambda _c: True
        client = _Client()
        ac.create_message(client, model='claude-opus-5-6', max_tokens=10, messages=[])
        self.assertEqual(client.beta.messages.calls, [])
        (call,) = client.messages.calls
        self.assertNotIn('fallbacks', call)
        self.assertNotIn('betas', call)

    def test_models_without_fallbacks_get_plain_call(self):
        ac.is_vertex = lambda _c: False
        for model in ('claude-opus-4-8', 'claude-haiku-5-5', ''):
            client = _Client()
            ac.create_message(client, model=model, max_tokens=10, messages=[])
            self.assertEqual(client.beta.messages.calls, [], model)
            self.assertEqual(len(client.messages.calls), 1, model)

    def test_real_sdk_beta_create_accepts_fallbacks(self):
        try:
            import anthropic
        except ImportError:
            self.skipTest('anthropic SDK not installed')
        import inspect
        params = inspect.signature(
            anthropic.Anthropic(api_key='x').beta.messages.create
        ).parameters
        self.assertIn('fallbacks', params)
        self.assertIn('betas', params)


if __name__ == '__main__':
    unittest.main()
