// Sales are closed: the public API accepts only the operator's own key, so a key
// sold here would not work. Reopen once worker-src/index.ts checks customer keys.
// The payment functions in supabase/functions/ are unchanged.
import { ApiStatus, Page, REPO_URL, Text } from './Site.js'

export function PricingPage() {
  return (
    <Page path="/pricing">
      <h1 style={{ fontSize: 36, fontWeight: 700, margin: '0 0 16px' }}>Paid plans are closed for now</h1>
      <Text>
        The API does not accept customer keys yet, so there is nothing to sell. Plans will open when
        a key bought here works from the first request.
      </Text>
      <Text>
        Already paid? Write to <a href="mailto:info@aegisomega.com">info@aegisomega.com</a> from the
        address you paid with.
      </Text>
      <Text>
        The source code is free under AGPL-3.0: <a href={REPO_URL}>get it on GitHub</a>.
      </Text>
      <ApiStatus />
    </Page>
  )
}
