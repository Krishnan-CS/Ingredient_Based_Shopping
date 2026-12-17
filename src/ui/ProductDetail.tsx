import { entryMatchesTerm } from '../domain/match'
import type { Diet, DietMark, DietValue, IngredientEntry, LabelStatus, Nutrition, TermId, Vocabulary } from '../domain/types'
import { useProfile } from '../profile/profileContext'
import type { Fit, ProductView } from '../sources/CatalogService'
import { useCatalog } from './catalogContext'
import { formatInr, formatQuantity, productHref, resultsHref } from './format'
import { LoadError } from './LoadError'
import { useFilters } from './useFilters'
import { useAlternatives, useProduct } from './useProducts'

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
            <dt>Label</dt>
            <dd>{LABEL_STATUS[product.labelStatus]}</dd>
          </div>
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
        {product.diets && <DietBadges diets={product.diets} />}
        {product.dietMarks && product.dietMarks.length > 0 && <PackMarks marks={product.dietMarks} />}
      </header>

      {product.fit && <FitStatement fit={product.fit} />}

      <section aria-labelledby="ingredients-heading">
        <h2 id="ingredients-heading">Ingredients</h2>
        {product.labelStatus === 'missing' || product.ingredients.length === 0 ? (
          <p className="section-note">No ingredient list is available for this product. Check the pack.</p>
        ) : (
          <>
            <p className="section-note">As printed on the label, in label order.</p>
            <IngredientList entries={product.ingredients} include={filters.include} vocabulary={vocabulary} />
          </>
        )}
        <Traces product={product} vocabulary={vocabulary} />
      </section>

      <section aria-labelledby="nutrition-heading">
        <h2 id="nutrition-heading">Nutrition</h2>
        <NutritionTable nutrition={product.nutrition} />
      </section>

      <BetterChoices id={product.id} category={product.category} query={query} />
    </article>
  )
}

const LABEL_STATUS: Record<LabelStatus, string> = {
  complete: 'All ingredients recognised',
  partial: 'Some ingredients not recognised',
  missing: 'No ingredient list',
}

/** Diet names as used mid-sentence ("Jain" is a proper noun). */
const DIET_NAMES: Record<Diet, string> = { vegetarian: 'vegetarian', eggetarian: 'eggetarian', vegan: 'vegan', jain: 'Jain' }
const capitalise = (s: string) => s[0].toUpperCase() + s.slice(1)
const DIET_TEXT: Record<DietValue, (name: string) => string> = {
  yes: (name) => capitalise(name),
  no: (name) => `Not ${name}`,
  unknown: (name) => `Not known to be ${name}`,
}

/** Diet compatibility as read from the label (catalog-ingestion, diet rules). */
function DietBadges({ diets }: { diets: Record<Diet, DietValue> }) {
  return (
    <ul className="diet-badges" aria-label="Diet, from the label">
      {(Object.keys(DIET_NAMES) as Diet[]).map((d) => (
        <li key={d} className={`badge badge-diet badge-diet-${diets[d]}`}>
          {DIET_TEXT[diets[d]](DIET_NAMES[d])}
        </li>
      ))}
    </ul>
  )
}

const MARK_TEXT: Record<DietMark, string> = {
  vegetarian: 'Vegetarian mark on pack',
  'non-vegetarian': 'Non-vegetarian mark on pack',
  vegan: 'Vegan mark on pack',
}

/** Diet marks the manufacturer printed (product-catalog, "Diet marks on the pack"), shown as the pack's claim. */
function PackMarks({ marks }: { marks: DietMark[] }) {
  return (
    <ul className="pack-marks" aria-label="Marks on the pack">
      {marks.map((m) => (
        <li key={m} className={`pack-mark pack-mark-${m}`}>
          <span className="pack-dot" aria-hidden="true" />
          {MARK_TEXT[m]}
        </li>
      ))}
    </ul>
  )
}

function FitStatement({ fit }: { fit: Fit }) {
  if (fit.eligible) {
    return (
      <p className="fit fit-yes">
        <strong>Fits your preferences.</strong> Nothing on its label breaks your rules.
      </p>
    )
  }
  return (
    <section className="fit fit-no" aria-labelledby="fit-heading">
      <h2 id="fit-heading">Doesn't fit your preferences</h2>
      <ul>
        {fit.brokenRules.map((r, i) => (
          <li key={i}>{r.text}</li>
        ))}
      </ul>
      <a href="#/preferences">Review your preferences</a>
    </section>
  )
}

/** "May contain" names, leaving out a group when one of its members is listed (peanuts, not also "nuts and peanuts"). */
function traceNames(traces: TermId[], vocabulary: Vocabulary): string[] {
  return traces
    .filter((id) => {
      const term = vocabulary.terms.get(id)
      if (term?.kind !== 'group') return true
      return !traces.some((other) => other !== id && (vocabulary.groupsOf.get(other) ?? []).includes(id))
    })
    .map((id) => (vocabulary.terms.get(id)?.name ?? id).toLowerCase())
}

function Traces({ product, vocabulary }: { product: ProductView; vocabulary: Vocabulary }) {
  const names = traceNames(product.traces ?? [], vocabulary)
  if (names.length === 0) return null
  return (
    <p className="traces">
      <strong>May contain:</strong> {names.join(', ')}
    </p>
  )
}

/** product-browsing, "Better choices on product detail". */
function BetterChoices({ id, category, query }: { id: string; category: string; query: string }) {
  const profile = useProfile()
  const { state, retry, enabled } = useAlternatives(id)
  if (!enabled || !profile.hasPreferences) return null
  return (
    <section aria-labelledby="better-heading" className="better-choices">
      <h2 id="better-heading">Better choices</h2>
      {state.status === 'loading' && <p role="status">Looking for better choices…</p>}
      {state.status === 'error' && <LoadError onRetry={retry} />}
      {state.status === 'ready' &&
        (state.data === null || state.data.items.length === 0 ? (
          <p className="section-note">No better choices in {category.toLowerCase()} for your preferences.</p>
        ) : (
          <>
            <p className="section-note">In {category.toLowerCase()}, compared with this product for your preferences.</p>
            <ol className="better-list">
              {state.data.items.map((p) => (
                <li key={p.id}>
                  <a className="card" href={productHref(p.id, query)}>
                    <span className="card-brand">{p.brand}</span>
                    <span className="card-name">{p.name}</span>
                    <span className="card-reasons">
                      {p.recommendation?.reasons.map((r, i) => (
                        <span key={i} className={`reason reason-${r.kind}`}>
                          {r.text}
                        </span>
                      ))}
                    </span>
                  </a>
                </li>
              ))}
            </ol>
          </>
        ))}
    </section>
  )
}

/** Every part known: recognised, or a compound whose parts are all known (mirrors `known` in backend/app/ingest/derive.py). */
function isKnown(e: IngredientEntry): boolean {
  return (e.id !== null || e.contains.length > 0) && e.contains.every(isKnown)
}

function IngredientList({ entries, include, vocabulary }: { entries: IngredientEntry[]; include: string[]; vocabulary: Vocabulary }) {
  return (
    <ol className="ingredients">
      {entries.map((e, i) => {
        const matched = include.some((t) => entryMatchesTerm(e.id, t, vocabulary))
        return (
          <li key={i}>
            {e.id === null && !isKnown(e) ? (
              <span className="ingredient-unrecognised">
                {e.text} <span className="badge badge-warn">not recognised</span>
              </span>
            ) : matched ? (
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
