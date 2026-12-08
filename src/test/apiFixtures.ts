import type { components } from '../api/schema'

/** A product as the catalog API returns it (null for absent fields). */
type ApiProduct = components['schemas']['Product']

export const apiProduct: ApiProduct = {
  id: 'p1',
  name: 'Oat bar',
  brand: 'Brand',
  category: 'Bars',
  netQuantity: { value: 40, unit: 'g' },
  gtin: null,
  provenance: null,
  ingredients: [{ text: 'Rolled Oats', id: 'oats', contains: [] }],
  nutrition: {
    basis: '100g',
    energyKcal: 400,
    proteinG: 10,
    carbsG: 60,
    totalSugarsG: 12,
    fatG: 12,
    satFatG: 3,
    sodiumMg: 120,
    addedSugarsG: null,
    transFatG: null,
    fibreG: null,
    cholesterolMg: null,
  },
  offers: [{ source: 'shop', priceInr: 40, mrpInr: null, url: null, available: null, updatedAt: null }],
  notes: null,
  composition: ['oats'],
  labelStatus: 'complete',
  nutritionComplete: true,
  allergens: [],
  traces: [],
  diets: { vegetarian: 'yes', eggetarian: 'yes', vegan: 'yes', jain: 'yes' },
  novaGroup: null,
  shelves: ['snack-bars'],
  dietMarks: [],
}
