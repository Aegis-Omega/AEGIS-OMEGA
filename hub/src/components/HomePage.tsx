import { RecordDemo } from './RecordDemo.js'
import { ApiStatus, Page, REPO_URL } from './Site.js'

export function HomePage() {
  const head = (
    <div className="hero">
      <h1>Know if an AI record was changed</h1>
      <p>AEGIS saves what you asked an AI and what it answered. If someone edits the record later, the check shows where.</p>
      <a className="button" href={`${REPO_URL}/tree/main/packages/aegis-py`}>Get the Python package</a>
    </div>
  )
  return (
    <Page path="/" head={head}>
      <RecordDemo />
      <section>
        <h2>What you can use</h2>
        <dl className="parts">
          <div>
            <dt>Records</dt>
            <dd>
              Free Python package. It wraps the Anthropic client, saves each call to a file and checks
              the file from the command line. It runs on your computer.
            </dd>
          </div>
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
        <h2>What a record does not tell you</h2>
        <p>
          It does not tell you the answer is right. The AI can be wrong, and the record will faithfully
          keep the mistake.
        </p>
        <p>
          It is not signed. Someone who rewrites the whole file and recalculates every line will pass the
          check, unless you kept the last code somewhere else.
        </p>
        <p>This is a one-person open-source project with no outside audit.</p>
      </section>
    </Page>
  )
}
