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

/**
 * An ingredient entry after validation. `id` is the canonical ingredient, or null when the entry was not
 * recognised (possible in the India catalog; every entry of the bundled sample is recognised).
 */
export interface IngredientEntry {
  text: string
  id: TermId | null
  contains: IngredientEntry[]
}

/** complete: every entry recognised; partial: some entry not recognised; missing: no ingredient list. */
export type LabelStatus = 'complete' | 'partial' | 'missing'

export type DietValue = 'yes' | 'no' | 'unknown'
export type Diet = 'vegetarian' | 'eggetarian' | 'vegan' | 'jain'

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
  /** "Unknown brand" when the source gives none. */
  brand: string
  /** "Other" when the source category maps to none of ours. */
  category: string
  /** Absent when the source's quantity could not be read. */
  netQuantity?: NetQuantity
  /** Barcode (EAN/GTIN). Used to join retailer offers to label data. */
  gtin?: string
  provenance?: Provenance
  ingredients: IngredientEntry[]
  nutrition: Nutrition
  offers: Offer[]
  notes?: string
  labelStatus: LabelStatus
  /** All seven core nutrients are known. */
  nutritionComplete?: boolean
  /** Declared allergens, as vocabulary terms (with their groups). */
  allergens?: TermId[]
  /** "May contain", as vocabulary terms (with their groups). Never part of the composition. */
  traces?: TermId[]
  diets?: Record<Diet, DietValue>
  /** NOVA processing group 1–4, absent when unknown. */
  novaGroup?: number
  /** Shop-by shelf ids (src/data/curation/shelves.json), in shelf order. */
  shelves?: ShelfId[]
  /** Diet marks printed on the pack (FSSAI green or brown dot, or a vegan mark). */
  dietMarks?: DietMark[]
}

/** A shop-by shelf id, e.g. `protein-bars`. */
export type ShelfId = string

export type DietMark = 'vegetarian' | 'non-vegetarian' | 'vegan'

/**
 * A nutrient threshold, named as in the API and the URL: a minimum for protein and fibre, a maximum for
 * the rest. Per 100 g or 100 ml; sodium in mg, the rest in g.
 */
export type NutrientBound = 'protein_min' | 'fibre_min' | 'sugar_max' | 'added_sugar_max' | 'sodium_max' | 'satfat_max'
export type NutrientBounds = Partial<Record<NutrientBound, number>>

/** A product with its precomputed composition, ready for filtering. */
export interface IndexedProduct extends Product {
  /** Every recognised ingredient id (including nested sub-ingredients) plus every group they belong to. */
  composition: ReadonlySet<TermId>
  /**
   * Terms whose name or synonym appears as a whole word in the text of unrecognised entries. A safety net
   * for exclusions only (computed by the backend at load time; empty for the bundled sample).
   */
  textHits: ReadonlySet<TermId>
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
  /** "Only fully recognised labels": hide partial and missing labels. Off when absent. */
  completeOnly?: boolean
  /** Only products on this shelf. */
  shelf?: ShelfId
  /** Nutrient thresholds; a product must state each bounded nutrient and meet every bound. */
  nutrients?: NutrientBounds
  /** "Recommended for you" order (needs preferences); name order when absent. Not a filter: it never hides a product. */
  order?: 'recommended'
}

export type FilterList = 'include' | 'exclude'
