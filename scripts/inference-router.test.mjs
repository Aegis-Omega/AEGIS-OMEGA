import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { stripTypeScriptTypes } from 'node:module';
import { webcrypto } from 'node:crypto';
import vm from 'node:vm';
import assert from 'node:assert/strict';
import test from 'node:test';

const source = readFileSync(resolve(import.meta.dirname, '../packages/shared/lib/inference-router.ts'), 'utf8');
const providers = [
  ['openai-compat', 'openai', 'VITE_ENABLE_OPENAI'],
  ['azure-openai', 'azure', 'VITE_ENABLE_AZURE'],
  ['nebius-token-factory', 'nebius', 'VITE_ENABLE_NEBIUS'],
  ['dashscope', 'dashscope', 'VITE_ENABLE_DASHSCOPE'],
];
const session = 'fixture.user-session.signature';
const canonicalProvider = provider => provider === 'azure' ? 'azure-openai'
  : provider === 'nebius' ? 'nebius-token-factory' : provider;
const successEnvelope = provider => ({ status: 'succeeded', provider: canonicalProvider(provider), reply: 'answer', model: 'server-model' });
const enabledProviders = Object.fromEntries(providers.map(([, , flag]) => [flag, 'true']));
function fixture(env = {}, responder = (_url, init) => new Response(JSON.stringify(successEnvelope(JSON.parse(init.body).provider)))) {
  const calls = [];
  const context = vm.createContext({
    env, URL, Response, AbortSignal, Date,
    fetch: async (url, init) => { calls.push({ url: String(url), init }); return responder(url, init); },
  });
  const code = stripTypeScriptTypes(source.replace(/import\.meta\.env/g, 'env').replace(/^export /gm, ''));
  new vm.Script(code + '\nthis.api = { routeInference, configuredBackends };').runInContext(context);
  return { ...context.api, calls, context };
}
const request = (backend, token = session) => ({ backend, userAccessToken: token, systemPrompt: 'S', userMessage: 'U' });
for (const [backend, provider, flag] of providers) {
  test(`${provider}: missing session denies before network`, async () => {
    const f = fixture({ [flag]: 'true' });
    await assert.rejects(f.routeInference(request(backend, '')), /session/i);
    assert.equal(f.calls.length, 0);
  });
  test(`${provider}: one authenticated server proxy request, server model provenance`, async () => {
    const f = fixture({ [flag]: 'true', VITE_SUPABASE_ANON_KEY: 'public-anon-key' });
    const result = await f.routeInference({ ...request(backend), model: 'client-guess' });
    assert.equal(result.model, 'server-model');
    assert.equal(result.backend, backend);
    assert.equal(result.fallback_count, 0);
    assert.equal(f.calls.length, 1);
    const { url, init } = f.calls[0];
    assert.equal(url, 'https://rwehltdwpsncnwxzkwik.supabase.co/functions/v1/chat');
    assert.equal(init.headers.Authorization, `Bearer ${session}`);
    assert.equal(init.headers.apikey, 'public-anon-key');
    assert.equal(init.redirect, 'error');
    assert.equal(JSON.parse(init.body).provider, provider);
    assert.ok(!init.body.includes('client-guess'));
  });
  test(`${provider}: disabled denies before network`, async () => {
    const f = fixture();
    await assert.rejects(f.routeInference(request(backend)), /not enabled/i);
    assert.equal(f.calls.length, 0);
  });
  test(`${provider}: server denial never retries or switches provider`, async () => {
    const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434', VITE_DASHSCOPE_API_KEY: 'SYNTHETIC', VITE_CLAUDE_API_KEY: 'SYNTHETIC' },
      (_url, init) => new Response(JSON.stringify(JSON.parse(init.body).provider === provider
        ? { status: 'unavailable', provider: canonicalProvider(provider), error: 'AI unavailable', provider_status: 'disabled', reply: 'Try again later.' }
        : successEnvelope(JSON.parse(init.body).provider))));
    await assert.rejects(f.routeInference(request(backend)), /unavailable/i);
    assert.equal(f.calls.length, 1);
  });
  test(`${provider}: another provider cannot claim this route's success`, async () => {
    const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434' },
      () => new Response(JSON.stringify({ ...successEnvelope(provider), provider: provider === 'dashscope' ? 'openai' : 'dashscope' })));
    await assert.rejects(f.routeInference(request(backend)), /provider provenance/i);
    assert.equal(f.calls.length, 1);
    assert.equal(JSON.parse(f.calls[0].init.body).provider, provider);
  });
}
test('public anon key cannot substitute for user session', async () => {
  const f = fixture({ VITE_ENABLE_OPENAI: 'true', VITE_SUPABASE_ANON_KEY: session });
  await assert.rejects(f.routeInference(request('openai-compat')), /session/i);
  assert.equal(f.calls.length, 0);
});
test('default routing cannot spend through an implicitly selected paid provider', async () => {
  const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434' }, () => { throw Error('local unavailable'); });
  await assert.rejects(f.routeInference({ systemPrompt: 'S', userMessage: 'U', userAccessToken: session }), /All inference backends failed/);
  assert.deepEqual(f.calls.map(c => c.url), ['http://localhost:7890/inference', 'http://localhost:11434/v1/chat/completions']);
});
test('legacy browser provider keys do not activate paid routes', () => {
  const f = fixture({ VITE_DASHSCOPE_API_KEY: 'SYNTHETIC', VITE_CLAUDE_API_KEY: 'SYNTHETIC' });
  assert.ok(!f.configuredBackends().includes('dashscope'));
  assert.ok(!f.configuredBackends().includes('claude'));
});
test('Claude denies without a server proxy rather than using browser secret', async () => {
  const f = fixture({ VITE_CLAUDE_API_KEY: 'SYNTHETIC' });
  await assert.rejects(f.routeInference(request('claude')), /server proxy/i);
  assert.equal(f.calls.length, 0);
});
for (const body of [{ reply: 'answer' }, { reply: {}, model: 'server' }, { reply: 'answer', model: '' }]) {
  test(`reject incomplete success: ${JSON.stringify(body)}`, async () => {
    const f = fixture(enabledProviders, () => new Response(JSON.stringify({ status: 'succeeded', provider: 'openai', ...body })));
    await assert.rejects(f.routeInference(request('openai-compat')), /response/i);
    assert.equal(f.calls.length, 1);
  });
}
for (const [name, body] of [
  ['legacy reply without status', { provider: 'openai', reply: 'answer', model: 'server-model' }],
  ['error status with plausible reply', { ...successEnvelope('openai'), status: 'error' }],
  ['unavailable status with plausible reply', { ...successEnvelope('openai'), status: 'unavailable' }],
  ['empty error property', { ...successEnvelope('openai'), error: '' }],
  ['false error property', { ...successEnvelope('openai'), error: false }],
  ['null error property', { ...successEnvelope('openai'), error: null }],
  ['missing provider', { status: 'succeeded', reply: 'answer', model: 'server-model' }],
  ['blank reply', { ...successEnvelope('openai'), reply: ' \n ' }],
  ['null reply', { ...successEnvelope('openai'), reply: null }],
  ['non-string model', { ...successEnvelope('openai'), model: 1 }],
  ['blank model', { ...successEnvelope('openai'), model: ' \t' }],
  ['null envelope', null],
  ['array envelope', []],
  ['primitive envelope', 'answer'],
]) {
  test(`reject ${name} without fallback`, async () => {
    const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434' },
      () => new Response(JSON.stringify(body)));
    await assert.rejects(f.routeInference(request('openai-compat')), /All inference backends failed/);
    assert.equal(f.calls.length, 1);
  });
}
for (const [backend, provider, flag] of providers.filter(([, provider]) => ['azure', 'nebius'].includes(provider))) {
  test(`${provider}: request alias is not accepted as canonical response identity`, async () => {
    const f = fixture({ [flag]: 'true' }, () => new Response(JSON.stringify({ ...successEnvelope(provider), provider })));
    await assert.rejects(f.routeInference(request(backend)), /provider provenance/i);
    assert.equal(f.calls.length, 1);
  });
}
for (const [name, responder] of [
  ['transport rejection', () => { throw Error('transport interrupted'); }],
  ['HTTP failure', () => new Response('failed', { status: 503 })],
  ['malformed JSON', () => new Response('{')],
]) {
  test(`${name} never retries a submitted hosted request`, async () => {
    const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434' }, responder);
    await assert.rejects(f.routeInference(request('openai-compat')), /All inference backends failed/);
    assert.equal(f.calls.length, 1);
  });
}
for (const url of ['http://example.test', 'https://user:pass@example.test', 'https://example.test/path', 'https://example.test/?q=1']) {
  test(`invalid proxy origin denies before credentials are sent: ${url}`, async () => {
    const f = fixture({ VITE_ENABLE_OPENAI: 'true', VITE_SUPABASE_URL: url });
    await assert.rejects(f.routeInference(request('openai-compat')), /origin/i);
    assert.equal(f.calls.length, 0);
  });
}
test('upstream error body is not exposed to the caller', async () => {
  const f = fixture({ VITE_ENABLE_OPENAI: 'true' }, () => new Response('PRIVATE_UPSTREAM_BODY', { status: 503 }));
  await assert.rejects(f.routeInference(request('openai-compat')), error => !error.message.includes('PRIVATE_UPSTREAM_BODY') && error.message.includes('503'));
  assert.equal(f.calls.length, 1);
});

for (const [name, body] of [
  ['missing choices', {}], ['empty choices', { choices: [] }],
  ['empty content', { choices: [{ message: { content: '' } }] }],
  ['blank content', { choices: [{ message: { content: ' \n' } }] }],
  ['non-string content', { choices: [{ message: { content: {} } }] }],
]) {
  test(`Ollama rejects ${name}`, async () => {
    const f = fixture({ VITE_OLLAMA_BASE_URL: 'http://localhost:11434' }, () => new Response(JSON.stringify(body)));
    await assert.rejects(f.routeInference(request('ollama')), /invalid inference content/);
    assert.equal(f.calls.length, 1);
  });
}
for (const status of ['error', 'unavailable']) {
  test(`CL-Ψ ${status} is not a successful reply`, async () => {
    const f = fixture({}, () => new Response(JSON.stringify({ status, reason: 'bridge failed', content: 'plausible reply' })));
    await assert.rejects(f.routeInference(request('cl-psi')), /CL-Ψ/);
    assert.equal(f.calls.length, 1);
  });
}
test('default routing can recover from CL-Ψ error through local Ollama only', async () => {
  const f = fixture({ ...enabledProviders, VITE_OLLAMA_BASE_URL: 'http://localhost:11434', VITE_OLLAMA_MODEL: 'local-model' },
    url => new Response(JSON.stringify(String(url).endsWith('/inference')
      ? { status: 'error', reason: 'bridge unavailable' }
      : { choices: [{ message: { content: 'local answer' } }] })));
  const result = await f.routeInference({ systemPrompt: 'S', userMessage: 'U', userAccessToken: session });
  assert.equal(result.backend, 'ollama');
  assert.equal(result.model, 'local-model');
  assert.equal(result.content, 'local answer');
  assert.equal(result.fallback_count, 1);
  assert.deepEqual(f.calls.map(c => c.url), ['http://localhost:7890/inference', 'http://localhost:11434/v1/chat/completions']);
});
test('structured CL-Ψ output remains usable without a fabricated content field', async () => {
  const body = { protocol: 'CL-Ψ', observed: { value: 0.5 }, verdict: 'allow' };
  const f = fixture({}, () => new Response(JSON.stringify(body)));
  const result = await f.routeInference(request('cl-psi'));
  assert.equal(result.backend, 'cl-psi');
  assert.equal(result.content, JSON.stringify(body));
  assert.equal(result.fallback_count, 0);
});

// Compose the actual browser router with the actual deployed-function candidate.
// Only Auth/RPC/provider services are synthetic; no public endpoint is called.
function chatHandler(userId = 'operator', providerReply = 'composed reply') {
  const base = resolve(import.meta.dirname, '../supabase/functions');
  const paths = ['_shared/cors.ts', '_shared/http.ts', '_shared/nebius-auth.ts', '_shared/nebius-budget.ts', '_shared/nebius-endpoint.ts', '_shared/chat-provider-gate.ts', '_shared/openai-key.ts', 'chat/index.ts'];
  const code = stripTypeScriptTypes(paths.map(p => readFileSync(resolve(base, p), 'utf8')).join('\n').replace(/^import .*$/gm, '').replace(/^export /gm, ''));
  let handler;
  let providerCalls = 0;
  const env = {
    SUPABASE_URL: 'https://auth.invalid', SUPABASE_SERVICE_ROLE_KEY: 'SYNTHETIC',
    CHAT_ALLOWED_USER_IDS: 'operator', CHAT_NEBIUS_ALLOWED_USER_IDS: 'operator',
    CHAT_ENABLE_OPENAI: 'true', CHAT_ENABLE_AZURE: 'true', CHAT_ENABLE_NEBIUS: 'true',
    OPENAI_API_KEY: 'SYNTHETIC', OPENAI_MODEL: 'server-model',
    NEBIUS_API_KEY: 'SYNTHETIC', NEBIUS_MODEL: 'server-nebius', DASHSCOPE_API_KEY: 'SYNTHETIC',
    AZURE_OPENAI_API_KEY: 'SYNTHETIC', AZURE_OPENAI_ENDPOINT: 'https://azure.invalid', AZURE_OPENAI_DEPLOYMENT: 'server-azure',
  };
  const sandbox = {
    Request, Response, URL, AbortController, AbortSignal, setTimeout, clearTimeout,
    console: { error() {} },
    Deno: { env: { get: key => env[key] }, serve: fn => { handler = fn; } },
    createClient: () => ({
      auth: { getUser: async token => { assert.equal(token, session); return { data: { user: { id: userId } }, error: null }; } },
      rpc: async (name, args) => {
        if (name === 'get_provider_runtime_candidate_v1') return { data: [{ provider_id: args.p_provider_id }], error: null };
        if (name === 'reserve_nebius_inference_attempt_v1') return { data: true, error: null };
        throw Error('Unexpected RPC');
      },
    }),
    fetch: async () => { providerCalls++; return new Response(JSON.stringify({ choices: [{ message: { content: providerReply } }] })); },
  };
  new vm.Script(code).runInContext(vm.createContext(sandbox));
  return { respond: (url, init) => handler(new Request(url, init)), calls: () => providerCalls };
}
for (const [backend, provider, flag] of providers) {
  test(`${provider}: real router-to-handler composition preserves authenticated route`, async () => {
    const server = chatHandler();
    const f = fixture({ [flag]: 'true', VITE_SUPABASE_ANON_KEY: 'public-anon-key' }, server.respond);
    const result = await f.routeInference(request(backend));
    assert.equal(result.content, 'composed reply');
    assert.equal(result.backend, backend);
    assert.equal(result.model, { openai: 'server-model', azure: 'server-azure', nebius: 'server-nebius', dashscope: 'qwen-plus' }[provider]);
    assert.equal(result.fallback_count, 0);
    assert.equal(server.calls(), 1);
    assert.equal(f.calls.length, 1);
  });
  test(`${provider}: real handler denies wrong verified user before inference`, async () => {
    const server = chatHandler('unapproved-user');
    const f = fixture({ [flag]: 'true' }, server.respond);
    await assert.rejects(f.routeInference(request(backend)), /401/);
    assert.equal(server.calls(), 0);
    assert.equal(f.calls.length, 1);
  });
}

// Execute each product's real module together with the real governance wrapper
// and router. Synthetic storage/services provide isolation, not routing logic.
const products = [
  {
    name: 'Hook Generator', path: 'hook-generator/src/lib/hooks-ai.ts', entry: 'generateHooks',
    input: { niche: 'research', platform: 'TikTok', topic: 'source checking', tone: 'Educational' },
    payload: { hooks: [{ hook: 'Check the source', type: 'Question', platform_fit: 'TikTok', score: 8 }] },
    expected: [{ hook: 'Check the source', type: 'Question', platform_fit: 'TikTok', score: 8 }],
  },
  {
    name: 'Content Calendar', path: 'content-calendar/src/lib/calendar-ai.ts', entry: 'generateCalendar',
    input: { niche: 'research', platforms: 'TikTok', frequency: 'weekly', pillar1: 'sources', pillar2: 'methods', pillar3: 'results' },
    payload: { weeks: [{ week: 1, theme: 'Sources', posts: [{ day: 1, hook: 'Read the source', format: 'text_overlay' }] }] },
    expected: [{ week: 1, theme: 'Sources', posts: [{ day: 1, hook: 'Read the source', format: 'text_overlay' }] }],
  },
  {
    name: 'Platform Picker', path: 'platform-picker/src/lib/matcher.ts', entry: 'rankPlatforms',
    input: { niche: 'research', content_style: 'explainers', target_age: 'adults', posting_frequency: 'weekly', monetisation_goal: 'none', current_following: '0' },
    payload: { rankings: [{ platform: 'TikTok', score: 8, reasoning: 'Short explanations', strengths: ['Concise format'] }] },
    expected: [{ platform: 'TikTok', score: 8, reasoning: 'Short explanations', strengths: ['Concise format'], reason: 'Short explanations', best_for: 'Concise format' }],
  },
];

function productFixture(product, env, responder) {
  const f = fixture(env, responder);
  const ledger = new Map();
  const logs = [];
  Object.assign(f.context, {
    crypto: webcrypto, TextEncoder,
    localStorage: {
      getItem: key => ledger.get(key) ?? null,
      setItem: (key, value) => ledger.set(key, String(value)),
      removeItem: key => ledger.delete(key),
    },
    console: Object.fromEntries(['log', 'info', 'warn', 'error', 'debug'].map(level => [level, (...args) => logs.push({ level, args })])),
  });
  const paths = ['packages/shared/lib/constitutional-ai.ts', product.path];
  const code = stripTypeScriptTypes(paths.map(path => readFileSync(resolve(import.meta.dirname, '..', path), 'utf8')).join('\n')
    .replace(/^import .*$/gm, '').replace(/^export type \{.*$/gm, '').replace(/^export /gm, ''));
  new vm.Script(code + `\nthis.product = ${product.entry}; this.auditState = getSessionAuditState;`).runInContext(f.context);
  return { ...f, run: f.context.product, auditState: f.context.auditState, ledger, logs };
}

function assertProductData(product, result) {
  const data = product.entry === 'rankPlatforms' ? result.rankings : result;
  assert.deepEqual(JSON.parse(JSON.stringify(data)), product.expected);
}

function assertNoSessionRetention(f, result) {
  const snapshot = JSON.stringify({ result, state: f.auditState(), ledger: [...f.ledger], logs: f.logs });
  assert.ok(!snapshot.includes(session));
  assert.ok(!snapshot.includes('userAccessToken'));
  assert.equal(f.logs.length, 0);
  for (const value of f.ledger.values()) {
    assert.deepEqual(Object.keys(JSON.parse(value)).sort(), ['approved_calls', 'chain_hash', 'timestamp_ms', 'total_calls']);
  }
}

for (const product of products) {
  for (const [backend, provider, flag] of providers) {
    test(`product API ${product.name}: ${provider} reaches the actual authenticated handler`, async () => {
      const server = chatHandler('operator', JSON.stringify(product.payload));
      const f = productFixture(product, { [flag]: 'true', VITE_SUPABASE_ANON_KEY: 'public-anon-key' }, server.respond);
      const result = await f.run(product.input, {
        backend, userAccessToken: session,
        systemPrompt: 'UNEXPECTED_SELECTED_PROMPT', userMessage: 'UNEXPECTED_SELECTED_MESSAGE', apiKey: 'UNEXPECTED_SELECTED_KEY',
      });
      assertProductData(product, result);
      assert.equal(f.calls.length, 1);
      assert.equal(server.calls(), 1);
      assert.equal(f.calls[0].init.headers.Authorization, `Bearer ${session}`);
      const body = JSON.parse(f.calls[0].init.body);
      assert.equal(body.provider, provider);
      assert.ok(body.message.includes(product.input.niche));
      assert.ok(!f.calls[0].init.body.includes(session));
      assert.ok(!f.calls[0].init.body.includes('UNEXPECTED_SELECTED_'));
      assert.equal(f.auditState().total_calls, 1);
      if (product.entry === 'rankPlatforms') assert.equal(result.backend, backend);
      assertNoSessionRetention(f, result);
    });
  }

  test(`product API ${product.name}: omitted selection stays local with hosted flags enabled`, async () => {
    const f = productFixture(product, enabledProviders, () => new Response(JSON.stringify({ content: JSON.stringify(product.payload) })));
    const result = await f.run(product.input);
    assertProductData(product, result);
    assert.deepEqual(f.calls.map(call => call.url), ['http://localhost:7890/inference']);
    assert.equal(f.calls[0].init.headers.Authorization, undefined);
    if (product.entry === 'rankPlatforms') assert.equal(result.backend, 'cl-psi');
    assertNoSessionRetention(f, result);
  });

  test(`product API ${product.name}: selected hosted provider still requires a session`, async () => {
    const server = chatHandler('operator', JSON.stringify(product.payload));
    const f = productFixture(product, enabledProviders, server.respond);
    await assert.rejects(f.run(product.input, { backend: 'openai-compat' }), /session/i);
    assert.equal(f.calls.length, 0);
    assert.equal(server.calls(), 0);
    assert.equal(f.auditState().total_calls, 0);
    assert.equal(f.ledger.size, 0);
  });

  test(`product API ${product.name}: handler denial does not produce a result or success audit`, async () => {
    const server = chatHandler('unapproved-user', JSON.stringify(product.payload));
    const f = productFixture(product, enabledProviders, server.respond);
    await assert.rejects(f.run(product.input, { backend: 'openai-compat', userAccessToken: session }), /401/);
    assert.equal(f.calls.length, 1);
    assert.equal(server.calls(), 0);
    assert.equal(f.auditState().total_calls, 0);
    assert.equal(f.ledger.size, 0);
  });

  test(`product API ${product.name}: previous selection and session cannot authorize the next call`, async () => {
    const server = chatHandler('operator', JSON.stringify(product.payload));
    const f = productFixture(product, enabledProviders, (url, init) => String(url).endsWith('/inference')
      ? new Response(JSON.stringify({ content: JSON.stringify(product.payload) })) : server.respond(url, init));
    await f.run(product.input, { backend: 'openai-compat', userAccessToken: session });
    await assert.rejects(f.run(product.input, { backend: 'openai-compat' }), /session/i);
    assert.equal(f.calls.length, 1);
    const result = await f.run(product.input);
    assertProductData(product, result);
    assert.equal(f.calls.length, 2);
    assert.equal(f.calls[1].url, 'http://localhost:7890/inference');
    assert.equal(f.calls[1].init.headers.Authorization, undefined);
    assert.equal(server.calls(), 1);
    assert.equal(f.auditState().total_calls, 2);
    assertNoSessionRetention(f, result);
  });
}
