import { createClient } from 'jsr:@supabase/supabase-js@2'
import { CORS } from '../_shared/cors.ts'
import { fetchWithTimeout } from '../_shared/http.ts'
import { loadOpenAIApiKey } from '../_shared/openai-key.ts'
import { authorizeNebiusCaller, isNebiusRequestBounded, logNebiusUpstreamFailure } from '../_shared/nebius-auth.ts'
import { reserveNebiusAttempt } from '../_shared/nebius-budget.ts'
import { getNebiusChatUrl } from '../_shared/nebius-endpoint.ts'
import { routeChatProviderV1 } from '../_shared/chat-provider-gate.ts'

const DASHSCOPE_API_KEY_ENV = Deno.env.get('DASHSCOPE_API_KEY') ?? ''
const DASHSCOPE_URL = 'https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions'
const OPENAI_URL = 'https://api.openai.com/v1/chat/completions'
// OPENAI_MODEL is REQUIRED for the OpenAI provider — no hardcoded default, since
// an invalid/guessed model id would be rejected by the paid backend. If unset,
// the OpenAI branch returns the friendly-unavailable response instead of calling out.
const OPENAI_MODEL = Deno.env.get('OPENAI_MODEL') ?? ''
const NEBIUS_API_KEY = Deno.env.get('NEBIUS_API_KEY') ?? ''
const NEBIUS_URL = getNebiusChatUrl(Deno.env.get('NEBIUS_BASE_URL') ?? 'https://api.tokenfactory.nebius.com/v1/')
const NEBIUS_MODEL = Deno.env.get('NEBIUS_MODEL') ?? ''
// Server-side provider gates. `provider` arrives in the public request body, so
// the client-side VITE_ENABLE_* flags cannot actually gate the paid backends.
// A requested provider is only honored when its server flag is explicitly 'true';
// Every explicit provider must fail closed if disabled; no paid-provider fallback.
const CHAT_ENABLE_OPENAI = Deno.env.get('CHAT_ENABLE_OPENAI') === 'true'
const CHAT_ENABLE_NEBIUS = Deno.env.get('CHAT_ENABLE_NEBIUS') === 'true'
const CHAT_ENABLE_AZURE  = Deno.env.get('CHAT_ENABLE_AZURE') === 'true'
const AZURE_OPENAI_ENDPOINT = Deno.env.get('AZURE_OPENAI_ENDPOINT') ?? ''
const AZURE_OPENAI_API_KEY = Deno.env.get('AZURE_OPENAI_API_KEY') ?? ''
const AZURE_OPENAI_DEPLOYMENT = Deno.env.get('AZURE_OPENAI_DEPLOYMENT') ?? ''
const AZURE_OPENAI_API_VERSION = Deno.env.get('AZURE_OPENAI_API_VERSION') ?? '2024-10-21'
const DEFAULT_SYSTEM = `You are the AEGIS Omega AI assistant helping content creators. Be concise, direct, and practical.`

function readPositiveIntEnv(name: string, fallback: number): number {
  const raw = Deno.env.get(name)
  if (!raw) return fallback
  const parsed = Number(raw)
  return Number.isFinite(parsed) && parsed > 0 ? Math.floor(parsed) : fallback
}
// Preserve deployed v7 transport timeout; never retry inference POSTs.
const CHAT_UPSTREAM_TIMEOUT_MS = readPositiveIntEnv('CHAT_UPSTREAM_TIMEOUT_MS', 60_000)

let dashScopeKeyCache: string | null | undefined

async function loadDashScopeApiKey(): Promise<string> {
  if (DASHSCOPE_API_KEY_ENV) return DASHSCOPE_API_KEY_ENV
  if (dashScopeKeyCache !== undefined) return dashScopeKeyCache ?? ''

  const supabaseUrl = Deno.env.get('SUPABASE_URL') ?? ''
  const serviceRoleKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
  if (!supabaseUrl || !serviceRoleKey) {
    dashScopeKeyCache = null
    return ''
  }

  const supabase = createClient(supabaseUrl, serviceRoleKey, {
    auth: { persistSession: false },
  })
  const { data, error } = await supabase.rpc('get_provider_secret_v1', {
    p_name: 'aegis-dashscope-api-key',
  })
  if (error || typeof data !== 'string' || !data) {
    if (error) console.error('DashScope Vault lookup failed:', error.message)
    dashScopeKeyCache = null
    return ''
  }

  dashScopeKeyCache = data
  return data
}

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response(null, { headers: CORS })
  if (req.method !== 'POST') return new Response(JSON.stringify({ status: 'error', error: 'Method not allowed' }), { status: 405, headers: CORS })

  let resolvedProvider: string | null = null
  try {
    const { message, history = [], system = DEFAULT_SYSTEM, provider = 'dashscope' } = await req.json() as {
      message: string
      history?: { role: string; content: string }[]
      system?: string
      provider?: unknown
    }

    if (typeof message !== 'string' || !message.trim()) {
      return new Response(JSON.stringify({ status: 'error', error: 'message required' }), { status: 400, headers: { ...CORS, 'Content-Type': 'application/json' } })
    }

    // Route the requested provider exactly. Never substitute DashScope when
    // OpenAI, Nebius or Azure is disabled, and reject unknown JSON values.
    const route = routeChatProviderV1(provider, {
      openai: CHAT_ENABLE_OPENAI,
      nebius: CHAT_ENABLE_NEBIUS,
      azure: CHAT_ENABLE_AZURE,
    })
    if (route.outcome === 'DENIED') {
      if (route.denial_code === 'INVALID_PROVIDER') {
        return new Response(JSON.stringify({ status: 'error', error: 'unsupported provider' }), {
          status: 400, headers: { ...CORS, 'Content-Type': 'application/json' },
        })
      }
      return new Response(JSON.stringify({
        status: 'unavailable',
        error: 'AI unavailable',
        reply: 'The requested AI provider is disabled. No alternative provider was called.',
        provider_status: 'disabled',
        provider: route.provider_id,
      }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }
    resolvedProvider = route.provider_id

    // Validate the complete caller-controlled structure BEFORE history.filter:
    // malformed/oversized history must not throw before the auth gate.
    if (!isNebiusRequestBounded(message, system, history)) {
      return new Response(JSON.stringify({ status: 'error', provider: resolvedProvider, error: 'Chat request exceeds server input limits' }), {
        status: 413, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    const messages = [
      { role: 'system', content: system },
      ...history.filter(m => m.role === 'user' || m.role === 'assistant').slice(-8),
      { role: 'user', content: message },
    ]

    const useOpenAI = route.provider === 'openai'
    const useNebius = route.provider === 'nebius'
    const useAzure = route.provider === 'azure'
    const providerId = route.provider_id

    const supabaseUrl = Deno.env.get('SUPABASE_URL') ?? ''
    const serviceRoleKey = Deno.env.get('SUPABASE_SERVICE_ROLE_KEY') ?? ''
    if (!supabaseUrl || !serviceRoleKey) {
      console.error('Provider Mesh gate unavailable: Supabase runtime credentials missing')
      return new Response(JSON.stringify({
        status: 'unavailable',
        provider: providerId,
        error: 'AI unavailable',
        reply: "I'm having trouble connecting right now. Try again in a moment.",
        provider_status: 'mesh_unavailable',
      }), {
        status: 200,
        headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    // Reuse the existing verified-user/explicit-allowlist predicate for every
    // inference provider. Missing policy or Auth failure denies before mesh/Vault.
    const authorizedChat = await authorizeNebiusCaller(
      req.headers.get('Authorization'),
      Deno.env.get('CHAT_ALLOWED_USER_IDS') ?? '',
      async (jwt) => {
        const authClient = createClient(supabaseUrl, serviceRoleKey, {
          auth: { persistSession: false },
        })
        const { data, error } = await authClient.auth.getUser(jwt)
        return error ? null : data.user?.id ?? null
      },
    )
    if (!authorizedChat) {
      return new Response(JSON.stringify({ status: 'error', provider: providerId, error: 'Chat requires an approved authenticated user' }), {
        status: 401, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    if (useNebius) {
      // Keep the existing additional Nebius-specific restriction.
      // The deployed function currently allows unauthenticated gateway entry.
      // Never call a paid provider based on the public anon key alone.
      const authorized = await authorizeNebiusCaller(
        req.headers.get('Authorization'),
        Deno.env.get('CHAT_NEBIUS_ALLOWED_USER_IDS') ?? '',
        async (jwt) => {
          const authClient = createClient(supabaseUrl, serviceRoleKey, {
            auth: { persistSession: false },
          })
          const { data, error } = await authClient.auth.getUser(jwt)
          return error ? null : data.user?.id ?? null
        },
      )
      if (!authorized) {
        return new Response(JSON.stringify({ status: 'error', provider: providerId, error: 'Nebius requires an approved authenticated user' }), {
          status: 401,
          headers: { ...CORS, 'Content-Type': 'application/json' },
        })
      }
      if (!isNebiusRequestBounded(message, system, history)) {
        return new Response(JSON.stringify({ status: 'error', provider: providerId, error: 'Nebius request exceeds server input limits' }), {
          status: 413,
          headers: { ...CORS, 'Content-Type': 'application/json' },
        })
      }
    }

    const providerMesh = createClient(supabaseUrl, serviceRoleKey, {
      auth: { persistSession: false },
    })
    const { data: candidates, error: candidateError } = await providerMesh.rpc(
      'get_provider_runtime_candidate_v1',
      {
        p_capability: 'MODEL_INFERENCE',
        p_provider_id: providerId,
      },
    )
    const candidate = Array.isArray(candidates) && candidates.length > 0
      ? candidates[0]
      : null

    if (candidateError || !candidate) {
      if (candidateError) {
        console.error('Provider Mesh candidate lookup failed:', candidateError.message)
      }
      return new Response(JSON.stringify({
        status: 'unavailable',
        error: 'AI unavailable',
        reply: "I'm having trouble connecting right now. Try again in a moment.",
        provider_status: candidateError ? 'mesh_error' : 'not_observed_available',
        provider: providerId,
      }), {
        status: 200,
        headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    // Resolve the existing Vault record only after verified-user and mesh gates.
    // A missing model must not cause a credential lookup or guessed inference.
    const openAIApiKey = useOpenAI && OPENAI_MODEL.trim()
      ? (await loadOpenAIApiKey({ getEnv: (name) => Deno.env.get(name), fetch })).apiKey
      : ''
    if (useOpenAI && (!OPENAI_MODEL.trim() || !openAIApiKey)) {
      console.error('OpenAI provider requires an explicit model and credential')
      return new Response(JSON.stringify({ status: 'unavailable', provider: providerId, error: 'AI unavailable', provider_status: 'unconfigured', reply: "I'm having trouble connecting right now. Try again in a moment." }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    if (useNebius && !NEBIUS_URL) {
      // Deny before budget reservation or credential-bearing fetch.
      return new Response(JSON.stringify({
        status: 'unavailable',
        provider: providerId,
        error: 'Unapproved Nebius Token Factory endpoint',
        provider_status: 'invalid_endpoint',
      }), {
        status: 503, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    if (useNebius && (!NEBIUS_MODEL || !NEBIUS_API_KEY)) {
      console.error('Nebius error: NEBIUS_MODEL and NEBIUS_API_KEY must be set')
      return new Response(JSON.stringify({ status: 'unavailable', provider: providerId, error: 'AI unavailable', provider_status: 'unconfigured', reply: "I'm having trouble connecting right now. Try again in a moment." }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    if (useAzure && (!AZURE_OPENAI_ENDPOINT || !AZURE_OPENAI_DEPLOYMENT || !AZURE_OPENAI_API_KEY)) {
      console.error('Azure OpenAI error: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_DEPLOYMENT and AZURE_OPENAI_API_KEY must be set')
      return new Response(JSON.stringify({ status: 'unavailable', provider: providerId, error: 'AI unavailable', provider_status: 'unconfigured', reply: "I'm having trouble connecting right now. Try again in a moment." }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    const dashScopeApiKey = useOpenAI || useNebius || useAzure
      ? ''
      : await loadDashScopeApiKey()

    if (!useOpenAI && !useNebius && !useAzure && !dashScopeApiKey) {
      console.error('DashScope error: no environment or Vault credential is configured')
      return new Response(JSON.stringify({ status: 'unavailable', provider: providerId, error: 'AI unavailable', provider_status: 'unconfigured', reply: "I'm having trouble connecting right now. Try again in a moment." }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    const url = useAzure
      ? `${AZURE_OPENAI_ENDPOINT}/openai/deployments/${AZURE_OPENAI_DEPLOYMENT}/chat/completions?api-version=${AZURE_OPENAI_API_VERSION}`
      : useOpenAI ? OPENAI_URL
        : useNebius ? NEBIUS_URL!
          : DASHSCOPE_URL

    if (useNebius) {
      // Single durable reservation before any potentially billable request.
      // Missing RPC, exhausted cap or database failure MUST deny the call.
      const reserved = await reserveNebiusAttempt(async () =>
        providerMesh.rpc('reserve_nebius_inference_attempt_v1'))
      if (!reserved) {
        return new Response(JSON.stringify({
          status: 'unavailable',
          error: 'Nebius funded attempt budget unavailable or exhausted',
          provider_status: 'budget_denied',
          provider: 'nebius-token-factory',
        }), {
          status: 429,
          headers: { ...CORS, 'Content-Type': 'application/json' },
        })
      }
    }

    const resp = await fetchWithTimeout(url, {
      method: 'POST',
      // Block redirect hops for every credential-bearing provider request.
      redirect: 'error',
      headers: {
        'Content-Type': 'application/json',
        ...(useAzure
          ? { 'api-key': AZURE_OPENAI_API_KEY }
          : {
              'Authorization': `Bearer ${useOpenAI
                ? openAIApiKey
                : useNebius
                  ? NEBIUS_API_KEY
                  : dashScopeApiKey}`,
            }),
      },
      body: JSON.stringify(useAzure ? {
        // model is implied by the Azure deployment; gpt-5-family deployments
        // reject max_tokens/temperature, so mirror the OpenAI branch shape.
        messages,
        max_completion_tokens: 1024,
      } : useOpenAI ? {
        model: OPENAI_MODEL,
        messages,
        max_completion_tokens: 1024,
      } : useNebius ? {
        model: NEBIUS_MODEL,
        messages,
        max_tokens: 256,
      } : {
        model: 'qwen-plus',
        messages,
        max_tokens: 512,
        temperature: 0.7,
      }),
    }, CHAT_UPSTREAM_TIMEOUT_MS)

    if (!resp.ok) {
      if (useNebius) {
        // Some providers echo prompts, credential fragments or account
        // metadata in upstream errors. Never read the body into logs.
        logNebiusUpstreamFailure(resp, (label, status) => console.error(label, status))
      } else {
        // Preserve a bounded failure path without logging provider response
        // bodies, which may contain prompts or credential fragments.
        console.error('Chat upstream HTTP failure', resp.status)
      }
      return new Response(JSON.stringify({ status: 'error', provider: providerId, provider_status: 'upstream_error', error: 'AI unavailable', reply: "I'm having trouble connecting right now. Try again in a moment." }), {
        status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
      })
    }

    const data = await resp.json()
    const reply: unknown = data?.choices?.[0]?.message?.content
    if (typeof reply !== 'string' || !reply.trim()) {
      return new Response(JSON.stringify({
        status: 'error',
        provider: providerId,
        provider_status: 'invalid_response',
        error: 'AI unavailable',
        reply: "The provider did not return a valid response.",
      }), { status: 200, headers: { ...CORS, 'Content-Type': 'application/json' } })
    }

    // Report the model/deployment actually used so callers (inference-router)
    // record real provenance instead of a client-side guess.
    const usedModel = useAzure ? AZURE_OPENAI_DEPLOYMENT : useOpenAI ? OPENAI_MODEL : useNebius ? NEBIUS_MODEL : 'qwen-plus'

    return new Response(JSON.stringify({ status: 'succeeded', provider: providerId, reply, model: usedModel }), {
      headers: { ...CORS, 'Content-Type': 'application/json' },
    })
  } catch {
    // Exceptions can contain response fragments; expose no provider body or key.
    console.error('chat function failed')
    return new Response(JSON.stringify({ status: 'error', provider: resolvedProvider, error: 'AI unavailable', reply: "Something went wrong. Please try again." }), {
      status: 200, headers: { ...CORS, 'Content-Type': 'application/json' },
    })
  }
})
