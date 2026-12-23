// One scene and one gesture. While the visitor holds, real checks run on their device
// (src/scene/checks.ts); let go and they stop.
import { useCallback, useEffect, useRef, useState } from 'react'
import type { KeyboardEvent, PointerEvent } from 'react'
import { corrected, runCheck, shipped, TOTAL } from '../scene/checks.js'
import { createSound } from '../scene/sound.js'
import { createUna } from '../scene/una.js'
import type { Una } from '../scene/una.js'
import { REPO_URL } from './Site.js'

const TEXT = {
  en: {
    touch: 'Press and hold', mouse: 'Press and hold', stopped: 'It stopped. Keep holding.',
    count: (p: number, f: number) => (f ? `${p} passed, ${f} failed` : `${p} passed`),
    broken: 'Marked as proven. It isn’t.',
    brokenText: (f: number) => `The label on this code says “mechanically proven”. Your device just checked it, and ${f} of ${TOTAL} checks failed.`,
    again: 'Hold again to check the corrected code',
    whole: 'Done means it passed.',
    wholeText: `All ${TOTAL} checks passed, on your device. We are building AEGIS Ω this way: agents do the work, and only what passes counts as done.`,
    source: 'See the fix', docs: 'Documentation', code: 'Source code', replay: 'Start over',
    canvas: 'The river Una at night. Hold Space to run the checks.',
    pause: 'Pause the scene', play: 'Play the scene', soundOn: 'Turn sound on', soundOff: 'Turn sound off',
  },
  bs: {
    touch: 'Drži prst na ekranu', mouse: 'Drži pritisnuto', stopped: 'Stalo je. Drži dalje.',
    count: (p: number, f: number) => (f ? `prošlo ${p}, palo ${f}` : `prošlo ${p}`),
    broken: 'Piše da je dokazano. Nije.',
    brokenText: (f: number) => `Na ovom kodu stoji oznaka „mehanički dokazano“. Tvoj uređaj ga je upravo provjerio i palo je ${f} od ${TOTAL} provjera.`,
    again: 'Drži opet, sad za ispravljen kod',
    whole: 'Gotovo je kad prođe.',
    wholeText: `Prošlo je svih ${TOTAL} provjera, na tvom uređaju. Tako gradimo AEGIS Ω: agenti rade posao, a gotovo je samo ono što prođe.`,
    source: 'Pogledaj ispravku', docs: 'Dokumentacija', code: 'Izvorni kod', replay: 'Ispočetka',
    canvas: 'Rijeka Una noću. Drži razmaknicu da se provjere pokrenu.',
    pause: 'Zaustavi scenu', play: 'Pokreni scenu', soundOn: 'Uključi zvuk', soundOff: 'Isključi zvuk',
  },
}
const lang = /^(bs|hr|sr)/i.test(new URLSearchParams(location.search).get('lang') ?? navigator.language) ? 'bs' : 'en'
const t = TEXT[lang]
const still = matchMedia('(prefers-reduced-motion: reduce)').matches
const coarse = matchMedia('(pointer: coarse)').matches

const RATE = 17 // checks per second while holding
const LANDING = 2100 // ms for the last light to land before the words appear

/** first: the code as shipped. broken: its result. second: the corrected code. whole: its result. */
type Phase = 'first' | 'broken' | 'second' | 'whole'
const START = { phase: 'first' as Phase, passed: 0, failed: 0, landing: false }

export function HomePage() {
  const canvas = useRef<HTMLCanvasElement>(null)
  const una = useRef<Una | null>(null)
  const run = useRef({ ...START, timer: 0, end: 0, due: 0 })
  const drag = useRef<{ x: number; y: number; yaw: number; pitch: number } | null>(null)
  const view = useRef({ yaw: 0, pitch: 0 })
  const sound = useRef<ReturnType<typeof createSound> | null>(null)
  const [shown, setShown] = useState(START)
  const [holding, setHolding] = useState(false)
  const [moving, setMoving] = useState(!still)
  const [audible, setAudible] = useState(false)

  useEffect(() => {
    document.documentElement.lang = lang
    const scene = createUna(canvas.current!, { pieces: TOTAL, still })
    una.current = scene
    const r = run.current
    return () => { clearInterval(r.timer); clearTimeout(r.end); scene?.destroy(); document.documentElement.lang = 'en' }
  }, [])

  const show = () => {
    const { phase, passed, failed, landing } = run.current
    setShown({ phase, passed, failed, landing })
  }

  const release = useCallback(() => {
    clearInterval(run.current.timer)
    run.current.timer = 0
    setHolding(false)
  }, [])

  const finish = () => {
    const r = run.current
    release()
    r.landing = true
    if (r.phase === 'second') una.current?.whole()
    r.end = window.setTimeout(() => {
      r.phase = r.phase === 'first' ? 'broken' : 'whole'
      r.landing = false
      show()
    }, still ? 0 : LANDING)
  }

  const step = () => {
    const r = run.current
    const n = r.passed + r.failed
    const second = r.phase === 'second'
    const ok = runCheck(n, second ? corrected : shipped)
    una.current?.piece(n, ok, second)
    sound.current?.note(ok, n / TOTAL)
    if (ok) r.passed++; else r.failed++
    if (n + 1 === TOTAL) finish()
  }

  /** Follows the clock, so a slow device takes as long as a fast one. */
  const tick = () => {
    const r = run.current
    while (r.timer && r.due <= performance.now()) { r.due += 1000 / RATE; step() }
    show()
  }

  const hold = () => {
    const r = run.current
    if (r.timer || r.landing || r.phase === 'whole') return
    if (r.phase === 'broken') { r.phase = 'second'; r.passed = r.failed = 0 }
    setHolding(true)
    r.due = performance.now()
    r.timer = window.setInterval(tick, 1000 / RATE)
    tick()
  }

  const restart = () => {
    const r = run.current
    clearTimeout(r.end)
    Object.assign(r, START)
    una.current?.reset()
    show()
    canvas.current?.focus({ preventScroll: true })
  }

  const down = (e: PointerEvent) => {
    if (e.button) return
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current = { x: e.clientX, y: e.clientY, ...view.current }
    hold()
  }
  const move = (e: PointerEvent) => {
    const d = drag.current
    if (!d) return
    view.current = {
      yaw: Math.max(-0.75, Math.min(0.75, d.yaw - (e.clientX - d.x) * 0.004)),
      pitch: Math.max(-0.12, Math.min(0.35, d.pitch + (e.clientY - d.y) * 0.002)),
    }
    una.current?.look(view.current.yaw, view.current.pitch)
  }
  const up = () => { drag.current = null; release() }
  const key = (e: KeyboardEvent) => {
    if (e.key !== ' ' && e.key !== 'Enter') return
    e.preventDefault()
    if (!e.repeat) hold()
  }

  const { phase, passed, failed, landing } = shown
  const result = phase === 'broken' || phase === 'whole'
  const count = passed + failed
  return (
    <main className="una" data-phase={phase}>
      <canvas ref={canvas} tabIndex={0} role="button" aria-label={t.canvas}
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up} onLostPointerCapture={up}
        onKeyDown={key} onKeyUp={release} onBlur={release} onContextMenu={e => e.preventDefault()} />
      <p className="una__name">AEGIS Ω</p>
      <div className="una__controls">
        <button type="button" aria-label={audible ? t.soundOff : t.soundOn} onClick={() => {
          sound.current ??= createSound()
          sound.current.set(!audible)
          setAudible(!audible)
        }}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10v4h4l5 4V6l-5 4z" />{audible
            ? <path d="M16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11" /> : <path d="m17 10 4 4m0-4-4 4" />}</svg>
        </button>
        <button type="button" aria-label={moving ? t.pause : t.play} onClick={() => { una.current?.move(!moving); setMoving(!moving) }}>
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d={moving ? 'M9 6v12M15 6v12' : 'M8 5.5v13l10-6.5z'} /></svg>
        </button>
      </div>
      <div className="una__words">
        {result ? (
          <div className="una__result" key={phase}>
            <h1>{phase === 'broken' ? t.broken : t.whole}</h1>
            <p>{phase === 'broken' ? t.brokenText(failed) : t.wholeText}</p>
            {phase === 'broken' ? <p className="una__hint">{t.again}</p> : (
              <nav>
                <a href={`${REPO_URL}/pull/822`}>{t.source}</a>
                <a href="/docs">{t.docs}</a>
                <a href={REPO_URL}>{t.code}</a>
                <button type="button" onClick={restart}>{t.replay}</button>
              </nav>
            )}
          </div>
        ) : (
          <p className="una__hint">
            {count === 0 ? (coarse ? t.touch : t.mouse) : holding || landing ? t.count(passed, failed) : t.stopped}
          </p>
        )}
      </div>
      <p className="una__live" aria-live="polite">
        {result && (phase === 'broken' ? `${t.broken} ${t.brokenText(failed)}` : `${t.whole} ${t.wholeText}`)}
      </p>
    </main>
  )
}
