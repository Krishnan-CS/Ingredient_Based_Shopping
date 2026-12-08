import { entryMatchesTerm } from '../domain/match'
import type { IngredientEntry, Nutrition, Vocabulary } from '../domain/types'
import { useCatalog } from './catalogContext'
import { formatInr, formatQuantity, resultsHref } from './format'
import { LoadError } from './LoadError'
import { useFilters } from './useFilters'
import { useProduct } from './useProducts'

export function ProductDetail({ id }: { id: string }) {
  const { vocabulary } = useCatalog()
  const { filters, query } = useFilters()
  const { state, retry } = useProduct(id)
  const back = (
    <a className="back-link" href={resultsHref(query)}>
      ← Back to results
    </a>
  )

  if (state.status === 'loading') {
    return (
      <section className="detail" aria-busy="true">
        {back}
        <p className="status-message" role="status">
          Loading product…
        </p>
      </section>
    )
  }
  if (state.status === 'error') {
    return (
      <section className="detail">
        {back}
        <LoadError onRetry={retry} />
      </section>
    )
  }

  const product = state.data
  if (!product) {
    return (
      <section className="detail">
        <h1 className="detail-name">Product not found</h1>
        <p>There is no product with this link in the catalog.</p>
        <a className="button" href={resultsHref(query)}>
          Back to search
        </a>
      </section>
    )
  }

  const offers = product.offers.filter((o) => o.available !== false)
  return (
    <article className="detail">
      {back}
      <header className="detail-header">
        <p className="card-brand">{product.brand}</p>
        <h1 className="detail-name">{product.name}</h1>
        <dl className="detail-facts">
          <div>
            <dt>Category</dt>
            <dd>{product.category}</dd>
          </div>
          <div>
            <dt>Net quantity</dt>
            <dd>{formatQuantity(product.netQuantity)}</dd>
          </div>
          {product.gtin && (
            <div>
              <dt>Barcode</dt>
              <dd>{product.gtin}</dd>
            </div>
          )}
          <div>
            <dt>Price</dt>
            <dd>
              {offers.length === 0
                ? 'Price unavailable'
                : offers.map((o) => (
                    <span key={o.source} className="offer">
                      {formatInr(o.priceInr)} at {o.source}
                    </span>
                  ))}
            </dd>
          </div>
        </dl>
        {product.provenance?.source === 'openfoodfacts' && (
          <p className="provenance">
            <a href={product.provenance.url} target="_blank" rel="noreferrer">
              View on Open Food Facts
            </a>
            <span>· label data fetched {product.provenance.fetchedAt}</span>
          </p>
        )}
      </header>

      <section aria-labelledby="ingredients-heading">
        <h2 id="ingredients-heading">Ingredients</h2>
        <p className="section-note">As printed on the label, in label order.</p>
        <IngredientList entries={product.ingredients} include={filters.include} vocabulary={vocabulary} />
      </section>

      <section aria-labelledby="nutrition-heading">
        <h2 id="nutrition-heading">Nutrition</h2>
        <NutritionTable nutrition={product.nutrition} />
      </section>
    </article>
  )
}

function IngredientList({ entries, include, vocabulary }: { entries: IngredientEntry[]; include: string[]; vocabulary: Vocabulary }) {
  return (
    <ol className="ingredients">
      {entries.map((e, i) => {
        const matched = include.some((t) => entryMatchesTerm(e.id, t, vocabulary))
        return (
          <li key={i}>
            {matched ? (
              <mark className="ingredient-match">
                {e.text}
                <span className="visually-hidden"> (matches your include list)</span>
              </mark>
            ) : (
              e.text
            )}
            {e.contains.length > 0 && <IngredientList entries={e.contains} include={include} vocabulary={vocabulary} />}
          </li>
        )
      })}
    </ol>
  )
}

const ROWS: { key: Exclude<keyof Nutrition, 'basis'>; label: string; unit: string; indent?: boolean }[] = [
  { key: 'energyKcal', label: 'Energy', unit: 'kcal' },
  { key: 'proteinG', label: 'Protein', unit: 'g' },
  { key: 'carbsG', label: 'Carbohydrate', unit: 'g' },
  { key: 'totalSugarsG', label: 'Total sugars', unit: 'g', indent: true },
  { key: 'addedSugarsG', label: 'Added sugars', unit: 'g', indent: true },
  { key: 'fibreG', label: 'Dietary fibre', unit: 'g', indent: true },
  { key: 'fatG', label: 'Total fat', unit: 'g' },
  { key: 'satFatG', label: 'Saturated fat', unit: 'g', indent: true },
  { key: 'transFatG', label: 'Trans fat', unit: 'g', indent: true },
  { key: 'cholesterolMg', label: 'Cholesterol', unit: 'mg' },
  { key: 'sodiumMg', label: 'Sodium', unit: 'mg' },
]

export function NutritionTable({ nutrition }: { nutrition: Nutrition }) {
  const basis = nutrition.basis === '100ml' ? 'per 100 ml' : 'per 100 g'
  return (
    <table className="nutrition">
      <thead>
        <tr>
          <th scope="col">Nutrient</th>
          <th scope="col">{basis}</th>
        </tr>
      </thead>
      <tbody>
        {ROWS.map(({ key, label, unit, indent }) => {
          const v = nutrition[key]
          return (
            <tr key={key} className={indent ? 'indent' : undefined}>
              <th scope="row">{label}</th>
              <td>{v === undefined || v === null ? '—' : `${v} ${unit}`}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}
