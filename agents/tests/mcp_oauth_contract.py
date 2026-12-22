"""Explicit offline acceptance gate for an existing MCP Python 1.x environment.

Invoke separately from the agent suite. Missing SDK = missing evidence, never PASS.
Reference: modelcontextprotocol/python-sdk v1.30.1, PR 4189.
"""
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock
from urllib.parse import parse_qs

import httpx
from mcp.client.auth.oauth2 import OAuthClientProvider
from mcp.shared.auth import OAuthClientInformationFull, OAuthClientMetadata, OAuthToken


class StoredRefreshBinding(IsolatedAsyncioTestCase):
    async def test_issuer_and_client_are_both_required(self):
        issuer = "https://issuer.invalid"
        for current, client, allowed in (
            (issuer, "original", True),
            ("https://changed.invalid", "original", False),
            (issuer, "changed", False),
        ):
            with self.subTest(current=current, client=client):
                redirect = ["http://localhost:3030/callback"]
                storage = AsyncMock()
                storage.get_client_info.return_value = OAuthClientInformationFull(
                    client_id=client, redirect_uris=redirect,
                )
                storage.get_tokens.return_value = OAuthToken(
                    access_token="expired", refresh_token="synthetic-refresh",
                    bound_issuer=issuer + "/", bound_client_id="original",
                )
                provider = OAuthClientProvider(
                    server_url=current + "/mcp", storage=storage,
                    client_metadata=OAuthClientMetadata(redirect_uris=redirect),
                    redirect_handler=AsyncMock(), callback_handler=AsyncMock(),
                )
                provider.context.token_expiry_time = 1
                resource = httpx.Request("GET", current + "/mcp")
                # Iterate the HTTP auth generator directly. No HTTP client or socket.
                flow = provider.async_auth_flow(resource)
                try:
                    first = await anext(flow)
                    if allowed:
                        self.assertEqual(str(first.url), current + "/token")
                        self.assertEqual(parse_qs(first.content.decode())["refresh_token"],
                                         ["synthetic-refresh"])
                    else:
                        self.assertEqual(first.method, "GET")
                        self.assertEqual(first.url, resource.url)
                        self.assertNotIn("Authorization", first.headers)
                        discovery = await flow.asend(httpx.Response(401, request=first))
                        self.assertEqual(discovery.method, "GET")
                        self.assertIn("/.well-known/", discovery.url.path)
                        self.assertNotIn("Authorization", discovery.headers)
                        self.assertNotIn("synthetic-refresh", str(discovery.url))
                finally:
                    await flow.aclose()
