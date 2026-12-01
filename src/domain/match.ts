import type { FilterState, IndexedProduct, IngredientEntry, Product, TermId, Vocabulary } from './types'

/** A filter over indexed products. Later changes (e.g. nutrient limits) add more predicates. */
export type Predicate = (p: IndexedProduct) => boolean

/** Every ingredient id in the entries, including nested sub-ingredients. */
function collectIds(entries: IngredientEntry[], into: Set<TermId>): void {
  for (const e of entries) {
    into.add(e.id)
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
  return products.map((p) => ({ ...p, composition: compositionOf(p, vocabulary) }))
}

/** Contains every included term and none of the excluded terms. */
export function ingredientPredicate(filters: FilterState): Predicate {
  return (p) => filters.include.every((t) => p.composition.has(t)) && !filters.exclude.some((t) => p.composition.has(t))
}

export function applyPredicates(products: IndexedProduct[], predicates: Predicate[]): IndexedProduct[] {
  return products.filter((p) => predicates.every((pred) => pred(p)))
}

export function filterProducts(products: IndexedProduct[], filters: FilterState): IndexedProduct[] {
  return applyPredicates(products, [ingredientPredicate(filters)])
}

/** Whether an ingredient entry is the term itself or a member of the term (when it is a group). */
export function entryMatchesTerm(entryId: TermId, termId: TermId, vocabulary: Vocabulary): boolean {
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
