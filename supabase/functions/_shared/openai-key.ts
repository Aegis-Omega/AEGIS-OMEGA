/** Exact, existing Vault record. This module performs no secret creation. */
export const OPENAI_VAULT_SECRET_NAME = 'AEGIS Supabase Gateway'

export type OpenAIKeySource = 'environment' | 'vault' | 'none'

/** Internal only: never serialize this result into HTTP responses, logs or traces. */
export interface OpenAIKeyResult {
  apiKey: string
  source: OpenAIKeySource
}

export interface OpenAIKeyDependencies {
  getEnv: (name: string) => string | undefined
  fetch: (url: string, init: RequestInit) => Promise<Response>
  timeoutMs?: number
}

const unavailable = (): OpenAIKeyResult => ({ apiKey: '', source: 'none' })

/**
 * Load a credential for internal server use only.
 * Inference callers retain their authorization/enable gates before loading.
 * Presence-only status callers retain their own access boundary and expose only
 * presence and `source`. No cache can hide a later repair or credential rotation.
 */
export async function loadOpenAIApiKey({
  getEnv,
  fetch: fetcher,
  timeoutMs = 5000,
}: OpenAIKeyDependencies): Promise<OpenAIKeyResult> {
  try {
    const environmentKey = (getEnv('OPENAI_API_KEY') ?? '').trim()
    if (environmentKey) return { apiKey: environmentKey, source: 'environment' }

    const supabaseUrl = (getEnv('SUPABASE_URL') ?? '').trim()
    const serviceRoleKey = (getEnv('SUPABASE_SERVICE_ROLE_KEY') ?? '').trim()
    if (!supabaseUrl || !serviceRoleKey) return unavailable()

    const base = new URL(supabaseUrl)
    if (
      base.protocol !== 'https:' || base.username || base.password ||
      base.search || base.hash || (base.pathname !== '/' && base.pathname !== '')
    ) return unavailable()

    const endpoint = new URL('/rest/v1/rpc/get_provider_secret_v1', base)
    const response = await fetcher(endpoint.href, {
      method: 'POST',
      redirect: 'error',
      cache: 'no-store',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/json',
        apikey: serviceRoleKey,
        Authorization: `Bearer ${serviceRoleKey}`,
      },
      body: JSON.stringify({ p_name: OPENAI_VAULT_SECRET_NAME }),
      signal: AbortSignal.timeout(timeoutMs),
    })
    if (!response.ok) return unavailable()

    const value: unknown = await response.json()
    if (typeof value !== 'string') return unavailable()
    const apiKey = value.trim()
    return apiKey ? { apiKey, source: 'vault' } : unavailable()
  } catch {
    // Never propagate upstream bodies, exceptions, credentials or request headers.
    return unavailable()
  }
}
