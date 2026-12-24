import { Page, REPO_URL } from './Site.js'

const TOOLS = [
  { name: 'Platform Picker', dir: 'platform-picker', text: 'Describe your topic, style and schedule. It scores TikTok, YouTube Shorts, Instagram Reels and Snapchat for you and explains each score.' },
  { name: 'Hook Generator', dir: 'hook-generator', text: 'Enter a topic, platform and tone. It writes ten opening lines you can copy.' },
  { name: 'Content Calendar', dir: 'content-calendar', text: 'Enter your topic, platforms and how often you post. It drafts four weeks of post ideas and exports them as TXT or CSV.' },
]

export function ToolsPage() {
  const head = (
    <div className="wrap title">
      <h1>Creator tools</h1>
      <p>Three small apps for people who post online. An AI model writes the suggestions; the scores are its opinion, not a forecast of views.</p>
    </div>
  )
  return (
    <Page path="/tools" head={head}>
      <dl className="parts">
        {TOOLS.map(t => (
          <div key={t.name}>
            <dt>{t.name}</dt>
            <dd>{t.text} <a href={`${REPO_URL}/tree/main/${t.dir}`}>Source code</a></dd>
          </div>
        ))}
      </dl>
      <section>
        <h2>How to run them</h2>
        <p>
          The hosted versions open with a paid plan, and <a href="/pricing">paid plans are closed</a> for
          now. You can run the apps from source with your own DashScope (Qwen) key: set it
          in <code>VITE_DASHSCOPE_API_KEY</code>, and set <code>VITE_SKIP_LICENSE=true</code>.
        </p>
      </section>
    </Page>
  )
}
