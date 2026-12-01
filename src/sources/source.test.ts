import { describe, expect, it } from 'vitest'
import { loadCatalog } from './loadCatalog'
import { filterProducts } from '../domain/match'
import type { ProductSource } from './ProductSource'
import { makeProduct, testVocabulary } from '../test/fixtures'

describe('ProductSource', () => {
  it('search works the same against any conforming source', async () => {
    const stub: ProductSource = {
      id: 'stub-retailer',
      load: async () => ({
        vocabulary: testVocabulary,
        products: [
          makeProduct('a', [{ text: 'Palmolein' }, { text: 'Gur' }], { offers: [{ source: 'stub-retailer', priceInr: 40 }] }),
          makeProduct('b', [{ text: 'Oats' }, { text: 'Sunflower oil' }]),
          makeProduct('broken', []),
        ],
      }),
    }
    const catalog = await loadCatalog(stub)
    expect(catalog.errors).toHaveLength(1)
    expect(filterProducts(catalog.products, { include: [], exclude: ['palm-oil'] }).map((p) => p.id)).toEqual(['b'])
    expect(filterProducts(catalog.products, { include: ['added-sugars'], exclude: [] }).map((p) => p.id)).toEqual(['a'])
  })
})
