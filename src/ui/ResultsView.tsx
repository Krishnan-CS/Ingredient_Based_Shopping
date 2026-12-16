import { clearAll, hasFilters } from '../domain/filters'
import { shelfLabel } from '../domain/shelves'
import type { FilterState, NutrientBound } from '../domain/types'
import { useProfile } from '../profile/profileContext'
import type { ResultItem } from '../sources/CatalogService'
import { useCatalog } from './catalogContext'
import { FilterBar } from './FilterBar'
import { formatQuantity, priceLabel, productHref } from './format'
import { LoadError } from './LoadError'
import { chipLabel, NUTRIENT_ORDER, nutrientList } from './nutrients'
import { NutritionFilters } from './NutritionFilters'
import { QuickExclusions } from './QuickExclusions'
import { ShelfGrid } from './ShelfGrid'
import { useFilters } from './useFilters'
import { useProducts, useResultsOrder, type MoreState } from './useProducts'

/** Reasons shown on a result card in recommended order. */
const CARD_REASONS = 3

export function ResultsView() {
  const { vocabulary } = useCatalog()
  const { filters, query, setFilters } = useFilters()
  const { state, retry, loadMore, more, recommended } = useProducts(filters)
  const nameOf = (id: string) => vocabulary.terms.get(id)?.name ?? id

  // Two columns on wide screens: the filters on the left, the results on the right. Stacked on phones.
  const sidebar = (
    // On phones the shelves give way to the results once any filter is set; the sidebar always shows them.
    <aside className={`browse-filters${hasFilters(filters) ? ' is-filtered' : ''}`} aria-label="Filters">
      <QuickExclusions filters={filters} setFilters={setFilters} />
      <NutritionFilters filters={filters} setFilters={setFilters} />
      <ShelfGrid filters={filters} setFilters={setFilters} />
    </aside>
  )

  // The filter bar stays usable while results load or after a failure; the URL keeps the filters.
  if (state.status !== 'ready') {
    return (
      <>
        <FilterBar filters={filters} setFilters={setFilters} />
        <div className="browse">
          {sidebar}
          <section className="results" aria-labelledby="results-count" aria-busy={state.status === 'loading'}>
            <ResultsTools filters={filters} setFilters={setFilters} />
            <p id="results-count" className="results-count" aria-live="polite" aria-atomic="true">
              {state.status === 'loading' ? 'Loading products…' : 'Products could not be loaded'}
            </p>
            {state.status === 'error' && <LoadError onRetry={retry} />}
          </section>
        </div>
      </>
    )
  }

  const { items: results, total, nextOffset, leftOut, leftOutNutrition } = state.data
  const bounds = NUTRIENT_ORDER.filter((b) => filters.nutrients?.[b] !== undefined)
  return (
    <>
      <FilterBar filters={filters} setFilters={setFilters} />
      <div className="browse">
        {sidebar}
        <section className="results" aria-labelledby="results-count">
          <ResultsTools filters={filters} setFilters={setFilters} />
          <p id="results-count" className="results-count" aria-live="polite" aria-atomic="true">
            {total} {total === 1 ? 'product' : 'products'}
          </p>
          {recommended && leftOut !== undefined && leftOut > 0 && (
            <p className="left-out">
              {leftOut} matching {leftOut === 1 ? 'product was' : 'products were'} left out by your preferences.{' '}
              <a href="#/preferences">Review your preferences</a>
            </p>
          )}
          {leftOutNutrition !== undefined && leftOutNutrition > 0 && (
            <p className="left-out left-out-nutrition">
              {leftOutNutrition} {leftOutNutrition === 1 ? 'product was' : 'products were'} left out because{' '}
              {leftOutNutrition === 1 ? 'its label doesn’t' : 'their labels don’t'} state {nutrientList(bounds)}.
            </p>
          )}
          {results.length === 0 && recommended && leftOut ? (
            <p className="empty-title">None of the matching products fit your preferences.</p>
          ) : results.length === 0 ? (
            <EmptyState filters={filters} nameOf={nameOf} onClear={() => setFilters(clearAll(filters))} />
          ) : (
            <ul className="result-grid">
              {results.map((p) => (
                <li key={p.id}>
                  <ProductCard product={p} query={query} excluded={filters.exclude.map(nameOf)} />
                </li>
              ))}
            </ul>
          )}
          {nextOffset !== null && <ShowMore shown={results.length} total={total} state={more} onClick={loadMore} />}
        </section>
      </div>
    </>
  )
}

/** "Only fully recognised labels", and the order switch (or the invitation to set preferences). */
function ResultsTools({ filters, setFilters }: { filters: FilterState; setFilters: (next: FilterState) => void }) {
  const profile = useProfile()
  const { offered, recommended } = useResultsOrder(filters)
  return (
    <div className="results-tools">
      <label className="choice">
        <input
          type="checkbox"
          checked={filters.completeOnly === true}
          onChange={(e) => setFilters({ ...filters, completeOnly: e.target.checked || undefined })}
        />
        Only fully recognised labels
      </label>
      {offered ? (
        <div className="segmented" role="group" aria-label="Order">
          <button
            type="button"
            className="segment"
            aria-pressed={!recommended}
            onClick={() => setFilters({ ...filters, order: undefined })}
          >
            A to Z
          </button>
          <button
            type="button"
            className="segment"
            aria-pressed={recommended}
            onClick={() => setFilters({ ...filters, order: 'recommended' })}
          >
            Recommended for you
          </button>
        </div>
      ) : (
        profile.status === 'ready' &&
        !profile.hasPreferences && (
          <p className="invitation">
            <a href="#/preferences">Set your preferences</a> to see products recommended for you.
          </p>
        )
      )}
    </div>
  )
}

function ShowMore({ shown, total, state, onClick }: { shown: number; total: number; state: MoreState; onClick: () => void }) {
  return (
    <div className="show-more">
      <p className="show-more-count">
        Showing {shown} of {total}
      </p>
      <button type="button" className="button" onClick={onClick} disabled={state === 'loading'}>
        {state === 'loading' ? 'Loading more…' : 'Show more'}
      </button>
      {state === 'error' && (
        <p role="alert" className="show-more-error">
          More products could not be loaded. Please try again.
        </p>
      )}
    </div>
  )
}

function LabelBadge({ status }: { status: ResultItem['labelStatus'] }) {
  if (status === 'partial') return <span className="badge badge-warn">Some ingredients not recognised</span>
  if (status === 'missing') return <span className="badge badge-warn">No ingredient list</span>
  return null
}

export function ProductCard({ product, query, excluded }: { product: ResultItem; query: string; excluded: string[] }) {
  const reasons = product.recommendation?.reasons.slice(0, CARD_REASONS) ?? []
  const showBadges = excluded.length > 0 || product.labelStatus !== 'complete'
  return (
    <a className="card" href={productHref(product.id, query)}>
      <span className="card-brand">{product.brand}</span>
      <span className="card-name">{product.name}</span>
      <span className="card-meta">
        <span>{formatQuantity(product.netQuantity)}</span>
        <span className="card-price">{priceLabel(product)}</span>
      </span>
      {showBadges && (
        <span className="card-badges">
          {excluded.map((name) => (
            <span key={name} className="badge badge-free">
              No {name.toLowerCase()} listed
            </span>
          ))}
          <LabelBadge status={product.labelStatus} />
        </span>
      )}
      {reasons.length > 0 && (
        <span className="card-reasons">
          <span className="visually-hidden">Why it is recommended: </span>
          {reasons.map((r, i) => (
            <span key={i} className={`reason reason-${r.kind}`}>
              {r.text}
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
        {filters.completeOnly && <li>Only fully recognised labels</li>}
        {filters.shelf && <li>Shelf: {shelfLabel(filters.shelf)}</li>}
        {NUTRIENT_ORDER.filter((b: NutrientBound) => filters.nutrients?.[b] !== undefined).map((b) => (
          <li key={b}>{chipLabel(b, filters.nutrients![b]!)}</li>
        ))}
      </ul>
      <button type="button" className="button" onClick={onClear}>
        Clear all filters
      </button>
    </div>
  )
}
