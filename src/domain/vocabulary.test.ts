import { describe, expect, it } from 'vitest'
import { normalize, normalizeLabelText } from './normalize'
import { buildVocabulary, resolveIngredient } from './vocabulary'
import { testVocabulary } from '../test/fixtures'

describe('normalize', () => {
  it('ignores case, surrounding whitespace, and punctuation', () => {
    expect(normalize('  PALM OIL ')).toBe('palm oil')
    expect(normalize('Palm-Oil')).toBe('palm oil')
    expect(normalize('palm oil')).toBe('palm oil')
    expect(normalize('Salt, iodised.')).toBe('salt iodised')
  })

  it('strips diacritics', () => {
    expect(normalize('Crème Fraîche')).toBe('creme fraiche')
  })

  it('drops percentages from label text', () => {
    expect(normalizeLabelText('Refined Wheat Flour 68%')).toBe('refined wheat flour')
    expect(normalizeLabelText('Oats (40.5 %)')).toBe('oats')
  })
})

describe('buildVocabulary', () => {
  const { vocabulary, errors } = buildVocabulary(testVocabulary)

  it('builds the test vocabulary without errors', () => {
    expect(errors).toEqual([])
  })

  it('resolves synonyms to the canonical ingredient', () => {
    expect(resolveIngredient(vocabulary, 'Maida')).toBe('refined-wheat-flour')
    expect(resolveIngredient(vocabulary, '  PALM OIL ')).toBe('palm-oil')
    expect(resolveIngredient(vocabulary, 'Palm-Oil')).toBe('palm-oil')
  })

  it('does not resolve group names as ingredients', () => {
    expect(resolveIngredient(vocabulary, 'Added sugars')).toBeUndefined()
  })

  it('maps ingredients to the groups they belong to', () => {
    expect(vocabulary.groupsOf.get('jaggery')).toEqual(['added-sugars'])
  })

  it('rejects a synonym shared by two ingredients', () => {
    const { errors } = buildVocabulary({
      ingredients: [
        { id: 'sugar', name: 'Sugar', synonyms: ['sweetener'] },
        { id: 'jaggery', name: 'Jaggery', synonyms: ['Sweetener'] },
      ],
      groups: [],
    })
    expect(errors.map((e) => e.message)).toEqual([expect.stringContaining('"Sweetener"')])
  })

  it('rejects a slug used for both an ingredient and a group', () => {
    const { errors } = buildVocabulary({
      ingredients: [{ id: 'millets', name: 'Millet' }],
      groups: [{ id: 'millets', name: 'Millets', members: ['millets'] }],
    })
    expect(errors.some((e) => e.message.includes('"millets" is used more than once'))).toBe(true)
  })

  it('lets an ingredient count as a plainer one, with its groups', () => {
    const { vocabulary, errors } = buildVocabulary({
      ingredients: [
        { id: 'palm-oil', name: 'Palm oil' },
        { id: 'hydrogenated-palm-oil', name: 'Hydrogenated palm oil', countsAs: ['palm-oil'] },
        { id: 'odd', name: 'Odd', countsAs: ['nope'] },
      ],
      groups: [
        { id: 'palm-oil-group', name: 'Palm oils', members: ['palm-oil'] },
        { id: 'hydrogenated-fats', name: 'Hydrogenated fats', members: ['hydrogenated-palm-oil'] },
      ],
    })
    expect(vocabulary.groupsOf.get('hydrogenated-palm-oil')).toEqual(['hydrogenated-fats', 'palm-oil', 'palm-oil-group'])
    expect(errors.map((e) => e.message)).toEqual([expect.stringContaining('"nope"')])
  })

  it('rejects group members that are not ingredients', () => {
    const { errors } = buildVocabulary({ ingredients: [], groups: [{ id: 'g', name: 'G', members: ['nope'] }] })
    expect(errors.some((e) => e.message.includes('"nope"'))).toBe(true)
  })
})
