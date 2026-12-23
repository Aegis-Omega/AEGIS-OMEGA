/**
 * The public site may not claim legal conformity that nobody has evidenced.
 * Breaks when: a row on /compliance is marked evidenced without a file that shows it,
 * or site copy states that AEGIS already complies with a law or a standard.
 * EPISTEMIC TIER: T1
 */
import { existsSync, readFileSync, readdirSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { COMPLIANCE_ROWS } from '../../../hub/src/lib/complianceRows.js'

const REPO_ROOT = resolve(process.cwd(), '..')

const CONFORMITY_CLAIMS = [
  /\b(GDPR|EU AI Act|AI Act|ISO ?27001|SOC ?2)[- ](compliant|certified|aligned)\b/i,
  /\bmapping COMPLETE\b/,
  /\bimplements EU AI Act\b/i,
  /\bGDPR (compliance built-in|Article \d+ mitigated|advantage)\b/i,
  /\bcontrols partially satisfied\b/i,
  /\bcompliance\. AEGIS can prove it\b/i,
  /\bArticle 12 evidence by construction\b/i,
  /\bright to erasure: key revocation covers this\b/i,
  /\bArticle 12 — automatic logging ✓/,
  /\bat regulatory grade\b/i,
]

function sourceFiles(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap(entry =>
    entry.isDirectory() ? sourceFiles(join(dir, entry.name))
      : /\.(tsx?|html)$/.test(entry.name) ? [join(dir, entry.name)] : [])
}

describe('public compliance claims', () => {
  it('every row is either under review or points to evidence in this repository', () => {
    const unsupported = COMPLIANCE_ROWS
      .filter(row => row.status !== 'in_review')
      .filter(row => !('evidence' in row) || !existsSync(join(REPO_ROOT, String(row.evidence))))
      .map(row => `${row.article}: ${row.status}`)
    expect(unsupported).toEqual([])
  })

  it('site copy does not state conformity as a fact', () => {
    const hub = join(REPO_ROOT, 'hub')
    const claims = [...sourceFiles(join(hub, 'src')), join(hub, 'index.html')].flatMap(file =>
      readFileSync(file, 'utf8').split('\n').flatMap((line, i) =>
        CONFORMITY_CLAIMS.some(claim => claim.test(line)) ? [`${file.slice(REPO_ROOT.length + 1)}:${i + 1}`] : []))
    expect(claims).toEqual([])
  })
})
