// GitHub Sponsors claim page
// Sponsors visit /claim-sponsor, enter their GitHub username + email,
// and receive their AEGIS API key. The github-sponsors function verifies
// the sponsorship is active before provisioning.
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Page } from './Site.js'

const SUPABASE_URL  = (import.meta.env.VITE_SUPABASE_URL as string | undefined)
  || 'https://rwehltdwpsncnwxzkwik.supabase.co'
const CLAIM_URL = `${SUPABASE_URL}/functions/v1/github-sponsors/claim`

export function ClaimSponsorPage() {
  const [username, setUsername] = useState('')
  const [email,    setEmail]    = useState('')
  const [apiKey,   setApiKey]   = useState<string | null>(null)
  const [tier,     setTier]     = useState('')
  const [error,    setError]    = useState<string | null>(null)
  const [loading,  setLoading]  = useState(false)

  async function claim(event: FormEvent) {
    event.preventDefault()
    const u = username.trim().replace(/^@/, '')
    const e = email.trim()
    if (!u)              { setError('Enter your GitHub username.'); return }
    if (!e.includes('@')) { setError('Enter a valid email address.'); return }
    setError(null); setLoading(true)
    try {
      const resp = await fetch(CLAIM_URL, {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ github_username: u, email: e }),
      })
      const data = await resp.json()
      if (!resp.ok) throw new Error(data.error ?? `HTTP ${resp.status}`)
      setApiKey(data.api_key as string)
      setTier(data.tier as string)
    } catch (err) {
      setError(String(err))
    } finally {
      setLoading(false)
    }
  }

  const head = (
    <div className="title">
      <h1>{apiKey ? 'Your key is ready' : 'Get your sponsor key'}</h1>
      <p>The public API does not accept sponsor keys yet. Keep the key for when it does.</p>
    </div>
  )

  if (apiKey) return (
    <Page path="/claim-sponsor" head={head}>
      <section>
        <p>Plan: {tier}. A copy was sent to {email}.</p>
        <pre tabIndex={0}>{apiKey}</pre>
        <button type="button" onClick={() => void navigator.clipboard.writeText(apiKey)}>Copy key</button>
      </section>
    </Page>
  )

  return (
    <Page path="/claim-sponsor" head={head}>
      <form className="form" onSubmit={e => void claim(e)} noValidate>
        <label>
          GitHub username
          <input value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" />
        </label>
        <label>
          Email address
          <input type="email" value={email} onChange={e => setEmail(e.target.value)} autoComplete="email" />
        </label>
        {error && <div role="alert" className="error">{error}</div>}
        <button disabled={loading}>{loading ? 'Checking your sponsorship' : 'Get key'}</button>
      </form>
    </Page>
  )
}
