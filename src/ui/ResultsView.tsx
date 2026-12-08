import { clearAll } from '../domain/filters'
import type { FilterState, IndexedProduct } from '../domain/types'
import { useCatalog } from './catalogContext'
import { FilterBar } from './FilterBar'
import { formatQuantity, priceLabel, productHref } from './format'
import { LoadError } from './LoadError'
import { useFilters } from './useFilters'
import { useProducts } from './useProducts'

export function ResultsView() {
  const { vocabulary } = useCatalog()
  const { filters, query, setFilters } = useFilters()
  const { state, retry } = useProducts(filters)
  const nameOf = (id: string) => vocabulary.terms.get(id)?.name ?? id

  // The filter bar stays usable while results load or after a failure; the URL keeps the filters.
  if (state.status !== 'ready') {
    return (
      <>
        <FilterBar filters={filters} setFilters={setFilters} />
        <section className="results" aria-labelledby="results-count" aria-busy={state.status === 'loading'}>
          <p id="results-count" className="results-count" aria-live="polite" aria-atomic="true">
            {state.status === 'loading' ? 'Loading products…' : 'Products could not be loaded'}
          </p>
          {state.status === 'error' && <LoadError onRetry={retry} />}
        </section>
      </>
    )
  }

  const { items: results, total } = state.data
  return (
    <>
      <FilterBar filters={filters} setFilters={setFilters} />
      <section className="results" aria-labelledby="results-count">
        <p id="results-count" className="results-count" aria-live="polite" aria-atomic="true">
          {total} {total === 1 ? 'product' : 'products'}
        </p>
        {results.length === 0 ? (
          <EmptyState filters={filters} nameOf={nameOf} onClear={() => setFilters(clearAll())} />
        ) : (
          <ul className="result-grid">
            {results.map((p) => (
              <li key={p.id}>
                <ProductCard product={p} query={query} excluded={filters.exclude.map(nameOf)} />
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  )
}

function ProductCard({ product, query, excluded }: { product: IndexedProduct; query: string; excluded: string[] }) {
  return (
    <a className="card" href={productHref(product.id, query)}>
      <span className="card-brand">{product.brand}</span>
      <span className="card-name">{product.name}</span>
      <span className="card-meta">
        <span>{formatQuantity(product.netQuantity)}</span>
        <span className="card-price">{priceLabel(product)}</span>
      </span>
      {excluded.length > 0 && (
        <span className="card-badges">
          {excluded.map((name) => (
            <span key={name} className="badge badge-free">
              No {name.toLowerCase()} listed
            </span>
          ))}
        </span>
      )}
    </a>
  )
}

function EmptyState({ filters, nameOf, onClear }: { filters: FilterState; nameOf: (id: string) => string; onClear: () => void }) {
  const describe = (ids: string[]) => ids.map(nameOf).join(', ')
  return (
    <div className="empty-state">
      <p className="empty-title">No products match these filters.</p>
      <ul className="empty-filters">
        {filters.include.length > 0 && <li>Must contain: {describe(filters.include)}</li>}
        {filters.exclude.length > 0 && <li>Must not contain: {describe(filters.exclude)}</li>}
      </ul>
      <button type="button" className="button" onClick={onClear}>
        Clear all filters
      </button>
    </div>
  )
}
