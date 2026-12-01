import { describe, expect, it } from 'vitest'
import { compositionOf, entryMatchesTerm, filterProducts, termCounts } from './match'
import { loadTestCatalog } from '../test/fixtures'
import type { FilterState } from './types'

const { indexed, vocabulary, products } = loadTestCatalog()
const ids = (filters: FilterState) => filterProducts(indexed, filters).map((p) => p.id)

describe('composition', () => {
  it('includes nested sub-ingredients', () => {
    const choc = products.find((p) => p.id === 'choc-cookie')!
    const comp = compositionOf(choc, vocabulary)
    for (const id of ['chocolate', 'sugar', 'cocoa-butter', 'milk-solids']) expect(comp.has(id)).toBe(true)
  })

  it('includes groups of its ingredients (jaggery → added sugars)', () => {
    const bar = products.find((p) => p.id === 'oat-almond-bar')!
    expect(compositionOf(bar, vocabulary).has('added-sugars')).toBe(true)
  })
})

describe('include and exclude filtering', () => {
  it('returns every product with no filters', () => {
    expect(ids({ include: [], exclude: [] })).toHaveLength(indexed.length)
  })

  it('include requires all terms', () => {
    expect(ids({ include: ['oats', 'almonds'], exclude: [] })).toEqual(['oat-almond-bar'])
  })

  it('exclude removes products containing any term', () => {
    const result = ids({ include: [], exclude: ['palm-oil', 'refined-wheat-flour'] })
    expect(result).not.toContain('maida-biscuit')
    expect(result).toHaveLength(indexed.length - 1)
  })

  it('combines include and exclude with groups', () => {
    expect(ids({ include: ['millets'], exclude: ['added-sugars'] })).toEqual(['ragi-savoury'])
  })

  it('excludes a product whose sub-ingredient matches', () => {
    expect(ids({ include: [], exclude: ['milk-solids'] })).not.toContain('choc-cookie')
  })

  it('excludes a product that lists a synonym ("Maida")', () => {
    expect(ids({ include: [], exclude: ['refined-wheat-flour'] })).not.toContain('maida-biscuit')
  })

  it('returns nothing when no product matches', () => {
    expect(ids({ include: ['almonds'], exclude: ['added-sugars'] })).toEqual([])
  })
})

describe('helpers', () => {
  it('matches entries against groups', () => {
    expect(entryMatchesTerm('jaggery', 'added-sugars', vocabulary)).toBe(true)
    expect(entryMatchesTerm('oats', 'oats', vocabulary)).toBe(true)
    expect(entryMatchesTerm('oats', 'added-sugars', vocabulary)).toBe(false)
  })

  it('counts products per term', () => {
    expect(termCounts(indexed).get('oats')).toBe(2)
  })
})
