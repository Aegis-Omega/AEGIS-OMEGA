/**
 * Supabase edge functions: caller authentication, run against the real handlers.
 *
 * Deno.serve is captured, outbound fetch is a local stub. No network, no paid call,
 * no e-mail and no Slack message can leave this test.
 * EPISTEMIC TIER: T1
 */
import { createHmac } from 'node:crypto'
import { resolve } from 'node:path'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

// The Deno runtime resolves this URL; Node cannot, so the database client is a stub.
vi.mock('https://esm.sh/@supabase/supabase-js@2', () => ({
  createClient: () => { throw new Error('database must not be reached in this test') },
}))

const INTERNAL_SECRET = 'internal-secret-for-tests-only'
const SLACK_SECRET = 'slack-signing-secret-for-tests-only'

type Handler = (req: Request) => Promise<Response>

const outbound: string[] = []

async function loadFunction(name: string, env: Record<string, string>): Promise<Handler> {
  let handler: Handler | undefined
  vi.resetModules()
  vi.stubGlobal('Deno', {
    env: { get: (key: string) => env[key] },
    serve: (fn: Handler) => { handler = fn },
  })
  const path = resolve(process.cwd(), '../supabase/functions', name, 'index.ts')
  await import(/* @vite-ignore */ path)
  if (!handler) throw new Error(`${name} did not register a handler`)
  return handler
}

function post(body: string, headers: Record<string, string> = {}): Request {
  return new Request('https://project.example/functions/v1/fn', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...headers },
    body,
  })
}

beforeEach(() => {
  outbound.length = 0
  vi.stubGlobal('fetch', async (input: string | URL) => {
    const url = String(input)
    outbound.push(url)
    if (url === 'https://api.anthropic.com/v1/messages') {
      return Response.json({ stop_reason: 'end_turn', content: [{ type: 'text', text: 'done' }] })
    }
    return Response.json({ ok: true, result: 'done' })
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('agent', () => {
  const env = {
    ANTHROPIC_API_KEY: 'test-key',
    SUPABASE_URL: 'https://project.example',
    SUPABASE_SERVICE_ROLE_KEY: 'test-service-key',
  }
  const task = JSON.stringify({ task: 'how many purchases today?', notify: true })

  it('rejects a caller without the internal secret before any paid call', async () => {
    const agent = await loadFunction('agent', { ...env, NOTIFY_SECRET: INTERNAL_SECRET })
    for (const headers of [{}, { 'x-notify-secret': '' }, { 'x-notify-secret': 'wrong' }]) {
      expect((await agent(post(task, headers))).status).toBe(401)
    }
    expect(outbound).toEqual([])
  })

  it('rejects every caller when the internal secret is not configured', async () => {
    for (const configured of ['', '   ']) {
      const agent = await loadFunction('agent', { ...env, NOTIFY_SECRET: configured })
      for (const headers of [{}, { 'x-notify-secret': configured }]) {
        expect((await agent(post(task, headers))).status).toBe(401)
      }
    }
    expect(outbound).toEqual([])
  })

  it('still serves slack-events, which sends the internal secret', async () => {
    const agent = await loadFunction('agent', { ...env, NOTIFY_SECRET: INTERNAL_SECRET })
    const res = await agent(post(JSON.stringify({ task: 'status' }), { 'x-notify-secret': INTERNAL_SECRET }))
    expect(res.status).toBe(200)
    expect(await res.json()).toEqual({ ok: true, result: 'done', actions: [] })
    expect(outbound).toEqual(['https://api.anthropic.com/v1/messages'])
  })
})

describe('notify', () => {
  const env = { RESEND_API_KEY: 'test-key', SLACK_WEBHOOK_URL: 'https://slack.example/hook' }
  const message = JSON.stringify({ channel: 'both', text: 'hello' })

  it('sends nothing when the secret is not configured', async () => {
    for (const configured of ['', '   ']) {
      const notify = await loadFunction('notify', { ...env, NOTIFY_SECRET: configured })
      for (const headers of [{}, { 'x-notify-secret': configured }, { 'x-notify-secret': 'guess' }]) {
        expect((await notify(post(message, headers))).status).toBe(401)
      }
    }
    expect(outbound).toEqual([])
  })

  it('rejects a wrong secret and serves the right one', async () => {
    const notify = await loadFunction('notify', { ...env, NOTIFY_SECRET: INTERNAL_SECRET })
    expect((await notify(post(message, { 'x-notify-secret': 'wrong' }))).status).toBe(401)
    expect(outbound).toEqual([])

    const res = await notify(post(message, { 'x-notify-secret': INTERNAL_SECRET }))
    expect(res.status).toBe(200)
    expect(outbound).toEqual(['https://api.resend.com/emails', 'https://slack.example/hook'])
  })
})

describe('slack-events', () => {
  const env = { SUPABASE_URL: 'https://project.example', SLACK_BOT_TOKEN: 'test', NOTIFY_SECRET: INTERNAL_SECRET }
  const form = { 'Content-Type': 'application/x-www-form-urlencoded' }
  const body = 'command=%2Faegis&text=status&channel_id=C1&user_name=x'

  function signed(secret: string): Record<string, string> {
    const ts = String(Math.floor(Date.now() / 1000))
    const mac = createHmac('sha256', secret).update(`v0:${ts}:${body}`).digest('hex')
    return { ...form, 'x-slack-request-timestamp': ts, 'x-slack-signature': `v0=${mac}` }
  }

  it('rejects every request when the signing secret is not configured', async () => {
    const slack = await loadFunction('slack-events', { ...env, SLACK_SIGNING_SECRET: '' })
    expect((await slack(post(body, form))).status).toBe(401)
    expect((await slack(post(body, signed('guess')))).status).toBe(401)
    expect(outbound).toEqual([])
  })

  it('rejects a forged signature and accepts a valid one', async () => {
    const slack = await loadFunction('slack-events', { ...env, SLACK_SIGNING_SECRET: SLACK_SECRET })
    expect((await slack(post(body, signed('guess')))).status).toBe(401)
    expect(outbound).toEqual([])

    expect((await slack(post(body, signed(SLACK_SECRET)))).status).toBe(200)
    await vi.waitFor(() => expect(outbound).toContain('https://project.example/functions/v1/agent'))
  })
})
