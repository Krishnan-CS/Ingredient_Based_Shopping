/**
 * Shared test vectors: the same cases run in pytest (backend/tests/test_vectors.py),
 * so the TypeScript and Python ingredient rules cannot drift apart.
 */
import { describe, expect, it } from 'vitest'
import fixtureCatalog from '../../shared/test-vectors/fixture-catalog.json'
import normalizeCases from '../../shared/test-vectors/normalize.json'
import resolutionCases from '../../shared/test-vectors/resolution.json'
import compositionCases from '../../shared/test-vectors/composition.json'
import filterCases from '../../shared/test-vectors/filters.json'
import validationCases from '../../shared/test-vectors/validation.json'
import labelFilters from '../../shared/test-vectors/label-filters.json'
import nutrientFilters from '../../shared/test-vectors/nutrient-filters.json'
import shelfVectors from '../../shared/test-vectors/shelves.json'
import { assignShelves } from './shelves'
import realVocabularyCases from '../../shared/test-vectors/real-vocabulary.json'
import realVocabulary from '../data/vocabulary.json'
import type { IndexedProduct, LabelStatus } from './types'
import { normalize, normalizeLabelText } from './normalize'
import { buildVocabulary, resolveIngredient } from './vocabulary'
import { validateCatalog } from './catalog'
import {
  compositionOf,
  filterProducts,
  indexProducts,
  leftOutForNutrition,
  passesNutrients,
  type NutrientBounds,
} from './match'

const { vocabulary } = buildVocabulary(fixtureCatalog.vocabulary)
const validated = validateCatalog(fixtureCatalog)
const indexed = indexProducts(validated.products, validated.vocabulary)

describe('shared vectors: normalize', () => {
  it.each(normalizeCases.normalize)('normalize(%j) = %j', (input, expected) => {
    expect(normalize(input)).toBe(expected)
  })
  it.each(normalizeCases.normalizeLabelText)('normalizeLabelText(%j) = %j', (input, expected) => {
    expect(normalizeLabelText(input)).toBe(expected)
  })
})

describe('shared vectors: real vocabulary', () => {
  const built = buildVocabulary(realVocabulary)
  it('builds without errors', () => {
    expect(built.errors).toEqual([])
  })
  it.each(realVocabularyCases.cases)('$name → $expected', ({ name, expected, inGroups }) => {
    const got = resolveIngredient(built.vocabulary, name) ?? null
    expect(got).toBe(expected)
    if (got !== null) {
      expect(built.vocabulary.groupsOf.get(got) ?? []).toEqual(expect.arrayContaining(inGroups))
    }
  })
})

describe('shared vectors: resolution', () => {
  it.each(resolutionCases)('$name → $expected', ({ name, expected }) => {
    expect(resolveIngredient(vocabulary, name) ?? null).toBe(expected)
  })
})

describe('shared vectors: composition', () => {
  it('fixture catalog is valid', () => expect(validated.errors).toEqual([]))
  it.each(Object.entries(compositionCases))('%s', (id, expected) => {
    const product = validated.products.find((p) => p.id === id)!
    expect([...compositionOf(product, vocabulary)].sort()).toEqual(expected)
  })
})

describe('shared vectors: filters', () => {
  it.each(filterCases)('$name', ({ include, exclude, expected }) => {
    expect(filterProducts(indexed, { include, exclude }).map((p) => p.id)).toEqual(expected)
  })
})

describe('shared vectors: validation', () => {
  it.each(validationCases.products)('$name', ({ products, valid, errors }) => {
    const result = validateCatalog({ vocabulary: fixtureCatalog.vocabulary, products })
    expect(result.products.map((p) => p.id)).toEqual(valid)
    expect(result.errors).toHaveLength(errors.length)
    errors.forEach((e, i) => {
      expect(result.errors[i].productId).toBe(e.productId)
      expect(result.errors[i].message).toContain(e.contains)
    })
  })
  it.each(validationCases.vocabulary)('$name', ({ vocabulary: input, errors }) => {
    const messages = buildVocabulary(input).errors.map((e) => e.message)
    for (const fragment of errors) expect(messages.some((m) => m.includes(fragment))).toBe(true)
  })
  it.each(validationCases.validVocabulary)('$name is valid', ({ vocabulary: input }) => {
    expect(buildVocabulary(input).errors).toEqual([])
  })
})

describe('shared vectors: sample catalog filters (API parity)', async () => {
  const { default: sampleFilters } = await import('../../shared/test-vectors/sample-filters.json')
  const { sampleSource } = await import('../sources/sampleSource')
  const sample = validateCatalog(await sampleSource.load())
  const sampleIndexed = indexProducts(sample.products, sample.vocabulary)
  it.each(sampleFilters)('in=$include ex=$exclude', ({ include, exclude, expected }) => {
    expect(filterProducts(sampleIndexed, { include, exclude }).map((p) => p.id).sort()).toEqual(expected)
  })
})

describe('shared vectors: filters on incomplete labels', () => {
  const products = labelFilters.products.map(
    (p) =>
      ({
        id: p.id,
        labelStatus: p.labelStatus as LabelStatus,
        composition: new Set(p.composition),
        textHits: new Set(p.textHits),
      }) as unknown as IndexedProduct,
  )
  it.each(labelFilters.cases)('$name', ({ include, exclude, completeOnly, expected }) => {
    expect(filterProducts(products, { include, exclude, completeOnly }).map((p) => p.id)).toEqual(expected)
  })
})

describe('shared vectors: nutrient thresholds', () => {
  it.each(nutrientFilters.cases)('$name', ({ bounds, expected, leftOutNutrition }) => {
    const b = bounds as NutrientBounds
    expect(nutrientFilters.products.filter((p) => passesNutrients(p.nutrition, b)).map((p) => p.id)).toEqual(expected)
    expect(nutrientFilters.products.filter((p) => leftOutForNutrition(p.nutrition, b)).map((p) => p.id)).toEqual(
      leftOutNutrition,
    )
  })
})

describe('shared vectors: shelves', () => {
  it.each(shelfVectors.cases)('$name', ({ productName, offCategories, expected }) => {
    expect(assignShelves(productName, offCategories)).toEqual(expected)
  })
})
