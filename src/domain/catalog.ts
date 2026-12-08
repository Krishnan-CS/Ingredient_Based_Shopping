import { z } from 'zod'
import { normalizeLabelText } from './normalize'
import { buildVocabulary, type VocabularyInput } from './vocabulary'
import type { CatalogError, IngredientEntry, IngredientEntryInput, Product, Vocabulary } from './types'

const nonNegative = z.number().nonnegative()
const optionalNutrient = z.number().nonnegative().nullable().optional()

export const ingredientEntrySchema = z.object({
  text: z.string().trim().min(1),
  id: z.string().min(1).optional(),
  get contains() {
    return z.array(ingredientEntrySchema).optional()
  },
})

export const nutritionSchema = z.object({
  basis: z.enum(['100g', '100ml']),
  energyKcal: nonNegative,
  proteinG: nonNegative,
  carbsG: nonNegative,
  totalSugarsG: nonNegative,
  fatG: nonNegative,
  satFatG: nonNegative,
  sodiumMg: nonNegative,
  addedSugarsG: optionalNutrient,
  transFatG: optionalNutrient,
  fibreG: optionalNutrient,
  cholesterolMg: optionalNutrient,
})

export const offerSchema = z.object({
  source: z.string().min(1),
  priceInr: nonNegative,
  mrpInr: nonNegative.optional(),
  url: z.url().optional(),
  available: z.boolean().optional(),
  updatedAt: z.string().optional(),
})

export const productSchema = z.object({
  id: z.string().min(1),
  name: z.string().min(1),
  brand: z.string().min(1),
  category: z.string().min(1),
  netQuantity: z.object({ value: z.number().positive(), unit: z.enum(['g', 'ml', 'pieces']) }),
  gtin: z
    .string()
    .regex(/^\d{8,14}$/)
    .optional(),
  provenance: z.object({ source: z.string().min(1), url: z.url(), fetchedAt: z.string().min(1) }).optional(),
  ingredients: z.array(ingredientEntrySchema).min(1, 'has an empty ingredient list'),
  nutrition: nutritionSchema,
  offers: z.array(offerSchema).default([]),
  notes: z.string().optional(),
})

export interface RawCatalog {
  vocabulary: VocabularyInput
  products: unknown[]
}

export interface ValidatedCatalog {
  products: Product[]
  vocabulary: Vocabulary
  errors: CatalogError[]
}

/**
 * Validate raw catalog data. Invalid products are left out of `products` and
 * described in `errors`, so a bad record never breaks the whole catalog.
 */
export function validateCatalog(raw: RawCatalog): ValidatedCatalog {
  const { vocabulary, errors } = buildVocabulary(raw.vocabulary)
  const products: Product[] = []
  const seenIds = new Set<string>()

  raw.products.forEach((rawProduct, index) => {
    const fallbackId = idOf(rawProduct) ?? `#${index}`
    const parsed = productSchema.safeParse(rawProduct)
    if (!parsed.success) {
      for (const issue of parsed.error.issues) {
        const path = issue.path.join('.')
        errors.push({ productId: fallbackId, message: `${fallbackId}: ${path ? `${path} ` : ''}${issue.message}` })
      }
      return
    }
    const p = parsed.data
    if (seenIds.has(p.id)) {
      errors.push({ productId: p.id, message: `Duplicate product id "${p.id}"` })
      return
    }
    seenIds.add(p.id)

    const unresolved: string[] = []
    const ingredients = resolveEntries(p.ingredients, vocabulary, unresolved)
    if (unresolved.length > 0) {
      for (const text of unresolved) {
        errors.push({ productId: p.id, message: `${p.id}: unresolved ingredient "${text}"` })
      }
      return
    }
    products.push({ ...p, ingredients, labelStatus: 'complete' })
  })

  return { products, vocabulary, errors }
}

function idOf(raw: unknown): string | undefined {
  if (raw && typeof raw === 'object' && 'id' in raw && typeof raw.id === 'string') return raw.id
  return undefined
}

function resolveEntries(
  entries: IngredientEntryInput[],
  vocabulary: Vocabulary,
  unresolved: string[],
): IngredientEntry[] {
  return entries.map((entry) => {
    let id: string | undefined
    if (entry.id !== undefined) {
      const term = vocabulary.terms.get(entry.id)
      if (term?.kind === 'ingredient') id = term.id
    } else {
      id = vocabulary.ingredientLookup.get(normalizeLabelText(entry.text))
      // A compound such as "Mixed Fruit Pulp (papaya, mango)" or "Noodles: …" is
      // named by its head; its parts are resolved separately as sub-ingredients.
      if (id === undefined && entry.contains?.length) {
        id = vocabulary.ingredientLookup.get(normalizeLabelText(entry.text.split(/[([{:]/)[0]))
      }
    }
    if (id === undefined) {
      unresolved.push(entry.id !== undefined ? `${entry.text}" (id "${entry.id}` : entry.text)
    }
    return {
      text: entry.text,
      id: id ?? '',
      contains: resolveEntries(entry.contains ?? [], vocabulary, unresolved),
    }
  })
}
