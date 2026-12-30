// The components this site uses from the AEGIS Ω design system, typed and with English
// labels. The stylesheets, fonts and scene scripts in this folder are unmodified copies.
import { useEffect, useId, useRef, useState } from 'react'
import type { ButtonHTMLAttributes, InputHTMLAttributes } from 'react'
import './tokens.css'
import './components.css'

export type Status = 'VERIFIED' | 'UNKNOWN' | 'FAILED'

const SIGIL: Record<Status, { ring: string; stem: string; dotted?: boolean }> = {
  VERIFIED: { ring: 'M9.2 20.2A8.6 8.6 0 1 1 14.8 20.2', stem: 'M12 3.2V9.4M5.6 20.4H18.4' },
  UNKNOWN: { ring: 'M9.2 20.2A8.6 8.6 0 1 1 14.8 20.2', stem: 'M12 12h.01', dotted: true },
  FAILED: {
    ring: 'M9.2 20.2A8.6 8.6 0 0 1 8 4.6M12 2.6A8.6 8.6 0 0 1 19.4 7.4M21.6 12.6A8.6 8.6 0 0 1 16.2 20',
    stem: 'M13.4 9.2L10.4 14.4M5.6 20.4H11',
  },
}

export function StatusBadge({ status }: { status: Status }) {
  const s = SIGIL[status]
  return (
    <span className="a-status" data-status={status}>
      <svg className="a-sigil" viewBox="0 0 24 24" width={20} height={20} aria-hidden="true">
        <path d={s.ring} strokeDasharray={s.dotted ? '.01 4.05' : undefined} strokeWidth={s.dotted ? 2.5 : undefined} />
        <path d={s.stem} strokeWidth={s.dotted ? 2.5 : undefined} />
      </svg>
      {status}
    </span>
  )
}

export function OmegaMark({ size = 44 }: { size?: number }) {
  return (
    <svg className="a-mark" viewBox="274 239 702 702" width={size} height={size} aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="24.5" strokeLinecap="round" strokeLinejoin="round">
        <path d="M565 896A279.6 279.6 0 1 1 685 896" /><path d="M626 287V545" />
        <path d="M441 739.5H526Q535 739.5 536.5 749L557 896" />
        <path d="M812 739.5H728Q719 739.5 717.5 749L696 896" /><path d="M457 896H795" />
      </g>
      <path d="M613.75 309V286.25A12.25 12.25 0 0 1 638.25 286.25V309Z" fill="var(--aegis-coral)" />
    </svg>
  )
}

export function Masthead({ links, current }: { links: [string, string][]; current: string }) {
  return (
    <header className="a-masthead">
      <a className="a-brand" href="/" aria-label="AEGIS Ω, home"><OmegaMark /><b>AEGIS <em>Ω</em></b></a>
      <nav aria-label="Main">
        {links.map(([href, label]) => (
          <a key={href} href={href} aria-current={href === current ? 'page' : undefined}>{label}</a>
        ))}
      </nav>
    </header>
  )
}

export function Button({ variant = 'primary', ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' }) {
  return <button type="button" className={`a-button a-button--${variant}`} {...props} />
}

export function Field({ label, hint, ...props }:
  InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const id = useId()
  return (
    <div className="a-field">
      <label htmlFor={id}>{label}</label>
      <input id={id} aria-describedby={hint ? `${id}-hint` : undefined} {...props} />
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </div>
  )
}

interface Scene {
  set(status: Status, cool: number, fingerprint?: string): void
  setMotion(on: boolean): boolean
  destroy(): void
}
type GlassFactory = (host: HTMLElement, options: { status: Status; cool: number; seal?: string }) => Scene | null

const LABEL: Record<Status, string> = {
  VERIFIED: 'The Ω mark in whole glass: the record matches.',
  UNKNOWN: 'The Ω mark as loose sand: not checked yet.',
  FAILED: 'The Ω mark in broken glass: the record does not match.',
}

/** The Ω made from a SHA-256 fingerprint. It breaks only when `status` is FAILED. */
export function Glass({ status, fingerprint }: { status: Status; fingerprint?: string }) {
  const host = useRef<HTMLDivElement>(null)
  const [scene, setScene] = useState<Scene | null>(null)
  const [unavailable, setUnavailable] = useState(false)
  const [still] = useState(() => matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [moving, setMoving] = useState(!still)

  useEffect(() => {
    let gone = false
    let made: Scene | null = null
    void import('./aegis-light.js').then(() => import('./aegis-glass.js')).then(() => {
      if (gone || !host.current) return
      const { AegisLight } = window as unknown as { AegisLight: { glass: GlassFactory } }
      made = AegisLight.glass(host.current, { status: 'UNKNOWN', cool: 0 })
      setScene(made)
      setUnavailable(!made)
    }).catch(() => { if (!gone) setUnavailable(true) })
    return () => { gone = true; made?.destroy() }
  }, [])
  // 0 = checked just now: the check runs on this page, so the glass is always freshly made.
  useEffect(() => { scene?.set(status, 0, fingerprint) }, [scene, status, fingerprint])

  return (
    <div className="a-scene a-scene--glass">
      <div ref={host} className="a-scene__light" role="img" aria-label={LABEL[status]}>
        {unavailable && <OmegaMark size={180} />}
      </div>
      {scene && !still && (
        <button type="button" className="a-motion" aria-label={moving ? 'Pause motion' : 'Resume motion'}
          onClick={() => { scene.setMotion(!moving); setMoving(!moving) }}>
          <svg viewBox="0 0 16 16" width={16} height={16} fill="currentColor" aria-hidden="true">
            <path d={moving ? 'M3 2h3.5v12H3zM9.5 2H13v12H9.5z' : 'M4 2l10 6-10 6z'} />
          </svg>
        </button>
      )}
    </div>
  )
}
