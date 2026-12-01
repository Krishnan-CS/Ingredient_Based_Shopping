import { validateCatalog, type RawCatalog } from '../domain/catalog'
import { indexProducts } from '../domain/match'
import type { VocabularyInput } from '../domain/vocabulary'

export const testVocabulary: VocabularyInput = {
  ingredients: [
    { id: 'refined-wheat-flour', name: 'Refined wheat flour', synonyms: ['maida', 'refined flour'] },
    { id: 'whole-wheat-flour', name: 'Whole wheat flour', synonyms: ['atta'] },
    { id: 'palm-oil', name: 'Palm oil', synonyms: ['refined palm oil', 'palmolein'] },
    { id: 'sunflower-oil', name: 'Sunflower oil' },
    { id: 'sugar', name: 'Sugar' },
    { id: 'jaggery', name: 'Jaggery', synonyms: ['gur'] },
    { id: 'oats', name: 'Oats', synonyms: ['rolled oats'] },
    { id: 'almonds', name: 'Almonds' },
    { id: 'ragi', name: 'Ragi', synonyms: ['finger millet'] },
    { id: 'chocolate', name: 'Chocolate' },
    { id: 'cocoa-butter', name: 'Cocoa butter' },
    { id: 'milk-solids', name: 'Milk solids' },
    { id: 'salt', name: 'Salt', synonyms: ['iodised salt', 'iodized salt'] },
  ],
  groups: [
    { id: 'added-sugars', name: 'Added sugars', members: ['sugar', 'jaggery'], rationale: 'Sweeteners added during manufacture' },
    { id: 'millets', name: 'Millets', members: ['ragi'] },
    { id: 'milk-and-dairy', name: 'Milk and dairy', members: ['milk-solids'] },
  ],
}

const nutrition = {
  basis: '100g',
  energyKcal: 450,
  proteinG: 7,
  carbsG: 70,
  totalSugarsG: 20,
  fatG: 15,
  satFatG: 7,
  sodiumMg: 300,
}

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

export const testProducts = [
  product('maida-biscuit', [{ text: 'Maida' }, { text: 'Sugar' }, { text: 'Refined Palm Oil' }, { text: 'Iodised Salt' }]),
  product('oat-almond-bar', [{ text: 'Rolled Oats 40%' }, { text: 'Almonds' }, { text: 'Jaggery' }]),
  product('oat-plain', [{ text: 'Oats' }, { text: 'Salt' }]),
  product('ragi-cookie', [{ text: 'Finger millet' }, { text: 'Atta' }, { text: 'Gur' }, { text: 'Sunflower oil' }]),
  product('ragi-savoury', [{ text: 'Ragi' }, { text: 'Atta' }, { text: 'Sunflower oil' }, { text: 'Salt' }]),
  product('choc-cookie', [
    { text: 'Whole wheat flour (atta)', id: 'whole-wheat-flour' },
    { text: 'Chocolate (sugar, cocoa butter, milk solids)', id: 'chocolate', contains: [{ text: 'sugar' }, { text: 'cocoa butter' }, { text: 'milk solids' }] },
    { text: 'Sunflower oil' },
  ]),
]

export const testCatalog: RawCatalog = { vocabulary: testVocabulary, products: testProducts }

export function loadTestCatalog() {
  const validated = validateCatalog(testCatalog)
  if (validated.errors.length) throw new Error(validated.errors.map((e) => e.message).join('\n'))
  return { ...validated, indexed: indexProducts(validated.products, validated.vocabulary) }
}

export { product as makeProduct, nutrition as baseNutrition }
