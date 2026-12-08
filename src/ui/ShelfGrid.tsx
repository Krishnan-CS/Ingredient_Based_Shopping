import { setShelf } from '../domain/filters'
import type { FilterState } from '../domain/types'
import { useShelves } from './useProducts'

const count = new Intl.NumberFormat('en-IN')

/** Shop-by shelves, shown on the browse page before any filter is set (product-browsing, "Shelf grid"). */
export function ShelfGrid({ filters, setFilters }: { filters: FilterState; setFilters: (next: FilterState) => void }) {
  const { state } = useShelves()
  if (state.status !== 'ready') return null
  const shelves = state.data.filter((s) => s.products > 0)
  if (shelves.length === 0) return null
  return (
    <section className="shelves" aria-labelledby="shelves-heading">
      <h2 id="shelves-heading" className="section-heading">
        Shop by shelf
      </h2>
      <ul className="shelf-grid">
        {shelves.map((s) => (
          <li key={s.id}>
            <button type="button" className="shelf" onClick={() => setFilters(setShelf(filters, s.id))}>
              <span className="shelf-name">{s.name}</span>
              <span className="shelf-count">
                {`${count.format(s.products)} ${s.products === 1 ? 'product' : 'products'} · ${count.format(s.complete)} fully recognised`}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
