// An example record the visitor can edit. The hashes are real SHA-256, computed in the
// browser the same way the Python package chains them: each line covers the one before.
import { useEffect, useState } from 'react'

const LINES = [
  { who: 'Question', text: 'What is the VAT rate in Croatia?' },
  { who: 'Searched for', text: 'Croatia standard VAT rate' },
  { who: 'Answer', text: 'The standard rate is 25%.' },
]
const ORIGINAL = LINES.map(l => l.text)

async function chain(texts: string[]): Promise<string[]> {
  const out: string[] = []
  for (const [i, text] of texts.entries()) {
    const bytes = new TextEncoder().encode(JSON.stringify([i, out[i - 1] ?? '', LINES[i]!.who, text]))
    const hash = await crypto.subtle.digest('SHA-256', bytes)
    out.push([...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, '0')).join(''))
  }
  return out
}

export function RecordDemo() {
  const [texts, setTexts] = useState(ORIGINAL)
  const [recorded, setRecorded] = useState<string[]>([])
  const [current, setCurrent] = useState<string[]>([])

  useEffect(() => { void chain(ORIGINAL).then(setRecorded) }, [])
  useEffect(() => {
    let stale = false
    void chain(texts).then(h => { if (!stale) setCurrent(h) })
    return () => { stale = true }
  }, [texts])

  const broken = recorded.findIndex((h, i) => current[i] !== undefined && current[i] !== h)
  const rest = LINES.length - broken - 1

  return (
    <section className="demo" aria-labelledby="demo-title">
      <h2 id="demo-title">Try it: change any line</h2>
      <ol>
        {LINES.map((l, i) => (
          <li key={l.who} className={broken !== -1 && i >= broken ? 'broken' : undefined}>
            <label htmlFor={`line-${i}`}>{l.who}</label>
            <input id={`line-${i}`} value={texts[i]} maxLength={80} spellCheck={false} autoComplete="off"
              onChange={e => setTexts(texts.map((t, j) => (j === i ? e.target.value : t)))} />
            <code>{recorded[i]?.slice(0, 10)}</code>
          </li>
        ))}
      </ol>
      <div className="result">
        <div role="status" className={broken === -1 ? 'verdict' : 'verdict bad'}>
          {broken === -1
            ? 'The record is unchanged.'
            : `Changed at “${LINES[broken]!.who}”.${rest > 0 ? ' Nothing after it can be trusted.' : ''}`}
        </div>
        {broken !== -1 && <button type="button" onClick={() => setTexts(ORIGINAL)}>Undo my changes</button>}
      </div>
    </section>
  )
}
