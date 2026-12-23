interface Row {
  article: string
  obligation: string
  mechanism: string
  detail: string
}

// 'evidenced' needs a repository path to the test or record that shows it. Until then a row
// stays 'in_review'. Checked by sovereign-omega-v2/test/unit/hub-compliance-claims.test.ts.
export type ArticleRow =
  | (Row & { status: 'in_review' })
  | (Row & { status: 'evidenced'; evidence: string })

export const COMPLIANCE_ROWS: ArticleRow[] = [
  {
    article: 'AI Act Art. 12',
    obligation: 'Logging capability',
    mechanism: 'SHA-256 hash-chained MetacognitiveLoop',
    status: 'in_review',
    detail: 'Log entries are linked by SHA-256 from a genesis record. certifyMetacognitiveLoop() detects a later change to an entry.',
  },
  {
    article: 'AI Act Art. 12',
    obligation: 'Events recorded while the system runs',
    mechanism: 'dag_step + agent_event + tool_call SSE events per execution',
    status: 'in_review',
    detail: 'The bridge emits these events with an ISO-8601 timestamp and an execution_id.',
  },
  {
    article: 'AI Act Art. 19',
    obligation: 'Retention of logs',
    mechanism: 'Supabase revenue_cycles table',
    status: 'in_review',
    detail: 'When Supabase is configured, the bridge writes one record per completed cycle.',
  },
  {
    article: 'AI Act Art. 13',
    obligation: 'Information for deployers',
    mechanism: '/docs reference + PlatformContract schema + epistemic tiers',
    status: 'in_review',
    detail: 'The platform contract (platform-contract.ts) is versioned and public. The tiers T0–T4 label how certain a claim is.',
  },
  {
    article: 'AI Act Art. 14',
    obligation: 'Human oversight',
    mechanism: 'Automaton-3 authority evaluator',
    status: 'in_review',
    detail: 'The evaluator denies action classes D2–D4 unless it can verify an operator approval.',
  },
  {
    article: 'AI Act Art. 50',
    obligation: 'People know they interact with AI',
    mechanism: 'Live / demo badge in the NOUS console',
    status: 'in_review',
    detail: 'The console labels its data source as live or demo.',
  },
  {
    article: 'GDPR Art. 32',
    obligation: 'Security of processing',
    mechanism: 'Hash-only API key storage',
    status: 'in_review',
    detail: 'API keys are stored as SHA-256 hashes. The raw key is returned once, at provisioning.',
  },
]
