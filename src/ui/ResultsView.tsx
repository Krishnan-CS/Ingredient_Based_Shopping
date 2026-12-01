import { useMemo } from 'react'
import { clearAll } from '../domain/filters'
import { filterProducts } from '../domain/match'
import type { FilterState, IndexedProduct } from '../domain/types'
import { useCatalog } from './catalogContext'
import { FilterBar } from './FilterBar'
import { formatQuantity, priceLabel, productHref } from './format'
import { useFilters } from './useFilters'

export function ResultsView() {
  const { products, vocabulary } = useCatalog()
  const { filters, query, setFilters } = useFilters()
  const results = useMemo(() => filterProducts(products, filters), [products, filters])
  const nameOf = (id: string) => vocabulary.terms.get(id)?.name ?? id

  return (
    <>
      <FilterBar filters={filters} setFilters={setFilters} />
      <section className="results" aria-labelledby="results-count">
        <p id="results-count" className="results-count" aria-live="polite" aria-atomic="true">
          {results.length} {results.length === 1 ? 'product' : 'products'}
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
