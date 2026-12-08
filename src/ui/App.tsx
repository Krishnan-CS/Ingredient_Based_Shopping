import { useEffect } from 'react'
import { apiProfileService } from '../profile/apiProfiles'
import { ProfileProvider } from '../profile/ProfileProvider'
import type { ProfileService } from '../profile/ProfileService'
import type { CatalogService } from '../sources/CatalogService'
import { AskView } from './AskView'
import { CatalogProvider } from './catalog'
import { PreferencesView } from './PreferencesView'
import { ProductDetail } from './ProductDetail'
import { ResultsView } from './ResultsView'
import { matchProductPath, useHashLocation } from './router'

export function App({ service, profiles = apiProfileService }: { service: CatalogService; profiles?: ProfileService }) {
  return (
    <div className="app">
      <header className="masthead">
        <a href="#/" className="wordmark">
          Ingredient<span>-based shopping</span>
        </a>
        <p className="tagline">Find packaged foods by what is in them, and what is not.</p>
        <SiteNav />
      </header>
      <main className="main">
        <ProfileProvider service={profiles}>
          <CatalogProvider service={service}>
            <Routes />
          </CatalogProvider>
        </ProfileProvider>
      </main>
      <footer className="footer">
        <p>
          Product data is crowdsourced from Open Food Facts and may be incomplete or out of date. Always check the
          pack before you buy. No prices yet.
        </p>
        <p>
          Product data from{' '}
          <a href="https://world.openfoodfacts.org" target="_blank" rel="noreferrer">
            Open Food Facts
          </a>{' '}
          contributors, under the{' '}
          <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noreferrer">
            Open Database License (ODbL)
          </a>
          .
        </p>
      </footer>
    </div>
  )
}

type Page = 'browse' | 'ask' | 'preferences'

const PAGES: { page: Page; label: string; href: string }[] = [
  { page: 'browse', label: 'Browse', href: '#/' },
  { page: 'ask', label: 'Ask', href: '#/ask' },
  { page: 'preferences', label: 'Your preferences', href: '#/preferences' },
]

function pageOf(path: string): Page {
  if (path === '/ask') return 'ask'
  if (path === '/preferences') return 'preferences'
  return 'browse'
}

/** Browse, Ask and Your preferences, with the current page marked (product-browsing, "Navigation between pages"). */
function SiteNav() {
  const { path, query } = useHashLocation()
  const current = pageOf(path)
  return (
    <nav aria-label="Site" className="site-nav">
      <ul className="nav-list">
        {PAGES.map(({ page, label, href }) => (
          <li key={page}>
            <a
              // From a product, Browse returns to the results with the same filters.
              href={page === 'browse' && current === 'browse' && query ? `${href}?${query}` : href}
              className="nav-link"
              aria-current={page === current ? 'page' : undefined}
            >
              {label}
              {page === 'ask' && <span className="nav-soon"> (soon)</span>}
            </a>
          </li>
        ))}
      </ul>
    </nav>
  )
}

function Routes() {
  const { path } = useHashLocation()
  const productId = matchProductPath(path)
  const view = productId ?? path

  // Start each view at the top, as a page navigation would.
  useEffect(() => {
    window.scrollTo?.(0, 0)
  }, [view])

  if (path === '/preferences') return <PreferencesView />
  if (path === '/ask') return <AskView />
  return productId !== null ? <ProductDetail id={productId} /> : <ResultsView />
}
