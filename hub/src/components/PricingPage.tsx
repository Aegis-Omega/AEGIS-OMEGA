// Sales are closed: the public API accepts only the operator's own key, so a key
// sold here would not work. Reopen once worker-src/index.ts checks customer keys.
// The payment functions in supabase/functions/ are unchanged.
import { Page, REPO_URL } from './Site.js'

export function PricingPage() {
  const head = (
    <div className="wrap title">
      <h1>Paid plans are closed for now</h1>
      <p>The API does not accept customer keys yet, so there is nothing to sell. Plans will open when a key bought here works from the first request.</p>
    </div>
  )
  return (
    <Page path="/pricing" head={head}>
      <section>
        <p>The Python package and all the source code are free. <a href={REPO_URL}>Get them on GitHub</a></p>
        <p>Already paid? Write to <a href="mailto:info@aegisomega.com">info@aegisomega.com</a> from the address you paid with.</p>
      </section>
    </Page>
  )
}
