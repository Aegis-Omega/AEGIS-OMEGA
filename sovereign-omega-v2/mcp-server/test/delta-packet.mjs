import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import process from 'node:process'

import { Client } from '@modelcontextprotocol/sdk/client/index.js'
import { StdioClientTransport } from '@modelcontextprotocol/sdk/client/stdio.js'

const HEAD = 'a'.repeat(40)
const ART = 'c'.repeat(64)

// Same canonical form as harness/sdk/delta_packet.py: sorted keys, no whitespace.
function canon(v) {
  if (Array.isArray(v)) return `[${v.map(canon).join(',')}]`
  if (v && typeof v === 'object') {
    return `{${Object.keys(v).sort().map((k) => `${JSON.stringify(k)}:${canon(v[k])}`).join(',')}}`
  }
  return JSON.stringify(v)
}

function packet(assistant, value) {
  const p = {
    schema: 'AEGIS_DELTA_PACKET_V1', seq: 0, prev_hash: '0'.repeat(64),
    sender: { assistant, session: 's' }, work_unit: { id: 'w', summary: 'u' },
    head: { repo: 'Aegis-Omega/AEGIS-OMEGA', ref: 'refs/pull/1/head', sha: HEAD, resolved_at: '2026-11-24T00:00:00Z' },
    claims: [{ claim_key: 'ci', kind: 'HOSTED_CI', status: 'VERIFIED', value,
      evidence: [{ kind: 'HOSTED_CI', head_sha: HEAD, artifact_sha256: ART }] }],
    open_items: [],
  }
  p.body_hash = createHash('sha256').update(canon(p)).digest('hex')
  return p
}

const transport = new StdioClientTransport({ command: process.execPath, args: ['dist/index.js'], env: { ...process.env }, stderr: 'pipe' })
const client = new Client({ name: 'aegis-delta-test', version: '1.0.0' })

try {
  await client.connect(transport)
  const names = (await client.listTools()).tools.map((t) => t.name)
  assert(names.includes('aegis_delta_verify') && names.includes('aegis_delta_reconcile'))

  const call = async (name, packets) => JSON.parse((await client.callTool({ name, arguments: { packets } })).content[0].text)

  const good = await call('aegis_delta_verify', [packet('claude', 'green')])
  assert.equal(good.ok, true, JSON.stringify(good))

  const tampered = packet('claude', 'green')
  tampered.claims[0].value = 'red'
  assert.equal((await call('aegis_delta_verify', [tampered])).ok, false)

  const rec = await call('aegis_delta_reconcile', [packet('claude', 'green'), packet('codex', 'red')])
  assert.equal(rec.claims.ci.status, 'CONFLICT')

  console.log('MCP_DELTA_PASS verify + reconcile via stdio, TS and Python canon agree')
} finally {
  await client.close()
}
