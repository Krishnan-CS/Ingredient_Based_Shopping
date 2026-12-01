import { describe, expect, it } from 'vitest'
import { addTerm, clearAll, EMPTY_FILTERS, removeTerm } from './filters'
import { parseFilters, serializeFilters } from './urlState'
import { loadTestCatalog } from '../test/fixtures'

describe('filter list operations', () => {
  it('moves a term between lists', () => {
    const s = addTerm(addTerm(EMPTY_FILTERS, 'include', 'sugar'), 'exclude', 'sugar')
    expect(s).toEqual({ include: [], exclude: ['sugar'] })
  })

  it('ignores a duplicate term', () => {
    const s = addTerm(addTerm(EMPTY_FILTERS, 'exclude', 'palm-oil'), 'exclude', 'palm-oil')
    expect(s.exclude).toEqual(['palm-oil'])
  })

  it('removes one term', () => {
    const s = removeTerm({ include: [], exclude: ['palm-oil', 'sugar'] }, 'exclude', 'sugar')
    expect(s.exclude).toEqual(['palm-oil'])
  })

  it('clears all', () => {
    expect(clearAll()).toEqual({ include: [], exclude: [] })
  })
})

describe('URL state', () => {
  const { vocabulary } = loadTestCatalog()

  it('round-trips', () => {
    const filters = { include: ['oats'], exclude: ['added-sugars', 'palm-oil'] }
    const query = serializeFilters(filters)
    expect(query).toBe('in=oats&ex=added-sugars,palm-oil')
    expect(parseFilters(query, vocabulary)).toEqual(filters)
    expect(parseFilters(`?${query}`, vocabulary)).toEqual(filters)
  })

  it('serializes empty filters to an empty string', () => {
    expect(serializeFilters(EMPTY_FILTERS)).toBe('')
  })

  it('ignores unknown terms', () => {
    expect(parseFilters('ex=palm-oil,xyz&in=nope', vocabulary)).toEqual({ include: [], exclude: ['palm-oil'] })
  })

  it('resolves a term in both lists to exclude, and dedupes', () => {
    expect(parseFilters('in=sugar,oats,oats&ex=sugar', vocabulary)).toEqual({ include: ['oats'], exclude: ['sugar'] })
  })
})
