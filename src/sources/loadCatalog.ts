import { validateCatalog } from '../domain/catalog'
import { indexProducts, termCounts } from '../domain/match'
import type { CatalogError, IndexedProduct, TermId, Vocabulary } from '../domain/types'
import type { ProductSource } from './ProductSource'

export interface LoadedCatalog {
  products: IndexedProduct[]
  vocabulary: Vocabulary
  counts: Map<TermId, number>
  errors: CatalogError[]
}

/** Load, validate and index a source. Invalid records are dropped and reported, never thrown. */
export async function loadCatalog(source: ProductSource): Promise<LoadedCatalog> {
  const { products, vocabulary, errors } = validateCatalog(await source.load())
  const indexed = indexProducts(products, vocabulary)
  return { products: indexed, vocabulary, counts: termCounts(indexed), errors }
}
