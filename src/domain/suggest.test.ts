import { describe, expect, it } from 'vitest'
import { suggest } from './suggest'
import { termCounts } from './match'
import { EMPTY_FILTERS } from './filters'
import { loadTestCatalog } from '../test/fixtures'

const { vocabulary, indexed } = loadTestCatalog()
const counts = termCounts(indexed)

describe('suggest', () => {
  it('suggests by synonym and shows the matched synonym', () => {
    const [first] = suggest(vocabulary, 'maid', EMPTY_FILTERS, counts)
    expect(first).toMatchObject({ id: 'refined-wheat-flour', name: 'Refined wheat flour', matchedSynonym: 'maida' })
  })

  it('suggests both an ingredient and a group, marked by kind', () => {
    const result = suggest(vocabulary, 'sug', EMPTY_FILTERS, counts)
    expect(result.map((s) => [s.id, s.kind])).toEqual(
      expect.arrayContaining([
        ['sugar', 'ingredient'],
        ['added-sugars', 'group'],
      ]),
    )
  })

  it('ranks a display-name prefix before a word prefix', () => {
    const result = suggest(vocabulary, 'sug', EMPTY_FILTERS, counts).map((s) => s.id)
    expect(result.indexOf('sugar')).toBeLessThan(result.indexOf('added-sugars'))
  })

  it('matches at the start of any word, ignoring case', () => {
    expect(suggest(vocabulary, 'WHEAT', EMPTY_FILTERS).map((s) => s.id)).toEqual(
      expect.arrayContaining(['refined-wheat-flour', 'whole-wheat-flour']),
    )
    expect(suggest(vocabulary, 'heat', EMPTY_FILTERS)).toEqual([])
  })

  it('shows the state of already-selected terms', () => {
    const [palm] = suggest(vocabulary, 'palm', { include: [], exclude: ['palm-oil'] }, counts)
    expect(palm).toMatchObject({ id: 'palm-oil', state: 'exclude' })
  })

  it('returns nothing for an unknown term or an empty query', () => {
    expect(suggest(vocabulary, 'unobtainium', EMPTY_FILTERS)).toEqual([])
    expect(suggest(vocabulary, '   ', EMPTY_FILTERS)).toEqual([])
  })

  it('returns each term once, at most the limit', () => {
    const result = suggest(vocabulary, 'o', EMPTY_FILTERS, counts, 3)
    expect(result.length).toBeLessThanOrEqual(3)
    expect(new Set(result.map((s) => s.id)).size).toBe(result.length)
  })
})
