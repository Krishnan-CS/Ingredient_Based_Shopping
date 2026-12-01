import { describe, expect, it } from 'vitest'
import { validateCatalog } from '../domain/catalog'
import { buildVocabulary } from '../domain/vocabulary'
import { filterProducts, indexProducts } from '../domain/match'
import products from './products.json'
import vocabulary from './vocabulary.json'

const { products: valid, errors, vocabulary: vocab } = validateCatalog({ vocabulary, products })
const indexed = indexProducts(valid, vocab)

describe('bundled vocabulary', () => {
  it('builds without errors', () => {
    expect(buildVocabulary(vocabulary).errors).toEqual([])
  })

  it('resolves common Indian label names', () => {
    const { vocabulary: v } = buildVocabulary(vocabulary)
    const resolve = (s: string) => v.ingredientLookup.get(s)
    expect(resolve('maida')).toBe('refined-wheat-flour')
    expect(resolve('atta')).toBe('whole-wheat-flour')
    expect(resolve('palmolein')).toBe('palm-oil')
    expect(resolve('gur')).toBe('jaggery')
  })
})

describe('bundled sample catalog', () => {
  it('passes validation with no errors', () => {
    expect(errors.map((e) => e.message)).toEqual([])
  })

  it('has 25 to 40 products across at least five categories', () => {
    expect(valid.length).toBeGreaterThanOrEqual(25)
    expect(valid.length).toBeLessThanOrEqual(40)
    expect(new Set(valid.map((p) => p.category)).size).toBeGreaterThanOrEqual(5)
  })

  it('has a barcode and Open Food Facts provenance on every product', () => {
    for (const p of valid) {
      expect(p.gtin, p.id).toMatch(/^\d{8,14}$/)
      expect(p.provenance?.source, p.id).toBe('openfoodfacts')
      expect(p.provenance?.url, p.id).toBe(`https://world.openfoodfacts.org/product/${p.gtin}`)
    }
  })

  it('includes a per-100 ml beverage and a product with unknown fibre', () => {
    expect(valid.some((p) => p.nutrition.basis === '100ml')).toBe(true)
    expect(valid.some((p) => p.nutrition.fibreG === undefined || p.nutrition.fibreG === null)).toBe(true)
  })

  it.each(['palm-oil', 'added-sugars', 'refined-wheat-flour', 'milk-and-dairy'])('excluding %s keeps some products and filters some out', (term) => {
    const kept = filterProducts(indexed, { include: [], exclude: [term] }).length
    expect(kept).toBeGreaterThan(0)
    expect(kept).toBeLessThan(indexed.length)
  })

  it('including millets matches at least one product', () => {
    expect(filterProducts(indexed, { include: ['millets'], exclude: [] }).length).toBeGreaterThan(0)
  })
})
