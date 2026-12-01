import { describe, expect, it } from 'vitest'
import { validateCatalog } from './catalog'
import { baseNutrition, makeProduct, testVocabulary } from '../test/fixtures'

const validate = (products: unknown[]) => validateCatalog({ vocabulary: testVocabulary, products })

describe('validateCatalog', () => {
  it('accepts a valid product and keeps the label text', () => {
    const { products, errors } = validate([makeProduct('p1', [{ text: 'Refined Wheat Flour (Maida)', id: 'refined-wheat-flour' }])])
    expect(errors).toEqual([])
    expect(products[0].ingredients[0]).toEqual({ text: 'Refined Wheat Flour (Maida)', id: 'refined-wheat-flour', contains: [] })
  })

  it('rejects a product with an empty ingredient list, naming it', () => {
    const { products, errors } = validate([makeProduct('empty', [])])
    expect(products).toEqual([])
    expect(errors[0].productId).toBe('empty')
    expect(errors[0].message).toContain('empty')
  })

  it('rejects a duplicate product id', () => {
    const { products, errors } = validate([makeProduct('dup', [{ text: 'Oats' }]), makeProduct('dup', [{ text: 'Oats' }])])
    expect(products).toHaveLength(1)
    expect(errors).toEqual([expect.objectContaining({ message: expect.stringContaining('"dup"') })])
  })

  it('reports unresolved ingredient text with the product id', () => {
    const { products, errors } = validate([makeProduct('p2', [{ text: 'Oats' }, { text: 'Unobtainium' }])])
    expect(products).toEqual([])
    expect(errors[0].message).toContain('p2')
    expect(errors[0].message).toContain('Unobtainium')
  })

  it('resolves a compound entry by its head when it has sub-ingredients', () => {
    const { products, errors } = validate([makeProduct('c1', [{ text: 'Chocolate (25%) [sugar, cocoa butter]', contains: [{ text: 'sugar' }, { text: 'cocoa butter' }] }])])
    expect(errors).toEqual([])
    expect(products[0].ingredients[0].id).toBe('chocolate')
  })

  it('reports an unresolved nested sub-ingredient', () => {
    const { errors } = validate([makeProduct('p3', [{ text: 'Chocolate', contains: [{ text: 'mystery' }] }])])
    expect(errors[0].message).toContain('mystery')
  })

  it('rejects an explicit id that is a group, not an ingredient', () => {
    const { errors } = validate([makeProduct('p4', [{ text: 'Sweeteners', id: 'added-sugars' }])])
    expect(errors).toHaveLength(1)
  })

  it('rejects a missing required nutrient, naming it', () => {
    const { sodiumMg: _omit, ...noSodium } = baseNutrition
    void _omit
    const { errors } = validate([makeProduct('salty', [{ text: 'Oats' }], { nutrition: noSodium })])
    expect(errors[0].productId).toBe('salty')
    expect(errors[0].message).toContain('sodiumMg')
  })

  it('keeps an unknown optional nutrient as unknown, not 0', () => {
    const { products } = validate([makeProduct('p5', [{ text: 'Oats' }], { nutrition: { ...baseNutrition, fibreG: null } })])
    expect(products[0].nutrition.fibreG).toBeNull()
    expect(products[0].nutrition.fibreG).not.toBe(0)
    const { products: absent } = validate([makeProduct('p6', [{ text: 'Oats' }])])
    expect(absent[0].nutrition.fibreG).toBeUndefined()
  })

  it('accepts a product with no offers', () => {
    const { products, errors } = validate([makeProduct('p7', [{ text: 'Oats' }], { offers: undefined })])
    expect(errors).toEqual([])
    expect(products[0].offers).toEqual([])
  })

  it('keeps gtin and provenance', () => {
    const provenance = { source: 'openfoodfacts', url: 'https://world.openfoodfacts.org/product/8901719134845', fetchedAt: '2026-12-01' }
    const { products } = validate([makeProduct('p8', [{ text: 'Oats' }], { gtin: '8901719134845', provenance })])
    expect(products[0].gtin).toBe('8901719134845')
    expect(products[0].provenance).toEqual(provenance)
  })

  it('drops only the invalid product and keeps the rest', () => {
    const { products, errors } = validate([makeProduct('good', [{ text: 'Oats' }]), makeProduct('bad', [])])
    expect(products.map((p) => p.id)).toEqual(['good'])
    expect(errors).toHaveLength(1)
  })
})
