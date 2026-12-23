// Path router. Retired pages (/platform, /console, /runtime, /compliance, /tools) show the home page.
import { ClaimSponsorPage } from './components/ClaimSponsorPage.js'
import { DocsPage }         from './components/DocsPage.js'
import { HomePage }         from './components/HomePage.js'
import { PricingPage }      from './components/PricingPage.js'

const path = window.location.pathname

export default function App() {
  if (path === '/pricing')       return <PricingPage />
  if (path === '/claim-sponsor') return <ClaimSponsorPage />
  if (path === '/docs')          return <DocsPage />
  return <HomePage />
}
