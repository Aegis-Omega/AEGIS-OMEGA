import type { ReactNode } from 'react'
import { API_BASE, ApiStatus, Page, REPO_URL } from './Site.js'

function Code({ children }: { children: string }) {
  return <pre tabIndex={0}>{children}</pre>
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section><h2>{title}</h2>{children}</section>
}

const ERRORS: [string, string, string][] = [
  ['400', 'INVALID_INPUT', 'The task is missing, empty or longer than 20,000 characters.'],
  ['401', 'UNAUTHORIZED', 'The key is missing or wrong.'],
  ['502', 'MODEL_REQUEST_FAILED', 'The model provider returned an error. Try again.'],
  ['503', 'MODEL_BACKEND_UNAVAILABLE', 'The API is not switched on.'],
  ['503', 'PLATFORM_AUTH_UNCONFIGURED', 'The server has no access key set yet.'],
]

export function DocsPage() {
  const head = (
    <div className="wrap title">
      <h1>API docs</h1>
      <p>
        Base address: <code>{API_BASE}</code>. Requests and responses are JSON. Every request except
        the status check needs a key in the <code>x-api-key</code> header.
      </p>
      <p><ApiStatus /></p>
    </div>
  )
  return (
    <Page path="/docs" head={head}>
      <Section title="Run a task">
        <p><code>POST /platform/agent</code></p>
        <Code>{`curl ${API_BASE}/platform/agent \\
  -H "x-api-key: YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"task": "Compare the VAT rates in Croatia and Slovenia, with sources."}'`}</Code>
        <p>The result is under <code>data</code>:</p>
        <Code>{`{
  "answer": "…",
  "complete": true,
  "stop_reason": "end_turn",
  "sources": [{ "url": "https://…", "title": "…" }],
  "usage": { "input_tokens": 0, "output_tokens": 0, "requests": 1 }
}`}</Code>
        <p>
          When <code>complete</code> is false the answer was cut short; <code>stop_reason</code> says
          why. If the model declined the task, <code>stop_reason</code> is <code>refusal</code> and the
          answer is empty. A task can take several minutes, so set a long timeout.
        </p>
        <p>The same thing with a form instead of code: <a href={`${API_BASE}/app`}>{API_BASE}/app</a>.</p>
      </Section>

      <Section title="Business review">
        <p>
          <code>POST /platform/collaborate</code> takes an <code>objective</code> and
          a <code>mode</code>, and returns notes under 39 department headings. One model call writes
          all of them; there are no separate agents behind the headings, and the response says so
          in <code>execution_kind</code>.
        </p>
      </Section>

      <Section title="Check the status">
        <p>
          <code>GET /platform/status</code> needs no key. <code>inference_backend_configured</code> is
          true when the API can answer tasks.
        </p>
      </Section>

      <Section title="Errors">
          <table>
            <thead>
              <tr>{['Status', 'Code', 'Meaning'].map(h => <th key={h}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {ERRORS.map(([status, code, meaning]) => (
                <tr key={code}>
                  <td>{status}</td>
                  <td><code>{code}</code></td>
                  <td>{meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
      </Section>

      <Section title="Not available">
        <p>
          Background runs and live event streams (<code>/platform/executions</code>) return 503 on the
          public API. They only work when you run
          the <a href={`${REPO_URL}/tree/main/sovereign-omega-v2`}>Python server</a> yourself.
        </p>
      </Section>
    </Page>
  )
}
