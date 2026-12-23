// The checks the home page runs in the visitor's browser.
//
// Subject: the object-key order in sovereign-omega-v2/src/core/canonicalize.ts, whose header
// says "T0 (mechanically proven)". `shipped` is that comparator copied unchanged from commit
// 1b7daec89; `corrected` is the one proposed in PR #822.
// Reference: the sorting example printed in RFC 8785, section 3.2.3. KEYS is in the order the
// standard gives, so the expected answer never comes from either version of the code.

type Compare = (a: string, b: string) => number

export const shipped: Compare = (a, b) => {
  for (let i = 0; i < Math.min(a.length, b.length); i++) {
    const diff = (a.codePointAt(i) ?? 0) - (b.codePointAt(i) ?? 0)
    if (diff !== 0) return diff
  }
  return a.length - b.length
}

export const corrected: Compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0)

const KEYS = ['\r', '1', '\u0080', '\u00f6', '\u20ac', '\u{1f600}', '\ufb33']

/** Every non-empty subset of the example: 127 checks. */
export const TOTAL = 2 ** KEYS.length - 1

/** Runs check n (0 to TOTAL - 1). The order is scattered so failures are not all at the end. */
export function runCheck(n: number, compare: Compare): boolean {
  const mask = ((n * 53) % TOTAL) + 1
  const expected = KEYS.filter((_, i) => mask & (1 << i))
  const got = [...expected].reverse().sort(compare)
  return got.every((key, i) => key === expected[i])
}
