import { useEffect } from 'react'
import type { CatalogService } from '../sources/CatalogService'
import { CatalogProvider } from './catalog'
import { ProductDetail } from './ProductDetail'
import { ResultsView } from './ResultsView'
import { matchProductPath, useHashLocation } from './router'

export function App({ service }: { service: CatalogService }) {
  return (
    <div className="app">
      <header className="masthead">
        <a href="#/" className="wordmark">
          Ingredient<span>-based shopping</span>
        </a>
        <p className="tagline">Find packaged foods by what is in them, and what is not.</p>
      </header>
      <main className="main">
        <CatalogProvider service={service}>
          <Routes />
        </CatalogProvider>
      </main>
      <footer className="footer">
        <p>
          Sample data for a prototype. Labels may not match current packs, so always check the pack. No prices yet.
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

  // Start each view at the top, as a page navigation would.
  useEffect(() => {
    window.scrollTo?.(0, 0)
  }, [productId])

  return productId !== null ? <ProductDetail id={productId} /> : <ResultsView />
}
