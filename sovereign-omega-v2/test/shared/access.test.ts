/**
 * Access layer: what may unlock a paid tool in the browser.
 * Only a P-256 token signed by the server counts. Nothing the browser can mint,
 * and nothing it can write to localStorage by itself, may unlock a product.
 */
import { describe, it, expect, beforeEach, afterEach, vi } from 'vitest'
import * as access from '../../../packages/shared/lib/access.js'

const { verifyServerToken, storeServerToken, getStoredServerToken } = access

const P256 = { name: 'ECDSA', namedCurve: 'P-256' }
const HOUR = 60 * 60 * 1000

function grant(exp: number) {
  return { plan: 'single', tools: ['platform-picker'], grantedAt: exp - HOUR, exp }
}

async function issue(key: CryptoKey, payload: object): Promise<string> {
  const payloadB64 = btoa(JSON.stringify(payload))
  const sig = await crypto.subtle.sign(
    { name: 'ECDSA', hash: 'SHA-256' }, key, new TextEncoder().encode(payloadB64),
  )
  return `${payloadB64}.${btoa(String.fromCharCode(...new Uint8Array(sig)))}`
}

beforeEach(() => { localStorage.clear() })
afterEach(() => { vi.restoreAllMocks() })

describe('forged legacy grants', () => {
  // The old scheme signed with a constant that is public in this repository.
  function forgeLegacyGrant() {
    const grantedAt = Date.now()
    let h = 0
    for (const c of `aegis-omega-v1:full:${grantedAt}`) h = Math.imul(31, h) + c.charCodeAt(0) | 0
    return {
      plan: 'full',
      tools: ['platform-picker', 'hook-generator', 'content-calendar'],
      grantedAt,
      exp: grantedAt + 24 * HOUR,
      sig: Math.abs(h).toString(36),
    }
  }

  it('are accepted by no exported verifier or access check', async () => {
    const forged = forgeLegacyGrant()
    localStorage.setItem('aegis_access_platform-picker', JSON.stringify(forged))

    const accepted: string[] = []
    for (const [name, fn] of Object.entries(access)) {
      if (typeof fn !== 'function') continue
      const input = name.startsWith('verify') ? btoa(JSON.stringify(forged)) : 'platform-picker'
      if (!/^(verify|get|has)/.test(name)) continue
      if (await (fn as (arg: string) => unknown)(input)) accepted.push(name)
    }
    expect(accepted).toEqual([])
  })
})

describe('verifyServerToken', () => {
  async function serverKeys(): Promise<CryptoKeyPair> {
    const keys = await crypto.subtle.generateKey(P256, true, ['sign', 'verify'])
    // Stand in for the embedded public key; its private half exists only on the server.
    vi.spyOn(crypto.subtle, 'importKey').mockResolvedValue(keys.publicKey)
    return keys
  }

  it('accepts a server-signed token that has not expired', async () => {
    const { privateKey } = await serverKeys()
    const payload = grant(Date.now() + HOUR)
    expect(await verifyServerToken(await issue(privateKey, payload))).toEqual(payload)
  })

  it('rejects an expired token', async () => {
    const { privateKey } = await serverKeys()
    expect(await verifyServerToken(await issue(privateKey, grant(Date.now() - 1)))).toBeNull()
  })

  it('rejects a payload changed after signing', async () => {
    const { privateKey } = await serverKeys()
    const token = await issue(privateKey, grant(Date.now() + HOUR))
    const upgraded = btoa(JSON.stringify({ ...grant(Date.now() + HOUR), plan: 'full' }))
    expect(await verifyServerToken(`${upgraded}.${token.split('.')[1]}`)).toBeNull()
  })

  it('rejects a token signed by any key other than the embedded one', async () => {
    const { privateKey } = await crypto.subtle.generateKey(P256, true, ['sign', 'verify'])
    expect(await verifyServerToken(await issue(privateKey, grant(Date.now() + HOUR)))).toBeNull()
  })

  it('rejects garbage', async () => {
    for (const token of ['', 'no-dot', 'a.b', '!!.!!']) {
      expect(await verifyServerToken(token)).toBeNull()
    }
  })
})

describe('server token storage', () => {
  it('keeps one token per product', () => {
    storeServerToken('platform-picker', 'token-1')
    expect(getStoredServerToken('platform-picker')).toBe('token-1')
    expect(getStoredServerToken('hook-generator')).toBeNull()
  })
})
