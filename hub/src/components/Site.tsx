// Shared frame for the public pages: navigation, footer, live API status.
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { T, SANS } from './console/consoleTokens.js'

export const API_BASE = 'https://aegis-vertex.aegisomega.com'
export const REPO_URL = 'https://github.com/Aegis-Omega/AEGIS-OMEGA'

const LINKS: [string, string][] = [
  ['/', 'Home'], ['/tools', 'Tools'], ['/docs', 'API docs'], ['/pricing', 'Pricing'],
]

type ApiState = 'checking' | 'on' | 'off' | 'unreachable'

const STATUS: Record<ApiState, { color: string; label: string }> = {
  checking:    { color: T.sub,   label: 'Checking the API…' },
  on:          { color: T.green, label: 'The API is on' },
  off:         { color: T.amber, label: 'The API is not switched on yet' },
  unreachable: { color: T.red,   label: 'The API could not be reached' },
}

/** Reads the public status endpoint, so the page never claims more than the API does. */
export function ApiStatus() {
  const [state, setState] = useState<ApiState>('checking')
  useEffect(() => {
    let gone = false
    fetch(`${API_BASE}/platform/status`)
      .then(r => r.json())
      .then(d => { if (!gone) setState(d?.data?.inference_backend_configured === true ? 'on' : 'off') })
      .catch(() => { if (!gone) setState('unreachable') })
    return () => { gone = true }
  }, [])
  const s = STATUS[state]
  return (
    <span role="status" style={{ display: 'inline-flex', alignItems: 'center', gap: 9, fontSize: 14, color: T.sub }}>
      <span aria-hidden style={{ width: 8, height: 8, borderRadius: '50%', background: s.color }} />
      {s.label}
    </span>
  )
}

export function Page({ path, children }: { path: string; children: ReactNode }) {
  return (
    <div style={{ background: T.bg, color: T.text, minHeight: '100vh', fontFamily: SANS }}>
      <nav style={{ borderBottom: `1px solid ${T.border}` }}>
        <div className="max-w-5xl mx-auto px-6 py-4 flex flex-wrap items-center gap-x-7 gap-y-2">
          <a href="/" style={{ color: T.text, fontWeight: 700, textDecoration: 'none', marginRight: 'auto' }}>AEGIS-Ω</a>
          {LINKS.map(([href, label]) => (
            <a key={href} href={href} aria-current={href === path ? 'page' : undefined}
              className="hover:text-white" style={{ color: href === path ? T.text : T.sub, fontSize: 14, textDecoration: 'none' }}>
              {label}
            </a>
          ))}
        </div>
      </nav>
      <main className="max-w-5xl mx-auto px-6 py-14">{children}</main>
      <footer style={{ borderTop: `1px solid ${T.border}`, color: T.sub, fontSize: 13 }}>
        <div className="max-w-5xl mx-auto px-6 py-6 flex flex-wrap gap-x-6 gap-y-2">
          <span>Built by Tarik Skalić, Bihać</span>
          <a href={REPO_URL} style={{ color: T.sub }}>Source code (AGPL-3.0)</a>
          <a href="mailto:info@aegisomega.com" style={{ color: T.sub }}>info@aegisomega.com</a>
        </div>
      </footer>
    </div>
  )
}

export function Heading({ children }: { children: ReactNode }) {
  return <h2 style={{ fontSize: 24, fontWeight: 700, margin: '0 0 14px' }}>{children}</h2>
}

export function Text({ children }: { children: ReactNode }) {
  return <p style={{ fontSize: 16, lineHeight: 1.65, color: T.sub, maxWidth: 680, margin: '0 0 14px' }}>{children}</p>
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div style={{ background: T.card, border: `1px solid ${T.border}`, borderRadius: 10, padding: 22 }}>
      <h3 style={{ fontSize: 16, fontWeight: 700, margin: '0 0 8px' }}>{title}</h3>
      <div style={{ fontSize: 15, lineHeight: 1.6, color: T.sub }}>{children}</div>
    </div>
  )
}
