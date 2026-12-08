import { describe, expect, it } from 'vitest'
import { addTerm, clearAll, EMPTY_FILTERS, hasFilters, removeTerm, setBound, setShelf } from './filters'
import type { FilterState } from './types'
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

describe('shelf and nutrient thresholds', () => {
  const full: FilterState = {
    include: ['oats'],
    exclude: [],
    order: 'recommended',
    shelf: 'oats',
    nutrients: { protein_min: 10 },
  }

  it('clear-all removes the shelf and thresholds but keeps the order', () => {
    expect(clearAll(full)).toEqual({ include: [], exclude: [], order: 'recommended' })
  })

  it('counts a shelf or a threshold as a filter', () => {
    expect(hasFilters({ include: [], exclude: [], shelf: 'oats' })).toBe(true)
    expect(hasFilters({ include: [], exclude: [], nutrients: { sodium_max: 120 } })).toBe(true)
    expect(hasFilters({ include: [], exclude: [], completeOnly: true })).toBe(false)
  })

  it('sets and removes a threshold, dropping the empty set', () => {
    const one = setBound(full, 'sodium_max', 120)
    expect(one.nutrients).toEqual({ protein_min: 10, sodium_max: 120 })
    const none = setBound(setBound(one, 'sodium_max', undefined), 'protein_min', undefined)
    expect(none).not.toHaveProperty('nutrients')
    expect(setShelf(full, undefined)).not.toHaveProperty('shelf')
  })
})
