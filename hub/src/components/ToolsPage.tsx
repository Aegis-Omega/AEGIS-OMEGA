import { Card, Page, REPO_URL, Text } from './Site.js'

const TOOLS = [
  {
    name: 'Platform Picker', dir: 'platform-picker',
    text: 'Describe your topic, style and schedule. It scores TikTok, YouTube Shorts, Instagram Reels and Snapchat for you and explains each score.',
  },
  {
    name: 'Hook Generator', dir: 'hook-generator',
    text: 'Enter a topic, platform and tone. It writes ten opening lines you can copy.',
  },
  {
    name: 'Content Calendar', dir: 'content-calendar',
    text: 'Enter your topic, platforms and how often you post. It drafts four weeks of post ideas and exports them as TXT or CSV.',
  },
]

export function ToolsPage() {
  return (
    <Page path="/tools">
      <h1 style={{ fontSize: 36, fontWeight: 700, margin: '0 0 16px' }}>Creator tools</h1>
      <Text>
        Three small apps for people who post online. An AI model writes the suggestions; scores are
        its opinion, not a forecast of views.
      </Text>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4" style={{ margin: '28px 0' }}>
        {TOOLS.map(t => (
          <Card key={t.name} title={t.name}>
            <p style={{ margin: '0 0 14px' }}>{t.text}</p>
            <a href={`${REPO_URL}/tree/main/${t.dir}`}>Source code</a>
          </Card>
        ))}
      </div>
      <Text>
        The hosted versions open with a paid plan, and <a href="/pricing">paid plans are closed</a> for
        now. You can run the apps from source with your own DashScope (Qwen) key: set it
        in <code>VITE_DASHSCOPE_API_KEY</code>, and set <code>VITE_SKIP_LICENSE=true</code>.
      </Text>
    </Page>
  )
}
