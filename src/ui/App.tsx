import { useEffect } from 'react'
import { apiProfileService } from '../profile/apiProfiles'
import { ProfileProvider } from '../profile/ProfileProvider'
import type { ProfileService } from '../profile/ProfileService'
import type { CatalogService } from '../sources/CatalogService'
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
        <nav aria-label="Site">
          <a href="#/preferences" className="nav-link">
            Your preferences
          </a>
        </nav>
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

function Routes() {
  const { path } = useHashLocation()
  const productId = matchProductPath(path)
  const view = productId ?? path

  // Start each view at the top, as a page navigation would.
  useEffect(() => {
    window.scrollTo?.(0, 0)
  }, [view])

  if (path === '/preferences') return <PreferencesView />
  return productId !== null ? <ProductDetail id={productId} /> : <ResultsView />
}
