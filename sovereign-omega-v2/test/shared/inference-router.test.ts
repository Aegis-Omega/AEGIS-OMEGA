/**
 * Inference router — opt-in OpenAI backend gating
 * The OpenAI backend is explicitly opt-in via VITE_ENABLE_OPENAI === 'true'.
 * When the flag is unset the backend must be skipped silently (no request to
 * the chat edge function). The OpenAI key itself never appears client-side:
 * the backend only ever calls the Supabase chat function.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { routeInference, configuredBackends } from '../../../packages/shared/lib/inference-router.js'

const fetchMock = vi.fn()

beforeEach(() => {
  fetchMock.mockReset()
  vi.stubGlobal('fetch', fetchMock)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('opt-in OpenAI backend gating', () => {
  it('never calls the chat edge function when VITE_ENABLE_OPENAI is unset', async () => {
    fetchMock.mockRejectedValue(new Error('network down'))

    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U' }))
      .rejects.toThrow(/All inference backends failed/)

    const urls = fetchMock.mock.calls.map(c => String(c[0]))
    expect(urls.some(u => u.includes('/functions/v1/chat'))).toBe(false)
  })

  it('routes through the chat edge function with provider "openai" when the flag is "true"', async () => {
    vi.stubEnv('VITE_ENABLE_OPENAI', 'true')
    fetchMock.mockImplementation((url: unknown) => {
      if (String(url).includes('/functions/v1/chat')) {
        // Edge function reports the model it actually used (server-side OPENAI_MODEL).
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'succeeded', provider: 'openai', reply: '{"ok":true}', model: 'gpt-4o-mini' }) })
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'openai-compat', userAccessToken: 'header.payload.signature' })
    expect(r.backend).toBe('openai-compat')
    expect(r.content).toBe('{"ok":true}')
    expect(r.model).toBe('gpt-4o-mini')

    const call = fetchMock.mock.calls.find(c => String(c[0]).includes('/functions/v1/chat'))
    expect(call).toBeDefined()
    const body = JSON.parse((call![1] as RequestInit).body as string) as { provider: string }
    expect(body.provider).toBe('openai')
  })

  it('configuredBackends lists openai-compat only when the flag is exactly "true"', () => {
    expect(configuredBackends()).not.toContain('openai-compat')
    vi.stubEnv('VITE_ENABLE_OPENAI', 'true')
    expect(configuredBackends()).toContain('openai-compat')
  })

  // CLM-007 (provenance half): the router records the model the edge function
  // reports (data.model), NOT the caller's requested model. The server-side
  // provider gate itself lives in the Deno chat function (inspection-only here).
  it('records the server-reported model, not the caller req.model', async () => {
    vi.stubEnv('VITE_ENABLE_OPENAI', 'true')
    fetchMock.mockImplementation((url: unknown) => {
      if (String(url).includes('/functions/v1/chat')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'succeeded', provider: 'openai', reply: '{"ok":true}', model: 'server-chosen-model' }) })
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({ systemPrompt: 'S', userMessage: 'U', model: 'client-requested-model', backend: 'openai-compat', userAccessToken: 'header.payload.signature' })
    expect(r.model).toBe('server-chosen-model')
    expect(r.model).not.toBe('client-requested-model')
  })
})


describe('opt-in Nebius Token Factory backend gating', () => {
  it('never calls the chat edge function when VITE_ENABLE_NEBIUS is unset', async () => {
    fetchMock.mockRejectedValue(new Error('network down'))

    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U' }))
      .rejects.toThrow(/All inference backends failed/)

    const urls = fetchMock.mock.calls.map(c => String(c[0]))
    expect(urls.some(u => u.includes('/functions/v1/chat'))).toBe(false)
  })

  it('routes through the chat edge function with provider "nebius" when enabled', async () => {
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    fetchMock.mockImplementation((url: unknown, init?: RequestInit) => {
      if (String(url).includes('/functions/v1/chat')) {
        const body = JSON.parse(String(init?.body ?? '{}')) as { provider?: string }
        if (body.provider === 'nebius') {
          return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({
              status: 'succeeded', provider: 'nebius-token-factory',
              reply: '{"ok":true}',
              model: 'deepseek-ai/DeepSeek-R1-0528',
            }),
          })
        }
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({ systemPrompt: 'S', userMessage: 'U', userAccessToken: 'header.payload.signature', backend: 'nebius-token-factory' })
    expect(r.backend).toBe('nebius-token-factory')
    expect(r.content).toBe('{"ok":true}')
    expect(r.model).toBe('deepseek-ai/DeepSeek-R1-0528')

    const call = fetchMock.mock.calls.find(c => {
      if (!String(c[0]).includes('/functions/v1/chat')) return false
      const body = JSON.parse(String((c[1] as RequestInit | undefined)?.body ?? '{}')) as { provider?: string }
      return body.provider === 'nebius'
    })
    expect(call).toBeDefined()
    const headers = (call![1] as RequestInit).headers as Record<string, string>
    expect(headers.Authorization).toBe('Bearer header.payload.signature')
    expect(headers.Authorization).not.toContain('anon')
  })

  it('denies Nebius requests without a user session before networking', async () => {
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    await expect(routeInference({
      systemPrompt: 'S', userMessage: 'U', backend: 'nebius-token-factory',
    })).rejects.toThrow(/session/i)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('configuredBackends lists nebius-token-factory only when the flag is exactly "true"', () => {
    expect(configuredBackends()).not.toContain('nebius-token-factory')
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    expect(configuredBackends()).toContain('nebius-token-factory')
  })

  it('records the server-reported Nebius model, not the caller req.model', async () => {
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    fetchMock.mockImplementation((url: unknown, init?: RequestInit) => {
      if (String(url).includes('/functions/v1/chat')) {
        const body = JSON.parse(String(init?.body ?? '{}')) as { provider?: string }
        if (body.provider === 'nebius') {
          return Promise.resolve({
            ok: true,
            json: () => Promise.resolve({
              status: 'succeeded', provider: 'nebius-token-factory',
              reply: '{"ok":true}',
              model: 'server-nebius-model',
            }),
          })
        }
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({
      systemPrompt: 'S',
      userMessage: 'U',
      model: 'client-requested-model',
      backend: 'nebius-token-factory',
      userAccessToken: 'header.payload.signature',
    })
    expect(r.backend).toBe('nebius-token-factory')
    expect(r.model).toBe('server-nebius-model')
    expect(r.model).not.toBe('client-requested-model')
  })
})

describe('opt-in Azure OpenAI backend gating', () => {
  it('never calls the chat edge function when VITE_ENABLE_AZURE is unset', async () => {
    fetchMock.mockRejectedValue(new Error('network down'))

    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U' }))
      .rejects.toThrow(/All inference backends failed/)

    const urls = fetchMock.mock.calls.map(c => String(c[0]))
    expect(urls.some(u => u.includes('/functions/v1/chat'))).toBe(false)
  })

  it('routes through the chat edge function with provider "azure" when the flag is "true"', async () => {
    vi.stubEnv('VITE_ENABLE_AZURE', 'true')
    fetchMock.mockImplementation((url: unknown) => {
      if (String(url).includes('/functions/v1/chat')) {
        // Edge function reports the deployment it actually used (AZURE_OPENAI_DEPLOYMENT).
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'succeeded', provider: 'azure-openai', reply: '{"ok":true}', model: 'aegis-gpt4o' }) })
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'azure-openai', userAccessToken: 'header.payload.signature' })
    expect(r.backend).toBe('azure-openai')
    expect(r.content).toBe('{"ok":true}')
    expect(r.model).toBe('aegis-gpt4o')

    const call = fetchMock.mock.calls.find(c => String(c[0]).includes('/functions/v1/chat'))
    expect(call).toBeDefined()
    const body = JSON.parse((call![1] as RequestInit).body as string) as { provider: string }
    expect(body.provider).toBe('azure')
  })

  it('configuredBackends lists azure-openai only when the flag is exactly "true"', () => {
    expect(configuredBackends()).not.toContain('azure-openai')
    vi.stubEnv('VITE_ENABLE_AZURE', 'true')
    expect(configuredBackends()).toContain('azure-openai')
  })

  // CLM-007 (provenance half): the router records the deployment the edge
  // function reports (data.model), NOT the caller's requested model.
  it('records the server-reported deployment, not the caller req.model', async () => {
    vi.stubEnv('VITE_ENABLE_AZURE', 'true')
    fetchMock.mockImplementation((url: unknown) => {
      if (String(url).includes('/functions/v1/chat')) {
        return Promise.resolve({ ok: true, json: () => Promise.resolve({ status: 'succeeded', provider: 'azure-openai', reply: '{"ok":true}', model: 'server-deployment' }) })
      }
      return Promise.reject(new Error('network down'))
    })

    const r = await routeInference({ systemPrompt: 'S', userMessage: 'U', model: 'client-requested-model', backend: 'azure-openai', userAccessToken: 'header.payload.signature' })
    expect(r.model).toBe('server-deployment')
    expect(r.model).not.toBe('client-requested-model')
  })
})

describe('Nebius exact-provider no-fallback contract', () => {
  it('never invokes a backend when Nebius is disabled client-side', async () => {
    vi.stubEnv('VITE_DASHSCOPE_API_KEY', 'synthetic-test-value')
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ reply: 'wrong provider' }) })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'nebius-token-factory' }))
      .rejects.toThrow(/All inference backends failed/)
    expect(fetchMock).not.toHaveBeenCalled()
  })

  it('never falls back to another provider on Nebius server denial', async () => {
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    vi.stubEnv('VITE_DASHSCOPE_API_KEY', 'synthetic-test-value')
    fetchMock.mockResolvedValue({ ok: true,
      json: async () => ({ error: 'AI unavailable', provider_status: 'disabled' }) })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'nebius-token-factory', userAccessToken: 'header.payload.signature' }))
      .rejects.toThrow(/All inference backends failed/)
    expect(fetchMock).toHaveBeenCalledTimes(1)
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain('/functions/v1/chat')
  })

  it('records server-returned MiniMax identity on exact success', async () => {
    vi.stubEnv('VITE_ENABLE_NEBIUS', 'true')
    fetchMock.mockResolvedValue({ ok: true,
      json: async () => ({ status: 'succeeded', provider: 'nebius-token-factory', reply: '{"ok":true}', model: 'MiniMaxAI/MiniMax-M3.1-Flash' }) })
    const result = await routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'nebius-token-factory', userAccessToken: 'header.payload.signature' })
    expect(result.backend).toBe('nebius-token-factory')
    expect(result.model).toBe('MiniMaxAI/MiniMax-M3.1-Flash')
    expect(result.fallback_count).toBe(0)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('rejects unknown backend without making HTTP calls', async () => {
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'invalid' as never }))
      .rejects.toThrow(/Unknown inference backend/)
    expect(fetchMock).not.toHaveBeenCalled()
  })
})

const hostedProviders = [
  ['openai-compat', 'openai', 'openai', 'VITE_ENABLE_OPENAI'],
  ['azure-openai', 'azure', 'azure-openai', 'VITE_ENABLE_AZURE'],
  ['nebius-token-factory', 'nebius', 'nebius-token-factory', 'VITE_ENABLE_NEBIUS'],
  ['dashscope', 'dashscope', 'dashscope', 'VITE_ENABLE_DASHSCOPE'],
] as const
const userSession = 'fixture.user-session.signature'
const successfulReply = { status: 'succeeded', provider: 'openai', reply: 'answer', model: 'server-model' }

function enableAlternatives() {
  for (const [, , , flag] of hostedProviders) vi.stubEnv(flag, 'true')
  vi.stubEnv('VITE_OLLAMA_BASE_URL', 'http://localhost:11434')
}

describe('authenticated canonical hosted outcomes', () => {
  for (const [backend, provider, canonicalProvider, flag] of hostedProviders) {
    it(`${provider} accepts only its canonical server outcome and preserves the session`, async () => {
      vi.stubEnv(flag, 'true')
      vi.stubEnv('VITE_SUPABASE_ANON_KEY', 'public-project-key')
      fetchMock.mockResolvedValue({ ok: true,
        json: async () => ({ ...successfulReply, provider: canonicalProvider }) })

      const result = await routeInference({
        systemPrompt: 'S', userMessage: 'U', model: 'client-guess', backend,
        userAccessToken: ` ${userSession} `,
      })
      expect(result).toMatchObject({ backend, content: 'answer', model: 'server-model', fallback_count: 0 })
      expect(fetchMock).toHaveBeenCalledTimes(1)
      const init = fetchMock.mock.calls[0]![1] as RequestInit
      expect(init.redirect).toBe('error')
      expect(init.headers).toMatchObject({ Authorization: `Bearer ${userSession}`, apikey: 'public-project-key' })
      expect(JSON.parse(String(init.body))).toMatchObject({ provider })
      expect(String(init.body)).not.toContain('client-guess')
    })

    it(`${provider} rejects another provider's success without fallback`, async () => {
      enableAlternatives()
      fetchMock.mockResolvedValue({ ok: true, json: async () => ({ ...successfulReply,
        provider: canonicalProvider === 'dashscope' ? 'openai' : 'dashscope' }) })
      await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend, userAccessToken: userSession }))
        .rejects.toThrow(/provider provenance/i)
      expect(fetchMock).toHaveBeenCalledTimes(1)
      expect(JSON.parse(String(fetchMock.mock.calls[0]![1].body)).provider).toBe(provider)
    })

    it(`${provider} rejects a blank session before networking`, async () => {
      vi.stubEnv(flag, 'true')
      await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend, userAccessToken: ' \t' }))
        .rejects.toThrow(/session/i)
      expect(fetchMock).not.toHaveBeenCalled()
    })

    it(`${provider} rejects the public project key as a user session`, async () => {
      vi.stubEnv(flag, 'true')
      vi.stubEnv('VITE_SUPABASE_ANON_KEY', ` ${userSession} `)
      await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend, userAccessToken: userSession }))
        .rejects.toThrow(/session/i)
      expect(fetchMock).not.toHaveBeenCalled()
    })
  }

  for (const [backend, provider, , flag] of hostedProviders.filter(([, provider]) => provider === 'azure' || provider === 'nebius')) {
    it(`${provider} request alias does not substitute for canonical response identity`, async () => {
      vi.stubEnv(flag, 'true')
      fetchMock.mockResolvedValue({ ok: true, json: async () => ({ ...successfulReply, provider }) })
      await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend, userAccessToken: userSession }))
        .rejects.toThrow(/provider provenance/i)
      expect(fetchMock).toHaveBeenCalledTimes(1)
    })
  }
})

const invalidProxyReplies: [string, unknown, RegExp][] = [
  ['legacy reply without status', { provider: 'openai', reply: 'answer', model: 'server-model' }, /did not succeed/],
  ['error status with reply', { ...successfulReply, status: 'error' }, /did not succeed/],
  ['unavailable status with reply', { ...successfulReply, status: 'unavailable' }, /did not succeed/],
  ['empty error property', { ...successfulReply, error: '' }, /did not succeed/],
  ['false error property', { ...successfulReply, error: false }, /did not succeed/],
  ['null error property', { ...successfulReply, error: null }, /did not succeed/],
  ['undefined error property', { ...successfulReply, error: undefined }, /did not succeed/],
  ['missing provider', { status: 'succeeded', reply: 'answer', model: 'server-model' }, /provider provenance/],
  ['missing reply', { status: 'succeeded', provider: 'openai', model: 'server-model' }, /incomplete response/],
  ['blank reply', { ...successfulReply, reply: ' \n ' }, /incomplete response/],
  ['non-string reply', { ...successfulReply, reply: {} }, /incomplete response/],
  ['missing model', { status: 'succeeded', provider: 'openai', reply: 'answer' }, /incomplete response/],
  ['blank model', { ...successfulReply, model: ' \t' }, /incomplete response/],
  ['non-string model', { ...successfulReply, model: 1 }, /incomplete response/],
  ['null envelope', null, /invalid response/],
  ['array envelope', [], /invalid response/],
  ['primitive envelope', 'answer', /invalid response/],
]

describe('hosted response rejection is terminal for the selected request', () => {
  it.each(invalidProxyReplies)('rejects %s with no retry or provider fallback', async (_name, body, error) => {
    enableAlternatives()
    fetchMock.mockResolvedValue({ ok: true, json: async () => body })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'openai-compat', userAccessToken: userSession }))
      .rejects.toThrow(error)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it.each(['transport rejection', 'HTTP failure', 'malformed JSON'])('does not replay after %s', async failure => {
    enableAlternatives()
    if (failure === 'transport rejection') fetchMock.mockRejectedValue(new Error('transport interrupted'))
    else if (failure === 'HTTP failure') fetchMock.mockResolvedValue({ ok: false, status: 503 })
    else fetchMock.mockResolvedValue({ ok: true, json: async () => { throw new SyntaxError('malformed JSON') } })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'openai-compat', userAccessToken: userSession }))
      .rejects.toThrow(/All inference backends failed/)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })
})

describe('local inference outcomes', () => {
  it.each([
    ['missing choices', {}],
    ['empty choices', { choices: [] }],
    ['missing content', { choices: [{ message: {} }] }],
    ['empty content', { choices: [{ message: { content: '' } }] }],
    ['blank content', { choices: [{ message: { content: ' \n' } }] }],
    ['non-string content', { choices: [{ message: { content: {} } }] }],
  ])('rejects Ollama %s', async (_name, body) => {
    vi.stubEnv('VITE_OLLAMA_BASE_URL', 'http://localhost:11434')
    fetchMock.mockResolvedValue({ ok: true, json: async () => body })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'ollama' }))
      .rejects.toThrow(/invalid inference content/)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it.each(['error', 'unavailable'])('does not accept CL-Ψ %s as successful content', async status => {
    fetchMock.mockResolvedValue({ ok: true, json: async () => ({ status, reason: 'bridge failed', content: 'plausible reply' }) })
    await expect(routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'cl-psi' }))
      .rejects.toThrow(/CL-Ψ/)
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('preserves structured CL-Ψ output without requiring a content field', async () => {
    const output = { protocol: 'CL-Ψ', observed: { value: 0.5 }, verdict: 'allow' }
    fetchMock.mockResolvedValue({ ok: true, json: async () => output })
    const result = await routeInference({ systemPrompt: 'S', userMessage: 'U', backend: 'cl-psi' })
    expect(result).toMatchObject({ backend: 'cl-psi', model: 'aegis-cl-psi-v1', content: JSON.stringify(output), fallback_count: 0 })
    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('recovers from a CL-Ψ error using only local Ollama, with hosted providers enabled', async () => {
    enableAlternatives()
    vi.stubEnv('VITE_OLLAMA_MODEL', 'local-model')
    fetchMock.mockImplementation(async (url: unknown) => ({ ok: true, json: async () =>
      String(url).endsWith('/inference')
        ? { status: 'error', reason: 'bridge failed' }
        : { choices: [{ message: { content: 'local answer' } }] },
    }))
    const result = await routeInference({ systemPrompt: 'S', userMessage: 'U', userAccessToken: userSession })
    expect(result).toMatchObject({ backend: 'ollama', model: 'local-model', content: 'local answer', fallback_count: 1 })
    expect(fetchMock.mock.calls.map(call => String(call[0]))).toEqual([
      'http://localhost:7890/inference', 'http://localhost:11434/v1/chat/completions',
    ])
  })
})
