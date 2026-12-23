import { NousButton } from './console/NousUI.js'
import { ApiStatus, Card, Heading, Page, REPO_URL, Text } from './Site.js'

export function HomePage() {
  return (
    <Page path="/">
      <section style={{ marginBottom: 72 }}>
        <h1 style={{ fontSize: 'clamp(32px, 5vw, 50px)', fontWeight: 700, lineHeight: 1.12, letterSpacing: '-0.02em', maxWidth: 760, margin: '0 0 20px' }}>
          Give it a task. It looks things up, runs the numbers and writes the answer.
        </h1>
        <Text>
          AEGIS is an assistant you reach through a web page or an API. It searches the web, reads
          pages, runs code when it needs to calculate something, and lists the sources it cites.
        </Text>
        <div className="flex flex-wrap items-center gap-5" style={{ marginTop: 26 }}>
          <NousButton href="/docs" size="lg">Read the API docs</NousButton>
          <ApiStatus />
        </div>
      </section>

      <section style={{ marginBottom: 72 }}>
        <Heading>What is here</Heading>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card title="Agent API">
            Send one task in plain words, get back an answer, its sources and the tokens it used.
            See the <a href="/docs">API docs</a>.
          </Card>
          <Card title="Creator tools">
            Three small apps: pick a social platform, write opening lines for a post, plan a month
            of content. See the <a href="/tools">tools</a>.
          </Card>
          <Card title="Receipts for AI calls">
            A Python library that records each call to a model in a chained log. If someone later
            edits, reorders or removes a record, the check fails. It is in
            the <a href={`${REPO_URL}/tree/main/packages/aegis-py`}>Python package</a>.
          </Card>
        </div>
      </section>

      <section>
        <Heading>What to know before you use it</Heading>
        <Text>
          The answers come from Claude, a model made by Anthropic. They can be wrong, so check
          anything important against the listed sources.
        </Text>
        <Text>
          A receipt shows that a record was not changed. It does not show that the answer in it is true.
        </Text>
        <Text>
          This is a one-person open-source project. It has not had an outside security or legal audit.
        </Text>
      </section>
    </Page>
  )
}
