import { useEffect, useState } from 'react'
import { Button, Field, Glass, StatusBadge } from '../design-system/index.js'
import type { Status } from '../design-system/index.js'
import { ApiStatus, Page, REPO_URL } from './Site.js'

const RECORD = 'The standard VAT rate in Croatia is 25%.'
const CHANGED = 'The standard VAT rate in Croatia is 15%.'

const RESULT: Record<Status, string> = {
  VERIFIED: 'The text matches its fingerprint. That does not mean the answer is right, only that nobody changed it.',
  FAILED: 'The text no longer matches the fingerprint taken when it was saved.',
  UNKNOWN: 'Checking the record in your browser.',
}

async function sha256(text: string): Promise<string> {
  const hash = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return [...new Uint8Array(hash)].map(b => b.toString(16).padStart(2, '0')).join('')
}

/** A real check: the glass breaks only when the SHA-256 of the text stops matching. */
function Proof() {
  const [text, setText] = useState(RECORD)
  const [saved, setSaved] = useState<string>()
  const [current, setCurrent] = useState<string>()

  useEffect(() => { void sha256(RECORD).then(setSaved) }, [])
  useEffect(() => {
    let stale = false
    void sha256(text).then(h => { if (!stale) setCurrent(h) })
    return () => { stale = true }
  }, [text])

  const status: Status = !saved || !current ? 'UNKNOWN' : saved === current ? 'VERIFIED' : 'FAILED'
  const edited = text !== RECORD
  return (
    <section className="proof">
      <Glass status={status} fingerprint={saved} />
      <div className="proof__copy">
        <h1>Change one word. <em>The record breaks.</em></h1>
        <Field label="Example of a saved AI answer" value={text} maxLength={120} autoComplete="off" spellCheck={false}
          onChange={e => setText(e.target.value)} />
        <div className="result" role="status">
          <StatusBadge status={status} />
          <p>{RESULT[status]}</p>
        </div>
        <Button onClick={() => setText(edited ? RECORD : CHANGED)}>{edited ? 'Restore the answer' : 'Change 25% to 15%'}</Button>
      </div>
    </section>
  )
}

export function HomePage() {
  return (
    <Page path="/" head={<Proof />}>
      <section>
        <h2>Keep a record of what AI told you</h2>
        <p>
          AEGIS Ω saves each question and answer to a file on your computer. Every entry carries the
          fingerprint of the one before it, so an edit shows up when you check the file.
        </p>
        <p><a href={`${REPO_URL}/tree/main/packages/aegis-py`}>Get the free Python package</a></p>
      </section>
      <section>
        <h2>Also here</h2>
        <dl className="parts">
          <div>
            <dt>Agent API</dt>
            <dd>
              Send a task in plain words. It searches the web, runs code when it needs to calculate, and
              returns the answer with the pages it used. <ApiStatus /> <a href="/docs">Read the API docs</a>
            </dd>
          </div>
          <div>
            <dt>Creator tools</dt>
            <dd>
              Three small apps for people who post online: choosing a platform, writing opening lines,
              planning a month. <a href="/tools">See the tools</a>
            </dd>
          </div>
        </dl>
      </section>
      <section>
        <h2>What a record does not prove</h2>
        <p>It does not prove the answer is right. A wrong answer is saved just as faithfully.</p>
        <p>
          It is not signed. Someone who rewrites the whole file and recalculates every fingerprint will
          pass the check, unless you kept the last fingerprint somewhere else.
        </p>
        <p>This is a one-person open-source project with no outside audit.</p>
      </section>
    </Page>
  )
}
