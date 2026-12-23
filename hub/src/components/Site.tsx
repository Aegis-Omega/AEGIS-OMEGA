// Shared frame for the public pages: navigation, footer, live API status.
import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

export const API_BASE = 'https://aegis-vertex.aegisomega.com'
export const REPO_URL = 'https://github.com/Aegis-Omega/AEGIS-OMEGA'

const LINKS: [string, string][] = [
  ['/tools', 'Tools'], ['/docs', 'API docs'], ['/pricing', 'Pricing'],
]

const STATUS = {
  checking:    'Checking whether the API is on',
  on:          'The API is on.',
  off:         'The API is not switched on yet.',
  unreachable: 'The API could not be reached.',
}

/** Reads the public status endpoint, so the page never claims more than the API does. */
export function ApiStatus() {
  const [state, setState] = useState<keyof typeof STATUS>('checking')
  useEffect(() => {
    let gone = false
    fetch(`${API_BASE}/platform/status`)
      .then(r => r.json())
      .then(d => { if (!gone) setState(d?.data?.inference_backend_configured === true ? 'on' : 'off') })
      .catch(() => { if (!gone) setState('unreachable') })
    return () => { gone = true }
  }, [])
  return <span role="status" className="status">{STATUS[state]}</span>
}

export function Page({ path, head, children }: { path: string; head: ReactNode; children: ReactNode }) {
  return (
    <>
      <header>
        <nav className="wrap nav">
          <a className="home" href="/" aria-current={path === '/' ? 'page' : undefined}>AEGIS-Ω</a>
          {LINKS.map(([href, label]) => (
            <a key={href} href={href} aria-current={href === path ? 'page' : undefined}>{label}</a>
          ))}
        </nav>
        <div className="wrap">{head}</div>
      </header>
      <main className="wrap sheet">{children}</main>
      <footer className="foot">
        <div className="wrap">
          <span>Built by Tarik Skalić in Bihać</span>
          <a href={REPO_URL}>Source code, AGPL-3.0</a>
          <a href="mailto:info@aegisomega.com">info@aegisomega.com</a>
        </div>
      </footer>
    </>
  )
}
