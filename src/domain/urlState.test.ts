import { describe, expect, it } from 'vitest'
import { parseFilters, serializeFilters } from './urlState'
import { buildVocabulary } from './vocabulary'

const { vocabulary } = buildVocabulary({
  ingredients: [
    { id: 'oats', name: 'Oats' },
    { id: 'palm-oil', name: 'Palm oil' },
  ],
  groups: [],
})

describe('URL state', () => {
  it('reads and writes "Only fully recognised labels" as complete=1', () => {
    const filters = parseFilters('in=oats&ex=palm-oil&complete=1', vocabulary)
    expect(filters).toEqual({ include: ['oats'], exclude: ['palm-oil'], completeOnly: true })
    expect(serializeFilters(filters)).toBe('in=oats&ex=palm-oil&complete=1')
  })

  it('leaves the option off by default and for any other value', () => {
    expect(parseFilters('ex=palm-oil', vocabulary).completeOnly).toBeUndefined()
    expect(parseFilters('ex=palm-oil&complete=yes', vocabulary).completeOnly).toBeUndefined()
    expect(serializeFilters({ include: [], exclude: ['palm-oil'], completeOnly: false })).toBe('ex=palm-oil')
  })

  it('reads and writes the recommended order as order=rec', () => {
    const state = parseFilters('ex=palm-oil&order=rec', vocabulary)
    expect(state).toEqual({ include: [], exclude: ['palm-oil'], order: 'recommended' })
    expect(serializeFilters(state)).toBe('ex=palm-oil&order=rec')
    expect(parseFilters('order=price', vocabulary).order).toBeUndefined()
  })

  it('keeps the option on its own', () => {
    expect(serializeFilters({ include: [], exclude: [], completeOnly: true })).toBe('complete=1')
  })
})

describe('URL state: shelf and nutrient thresholds', () => {
  it('round-trips a shelf and thresholds, with the API parameter names', () => {
    const query = 'ex=palm-oil&shelf=muesli-granola&protein_min=10&sodium_max=120&satfat_max=1.5'
    const filters = parseFilters(query, vocabulary)
    expect(filters).toEqual({
      include: [],
      exclude: ['palm-oil'],
      shelf: 'muesli-granola',
      nutrients: { protein_min: 10, sodium_max: 120, satfat_max: 1.5 },
    })
    expect(serializeFilters(filters)).toBe(query)
  })

  it('ignores an unknown shelf and invalid thresholds', () => {
    const filters = parseFilters('shelf=nope&protein_min=-1&fibre_min=lots&sugar_max=&sodium_max=0', vocabulary)
    expect(filters).toEqual({ include: [], exclude: [], nutrients: { sodium_max: 0 } })
  })
})
