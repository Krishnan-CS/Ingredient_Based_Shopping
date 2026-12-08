import { filterProducts } from '../domain/match'
import type { CatalogService } from './CatalogService'
import { loadCatalog, type LoadedCatalog } from './loadCatalog'
import type { ProductSource } from './ProductSource'

/**
 * A catalog service that validates, indexes and filters a bundled source in the browser.
 * Used by tests and as the reference the API is checked against. Invalid records are dropped and
 * logged, never shown.
 */
export function localService(source: ProductSource): CatalogService {
  let loaded: Promise<LoadedCatalog> | null = null
  const catalog = () => {
    loaded ??= loadCatalog(source).then((c) => {
      if (c.errors.length) console.warn(`Catalog "${source.id}": dropped ${c.errors.length} invalid record(s)`, c.errors)
      return c
    })
    return loaded
  }
  return {
    id: source.id,
    async loadVocabulary() {
      const { vocabulary, counts } = await catalog()
      return { vocabulary, counts }
    },
    async searchProducts(filters, { limit, offset }) {
      const { products } = await catalog()
      const matches = filterProducts(products, filters)
      const next = offset + limit
      return { items: matches.slice(offset, next), total: matches.length, nextOffset: next < matches.length ? next : null }
    },
    async getProduct(id) {
      const { products } = await catalog()
      return products.find((p) => p.id === id) ?? null
    },
  }
}
