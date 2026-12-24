// Path router. Retired pages (/platform, /console, /runtime, /compliance) show the home page.
import { ClaimSponsorPage } from './components/ClaimSponsorPage.js'
import { DocsPage }         from './components/DocsPage.js'
import { HomePage }         from './components/HomePage.js'
import { PricingPage }      from './components/PricingPage.js'
import { ToolsPage }        from './components/ToolsPage.js'

const path = window.location.pathname

export default function App() {
  if (path === '/pricing')       return <PricingPage />
  if (path === '/claim-sponsor') return <ClaimSponsorPage />
  if (path === '/docs')          return <DocsPage />
  if (path === '/tools')         return <ToolsPage />
  return <HomePage />
}
