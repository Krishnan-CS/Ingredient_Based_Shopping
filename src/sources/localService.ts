import { countLeftOutForNutrition, filterProducts } from '../domain/match'
import { assignShelves, SHELVES } from '../domain/shelves'
import type { IndexedProduct } from '../domain/types'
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
      // The bundled sample has no OFF category tags: its shelves come from product names, as at API load.
      const products: IndexedProduct[] = c.products.map((p) => (p.shelves ? p : { ...p, shelves: assignShelves(p.name, []) }))
      return { ...c, products }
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
      return {
        items: matches.slice(offset, next),
        total: matches.length,
        nextOffset: next < matches.length ? next : null,
        ...(filters.nutrients && Object.keys(filters.nutrients).length
          ? { leftOutNutrition: countLeftOutForNutrition(products, filters) }
          : {}),
      }
    },
    async loadShelves() {
      const { products } = await catalog()
      return SHELVES.map((s) => {
        const on = products.filter((p) => p.shelves?.includes(s.id))
        return { id: s.id, name: s.label, products: on.length, complete: on.filter((p) => p.labelStatus === 'complete').length }
      })
    },
    async getProduct(id) {
      const { products } = await catalog()
      return products.find((p) => p.id === id) ?? null
    },
  }
}
