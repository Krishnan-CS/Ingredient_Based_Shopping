import type {
  FilterState,
  IndexedProduct,
  IngredientEntry,
  NutrientBound,
  NutrientBounds,
  Nutrition,
  Product,
  TermId,
  Vocabulary,
} from './types'

export type { NutrientBound, NutrientBounds } from './types'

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

export function shelfPredicate(shelf: string | undefined): Predicate {
  return (p) => shelf === undefined || (p.shelves ?? []).includes(shelf)
}

/** Every filter: ingredients, label status, shelf and nutrient thresholds (the API's SQL applies the same). */
export function filterProducts(products: IndexedProduct[], filters: FilterState): IndexedProduct[] {
  return applyPredicates(products, [
    ingredientPredicate(filters),
    shelfPredicate(filters.shelf),
    nutrientPredicate(filters.nutrients ?? {}),
  ])
}

/** Products that pass every other filter but leave out a bounded nutrient (the API's `leftOutNutrition`). */
export function countLeftOutForNutrition(products: IndexedProduct[], filters: FilterState): number {
  const bounds = filters.nutrients ?? {}
  return applyPredicates(products, [ingredientPredicate(filters), shelfPredicate(filters.shelf)]).filter((p) =>
    leftOutForNutrition(p.nutrition, bounds),
  ).length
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

/**
 * Nutrient thresholds (ingredient-search, "Nutrient thresholds"), per 100 g or 100 ml; sodium in mg, the rest
 * in g. The names are the API's query parameters and the URL's; mirrors NUTRIENT_BOUNDS in
 * backend/app/domain/match.py.
 */
export const NUTRIENT_BOUNDS = {
  protein_min: { key: 'proteinG', kind: 'min' },
  fibre_min: { key: 'fibreG', kind: 'min' },
  sugar_max: { key: 'totalSugarsG', kind: 'max' },
  added_sugar_max: { key: 'addedSugarsG', kind: 'max' },
  sodium_max: { key: 'sodiumMg', kind: 'max' },
  satfat_max: { key: 'satFatG', kind: 'max' },
} as const satisfies Record<NutrientBound, { key: keyof Nutrition; kind: 'min' | 'max' }>
type StatedNutrition = Partial<Record<keyof Nutrition, unknown>>

function boundEntries(bounds: NutrientBounds): [NutrientBound, number][] {
  return (Object.entries(bounds) as [NutrientBound, number | undefined][]).filter(
    (e): e is [NutrientBound, number] => e[1] !== undefined,
  )
}

function stated(nutrition: StatedNutrition, bound: NutrientBound): number | null {
  const value = nutrition[NUTRIENT_BOUNDS[bound].key]
  return typeof value === 'number' ? value : null
}

function meets(value: number, bound: NutrientBound, limit: number): boolean {
  return NUTRIENT_BOUNDS[bound].kind === 'min' ? value >= limit : value <= limit
}

/** Every bounded nutrient is stated and within its bound: an unstated nutrient never passes. */
export function passesNutrients(nutrition: StatedNutrition, bounds: NutrientBounds): boolean {
  return boundEntries(bounds).every(([bound, limit]) => {
    const value = stated(nutrition, bound)
    return value !== null && meets(value, bound, limit)
  })
}

/** Fails the bounds only because a bounded nutrient is not stated: every stated one is within its bound. */
export function leftOutForNutrition(nutrition: StatedNutrition, bounds: NutrientBounds): boolean {
  const entries = boundEntries(bounds)
  return (
    entries.some(([bound]) => stated(nutrition, bound) === null) &&
    entries.every(([bound, limit]) => {
      const value = stated(nutrition, bound)
      return value === null || meets(value, bound, limit)
    })
  )
}

export function nutrientPredicate(bounds: NutrientBounds): Predicate {
  return (p) => passesNutrients(p.nutrition, bounds)
}
