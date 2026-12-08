import { validateCatalog, type RawCatalog } from '../domain/catalog'
import { indexProducts } from '../domain/match'
import type { VocabularyInput } from '../domain/vocabulary'

import fixtureCatalog from '../../shared/test-vectors/fixture-catalog.json'

/** The shared fixture catalog (shared/test-vectors), also used by the Python tests. */
export const testVocabulary: VocabularyInput = fixtureCatalog.vocabulary
export const testProducts: unknown[] = fixtureCatalog.products
const nutrition = fixtureCatalog.products[0].nutrition

function product(id: string, ingredients: unknown[], extra: Record<string, unknown> = {}) {
  return {
    id,
    name: `Product ${id}`,
    brand: 'Brand',
    category: 'Biscuits',
    netQuantity: { value: 100, unit: 'g' },
    ingredients,
    nutrition,
    offers: [],
    ...extra,
  }
}

export const testCatalog: RawCatalog = { vocabulary: testVocabulary, products: testProducts }

export function loadTestCatalog() {
  const validated = validateCatalog(testCatalog)
  if (validated.errors.length) throw new Error(validated.errors.map((e) => e.message).join('\n'))
  return { ...validated, indexed: indexProducts(validated.products, validated.vocabulary) }
}

export { product as makeProduct, nutrition as baseNutrition }
