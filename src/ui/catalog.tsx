import { useEffect, useState, type ReactNode } from 'react'
import { CatalogContext } from './catalogContext'
import { loadCatalog, type LoadedCatalog } from '../sources/loadCatalog'
import type { ProductSource } from '../sources/ProductSource'

type CatalogState = { status: 'loading' } | { status: 'ready'; catalog: LoadedCatalog } | { status: 'failed'; message: string }


/** Loads, validates and indexes the source once. Dropped records are logged, not shown. */
export function CatalogProvider({ source, children }: { source: ProductSource; children: ReactNode }) {
  const [state, setState] = useState<CatalogState>({ status: 'loading' })

  useEffect(() => {
    let cancelled = false
    loadCatalog(source).then(
      (catalog) => {
        if (cancelled) return
        if (catalog.errors.length) {
          console.warn(`Catalog "${source.id}": dropped ${catalog.errors.length} invalid record(s)`, catalog.errors)
        }
        setState({ status: 'ready', catalog })
      },
      (e: unknown) => !cancelled && setState({ status: 'failed', message: e instanceof Error ? e.message : String(e) }),
    )
    return () => {
      cancelled = true
    }
  }, [source])

  if (state.status === 'loading') return <p className="status-message">Loading products…</p>
  if (state.status === 'failed') return <p className="status-message">Could not load products: {state.message}</p>
  return <CatalogContext.Provider value={state.catalog}>{children}</CatalogContext.Provider>
}
