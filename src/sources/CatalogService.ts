import type { FilterState, IndexedProduct, TermId, Vocabulary } from '../domain/types'

export interface CatalogVocabulary {
  vocabulary: Vocabulary
  /** How many catalog products contain each term; used to rank suggestions. */
  counts: ReadonlyMap<TermId, number>
}

export interface ProductPage {
  items: IndexedProduct[]
  /** Number of matching products across all pages. */
  total: number
  nextOffset: number | null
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
  /** null when there is no product with this id. */
  getProduct(id: string, signal?: AbortSignal): Promise<IndexedProduct | null>
}
