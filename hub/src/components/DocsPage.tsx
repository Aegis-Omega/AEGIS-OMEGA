import type { ReactNode } from 'react'
import { MONO, T } from './console/consoleTokens.js'
import { API_BASE, ApiStatus, Heading, Page, REPO_URL, Text } from './Site.js'

function Code({ children }: { children: string }) {
  return (
    <pre tabIndex={0} style={{ background: T.inset, border: `1px solid ${T.border}`, borderRadius: 8, padding: 16, fontFamily: MONO, fontSize: 13, lineHeight: 1.6, overflowX: 'auto', margin: '0 0 18px' }}>
      {children}
    </pre>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section style={{ marginTop: 52 }}><Heading>{title}</Heading>{children}</section>
}

const ERRORS: [string, string, string][] = [
  ['400', 'INVALID_INPUT', 'The task is missing, empty or longer than 20,000 characters.'],
  ['401', 'UNAUTHORIZED', 'The key is missing or wrong.'],
  ['502', 'MODEL_REQUEST_FAILED', 'The model provider returned an error. Try again.'],
  ['503', 'MODEL_BACKEND_UNAVAILABLE', 'The API is not switched on.'],
  ['503', 'PLATFORM_AUTH_UNCONFIGURED', 'The server has no access key set yet.'],
]

export function DocsPage() {
  return (
    <Page path="/docs">
      <h1 style={{ fontSize: 36, fontWeight: 700, margin: '0 0 16px' }}>API docs</h1>
      <Text>
        Base address: <code>{API_BASE}</code>. Requests and responses are JSON. Every request except
        the status check needs a key in the <code>x-api-key</code> header.
      </Text>
      <ApiStatus />

      <Section title="Run a task">
        <Text><code>POST /platform/agent</code></Text>
        <Code>{`curl ${API_BASE}/platform/agent \\
  -H "x-api-key: YOUR_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"task": "Compare the VAT rates in Croatia and Slovenia, with sources."}'`}</Code>
        <Text>The result is under <code>data</code>:</Text>
        <Code>{`{
  "answer": "…",
  "complete": true,
  "stop_reason": "end_turn",
  "sources": [{ "url": "https://…", "title": "…" }],
  "usage": { "input_tokens": 0, "output_tokens": 0, "requests": 1 }
}`}</Code>
        <Text>
          When <code>complete</code> is false the answer was cut short; <code>stop_reason</code> says
          why. If the model declined the task, <code>stop_reason</code> is <code>refusal</code> and the
          answer is empty. A task can take several minutes, so set a long timeout.
        </Text>
        <Text>The same thing with a form instead of code: <a href={`${API_BASE}/app`}>{API_BASE}/app</a>.</Text>
      </Section>

      <Section title="Business review">
        <Text>
          <code>POST /platform/collaborate</code> takes an <code>objective</code> and
          a <code>mode</code>, and returns notes under 39 department headings. One model call writes
          all of them; there are no separate agents behind the headings, and the response says so
          in <code>execution_kind</code>.
        </Text>
      </Section>

      <Section title="Check the status">
        <Text>
          <code>GET /platform/status</code> needs no key. <code>inference_backend_configured</code> is
          true when the API can answer tasks.
        </Text>
      </Section>

      <Section title="Errors">
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
            <thead>
              <tr>{['Status', 'Code', 'Meaning'].map(h => <th key={h} style={{ textAlign: 'left', padding: '8px 14px 8px 0', color: T.sub }}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {ERRORS.map(([status, code, meaning]) => (
                <tr key={code} style={{ borderTop: `1px solid ${T.border}` }}>
                  <td style={{ padding: '10px 14px 10px 0' }}>{status}</td>
                  <td style={{ padding: '10px 14px 10px 0', fontFamily: MONO, fontSize: 13 }}>{code}</td>
                  <td style={{ padding: '10px 0', color: T.sub }}>{meaning}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>

      <Section title="Not available">
        <Text>
          Background runs and live event streams (<code>/platform/executions</code>) return 503 on the
          public API. They only work when you run
          the <a href={`${REPO_URL}/tree/main/sovereign-omega-v2`}>Python server</a> yourself.
        </Text>
      </Section>
    </Page>
  )
}
