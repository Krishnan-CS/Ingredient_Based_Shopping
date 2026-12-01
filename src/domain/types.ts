/**
 * Domain types. Nothing here depends on React or the browser, so the same
 * code can run in a future backend or retailer-import job.
 */

/** A slug shared by ingredients and groups, e.g. `palm-oil`, `added-sugars`. */
export type TermId = string

export type NetQuantityUnit = 'g' | 'ml' | 'pieces'

export interface NetQuantity {
  value: number
  unit: NetQuantityUnit
}

/** One entry of a label's ingredient list, as authored in the catalog JSON. */
export interface IngredientEntryInput {
  /** Text as printed on the label, e.g. "Refined Wheat Flour (Maida) 68%". */
  text: string
  /** Explicit canonical id, used when the label text is too verbose to look up. */
  id?: TermId
  /** Sub-ingredients, e.g. the parts of "Chocolate (sugar, cocoa butter, milk solids)". */
  contains?: IngredientEntryInput[]
}

/** An ingredient entry after validation: always resolved to a canonical ingredient. */
export interface IngredientEntry {
  text: string
  id: TermId
  contains: IngredientEntry[]
}

export type NutritionBasis = '100g' | '100ml'

/**
 * Nutrition facts per 100 g or 100 ml. Each key has one fixed unit (in its
 * name) so future range filters can compare values directly. Optional values
 * that the label does not state are absent or null, never 0.
 */
export interface Nutrition {
  basis: NutritionBasis
  energyKcal: number
  proteinG: number
  carbsG: number
  totalSugarsG: number
  fatG: number
  satFatG: number
  sodiumMg: number
  addedSugarsG?: number | null
  transFatG?: number | null
  fibreG?: number | null
  cholesterolMg?: number | null
}

export interface Offer {
  /** Where the offer comes from, e.g. "instamart" or "amazon". */
  source: string
  priceInr: number
  mrpInr?: number
  url?: string
  available?: boolean
  /** ISO 8601 timestamp. */
  updatedAt?: string
}

export interface Provenance {
  /** e.g. "openfoodfacts" */
  source: string
  url: string
  /** ISO 8601 date the record was fetched. */
  fetchedAt: string
}

export interface Product {
  id: string
  name: string
  brand: string
  category: string
  netQuantity: NetQuantity
  /** Barcode (EAN/GTIN). Used to join retailer offers to label data. */
  gtin?: string
  provenance?: Provenance
  ingredients: IngredientEntry[]
  nutrition: Nutrition
  offers: Offer[]
  notes?: string
}

/** A product with its precomputed composition, ready for filtering. */
export interface IndexedProduct extends Product {
  /** Every ingredient id (including nested sub-ingredients) plus every group they belong to. */
  composition: ReadonlySet<TermId>
}

export type TermKind = 'ingredient' | 'group'

export interface Term {
  id: TermId
  name: string
  kind: TermKind
  synonyms: string[]
  /** Group members (ingredient ids). Empty for ingredients. */
  members: TermId[]
  /** Why a group contains what it does. */
  rationale?: string
}

export interface Vocabulary {
  terms: ReadonlyMap<TermId, Term>
  /** Normalized ingredient name or synonym → ingredient id (groups excluded). */
  ingredientLookup: ReadonlyMap<string, TermId>
  /** Ingredient id → ids of the groups it belongs to. */
  groupsOf: ReadonlyMap<TermId, TermId[]>
}

export interface CatalogError {
  /** Product the error is about, when there is one. */
  productId?: string
  message: string
}

export interface FilterState {
  include: TermId[]
  exclude: TermId[]
}

export type FilterList = keyof FilterState
