import type { FilterState, IndexedProduct, IngredientEntry, Product, TermId, Vocabulary } from './types'

/** A filter over indexed products. Later changes (e.g. nutrient limits) add more predicates. */
export type Predicate = (p: IndexedProduct) => boolean

/** Every ingredient id in the entries, including nested sub-ingredients. */
function collectIds(entries: IngredientEntry[], into: Set<TermId>): void {
  for (const e of entries) {
    if (e.id !== null) into.add(e.id)
    collectIds(e.contains, into)
  }
}

export function compositionOf(product: Product, vocabulary: Vocabulary): Set<TermId> {
  const composition = new Set<TermId>()
  collectIds(product.ingredients, composition)
  for (const id of [...composition]) {
    for (const group of vocabulary.groupsOf.get(id) ?? []) composition.add(group)
  }
  return composition
}

export function indexProducts(products: Product[], vocabulary: Vocabulary): IndexedProduct[] {
  return products.map((p) => ({ ...p, composition: compositionOf(p, vocabulary), textHits: new Set<TermId>() }))
}

/**
 * Contains every included term and none of the excluded terms, judged on recognised ingredients only
 * (ingredient-search, "Include and exclude filtering"). The same rule as the API's SQL filter:
 * - a label with no ingredient list never passes a non-empty filter;
 * - an excluded term found in the text of unrecognised entries (`textHits`) fails the product;
 * - `completeOnly` keeps only fully recognised labels.
 */
export function ingredientPredicate(filters: FilterState): Predicate {
  const filtering = filters.include.length > 0 || filters.exclude.length > 0
  return (p) =>
    (!filtering || p.labelStatus !== 'missing') &&
    filters.include.every((t) => p.composition.has(t)) &&
    !filters.exclude.some((t) => p.composition.has(t) || p.textHits.has(t)) &&
    (!filters.completeOnly || p.labelStatus === 'complete')
}

export function applyPredicates(products: IndexedProduct[], predicates: Predicate[]): IndexedProduct[] {
  return products.filter((p) => predicates.every((pred) => pred(p)))
}

export function filterProducts(products: IndexedProduct[], filters: FilterState): IndexedProduct[] {
  return applyPredicates(products, [ingredientPredicate(filters)])
}

/** Whether an ingredient entry is the term itself or a member of the term (when it is a group). */
export function entryMatchesTerm(entryId: TermId | null, termId: TermId, vocabulary: Vocabulary): boolean {
  if (entryId === null) return false
  return entryId === termId || (vocabulary.groupsOf.get(entryId) ?? []).includes(termId)
}

/** How many products contain each term. Used to rank suggestions. */
export function termCounts(products: IndexedProduct[]): Map<TermId, number> {
  const counts = new Map<TermId, number>()
  for (const p of products) {
    for (const t of p.composition) counts.set(t, (counts.get(t) ?? 0) + 1)
  }
  return counts
}
