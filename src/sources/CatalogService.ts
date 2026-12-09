import type { FilterState, IndexedProduct, NutrientBounds, ShelfId, TermId, Vocabulary } from '../domain/types'

export interface CatalogVocabulary {
  vocabulary: Vocabulary
  /** How many catalog products contain each term; used to rank suggestions. */
  counts: ReadonlyMap<TermId, number>
}

/** One reason a product was recommended; `text` is ready to show, the other fields let it be checked. */
export interface Reason {
  kind: 'diet' | 'avoid' | 'prefer' | 'limit' | 'goal-met' | 'goal-missed'
  text: string
  termId?: string
  goal?: string
  value?: number
  /** For a better choice: the viewed product's value. */
  otherValue?: number
  unit?: string
  basis?: '100g' | '100ml'
}

export interface Recommendation {
  score: number
  reasons: Reason[]
}

/** A hard rule of the profile that a product breaks. */
export interface BrokenRule {
  kind: 'label' | 'diet' | 'avoid-ingredient' | 'avoid-text' | 'avoid-allergen' | 'avoid-trace'
  text: string
  termId?: string
}

export interface Fit {
  eligible: boolean
  brokenRules: BrokenRule[]
}

/** A product in a list; in recommended order and among better choices it carries its score and reasons. */
export interface ResultItem extends IndexedProduct {
  recommendation?: Recommendation
}

/** A product's detail; `fit` is present when a profile with preferences was sent. */
export interface ProductView extends IndexedProduct {
  fit?: Fit
}

export interface ProductPage {
  items: ResultItem[]
  /** Number of matching products across all pages (in recommended order: the eligible ones). */
  total: number
  nextOffset: number | null
  /** Recommended order only: matching products left out by the profile's hard rules. */
  leftOut?: number
  /**
   * With nutrient thresholds: products that pass every other filter but whose labels do not state a filtered
   * nutrient (in recommended order, among eligible products only).
   */
  leftOutNutrition?: number
}

/** A shop-by shelf with its counts (catalog-api, "Shelves endpoint"). */
export interface ShelfSummary {
  id: string
  name: string
  products: number
  /** Of those, products with a complete label. */
  complete: number
}

export interface Alternatives {
  /** At most five, best first. */
  items: ResultItem[]
  viewedEligible: boolean
}

/** An Ask interpretation with names resolved to term ids (ask, "Request interpreted into filters"). */
export interface AskFilters {
  shelf: ShelfId | null
  include: TermId[]
  avoid: TermId[]
  prefer: TermId[]
  limit: TermId[]
  nutrients: NutrientBounds
  diet: 'vegetarian' | 'eggetarian' | 'vegan' | 'jain' | null
  fewerAdditives: boolean
}

export interface AskResults {
  page: ProductPage
  /** In recommended order, with reasons; otherwise by name. */
  recommended: boolean
  /** The saved diet or avoided ingredients were applied as hard rules. */
  savedPreferencesApplied: boolean
}

export interface AskAnswer extends AskResults {
  interpretation: AskFilters
  /** Parts of the request no filter could express, and ingredient names not in the vocabulary. */
  notUnderstood: string[]
}

export interface AskStatus {
  enabled: boolean
  model: string | null
}

export interface PageRequest {
  limit: number
  offset: number
}

/**
 * What the UI needs from a catalog. The running app uses the catalog API (`apiService`); tests use
 * the bundled sample through the in-browser engine (`localService`). Search and browsing behave the
 * same with either.
 */
export interface CatalogService {
  id: string
  loadVocabulary(signal?: AbortSignal): Promise<CatalogVocabulary>
  searchProducts(filters: FilterState, page: PageRequest, signal?: AbortSignal): Promise<ProductPage>
  /** The shelves in curated order, with product counts. */
  loadShelves(signal?: AbortSignal): Promise<ShelfSummary[]>
  /** null when there is no product with this id. With a profile token, the product carries its `fit`. */
  getProduct(id: string, signal?: AbortSignal, token?: string | null): Promise<ProductView | null>
  /**
   * Recommendations, when the service offers them (the API does; the bundled sample does not).
   * Calls with a token reject with ProfileLostError when the server no longer accepts it.
   */
  recommend?(filters: FilterState, page: PageRequest, token: string, signal?: AbortSignal): Promise<ProductPage>
  alternatives?(id: string, token: string, signal?: AbortSignal): Promise<Alternatives>
  /**
   * AI search, when the service offers it (the API does). `ask` interprets a request with the model; a 503 with
   * code "ask-unavailable" means AI search is off. `askResults` re-runs an edited interpretation without the model.
   */
  askStatus?(signal?: AbortSignal): Promise<AskStatus>
  ask?(query: string, token: string | null, signal?: AbortSignal): Promise<AskAnswer>
  askResults?(interpretation: AskFilters, page: PageRequest, token: string | null, signal?: AbortSignal): Promise<AskResults>
}
