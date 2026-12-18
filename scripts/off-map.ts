/**
 * Pure mapping from Open Food Facts (OFF) product JSON to our catalog schema.
 * No network or file access here, so it is unit-tested with saved fixtures.
 */
import type { IngredientEntryInput, NetQuantity, Nutrition } from '../src/domain/types.ts'

export interface OffProduct {
  code: string
  product_name?: string
  product_name_en?: string
  generic_name?: string
  generic_name_en?: string
  brands?: string
  quantity?: string
  product_quantity?: number | string
  product_quantity_unit?: string
  ingredients_text_en?: string
  ingredients_text?: string
  nutriments?: Record<string, number | string | undefined>
}

/** A product as written to products.json (before validation). */
export interface CatalogProductJson {
  id: string
  name: string
  brand: string
  category: string
  netQuantity: NetQuantity
  gtin: string
  provenance: { source: 'openfoodfacts'; url: string; fetchedAt: string }
  ingredients: IngredientEntryInput[]
  nutrition: Nutrition
  offers: []
  notes?: string
}

export type MapResult = { ok: true; product: CatalogProductJson } | { ok: false; reason: string }

export const OFF_PRODUCT_FIELDS = [
  'code',
  'product_name',
  'product_name_en',
  'generic_name',
  'generic_name_en',
  'brands',
  'quantity',
  'product_quantity',
  'product_quantity_unit',
  'ingredients_text_en',
  'ingredients_text',
  'nutriments',
].join(',')

export function offProductUrl(code: string): string {
  return `https://world.openfoodfacts.org/product/${code}`
}

// ---------------------------------------------------------------------------
// Text clean-up

const ENTITIES: Record<string, string> = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'", '&apos;': "'" }

/** Fix the clean-up issues seen in OFF Indian label text (HTML entities, common OCR slips, stray markers). */
export function cleanText(s: string): string {
  return (
    s
      .replace(/&(?:amp|lt|gt|quot|apos|#39);/g, (m) => ENTITIES[m])
      // OCR often misreads "Io" in "Iodised": "lodised", "1odised", "todised", "odised", "10DISED" (the O as a zero).
      .replace(/\b(?:[lt1]|10)?[o0](di[sz]ed)\b/gi, (_m, rest: string) => `Io${rest.toLowerCase()}`)
      // Footnote markers such as "*Seasoning", "++Seasoning", "~Spices", "Tomato paste*".
      .replace(/[*~+†#]+/g, '')
      .replace(/^\s*ingredients?\s*[:-]\s*/i, '')
      .replace(/\s+/g, ' ')
      .trim()
  )
}

/** Title-case an all-caps label item ("REFINED WHEAT FLOUR" → "Refined Wheat Flour"); leave mixed case alone. */
export function tidyCase(s: string): string {
  if (s !== s.toUpperCase() || !/[A-Z]/.test(s)) return s
  return s.toLowerCase().replace(/(^|[\s([/-])([a-z])/g, (_m, p: string, c: string) => p + c.toUpperCase())
}

// ---------------------------------------------------------------------------
// Ingredient list splitting

const OPEN = '([{'
const CLOSE = ')]}'

/**
 * Split at top-level separators: commas, semicolons, and full stops followed
 * by a space (labels often use ". " between items). Separators inside
 * brackets are kept, and so are decimal points such as "2.5%".
 */
export function splitTopLevel(s: string): string[] {
  const parts: string[] = []
  let depth = 0
  let current = ''
  for (let i = 0; i < s.length; i++) {
    const ch = s[i]
    if (OPEN.includes(ch)) depth++
    else if (CLOSE.includes(ch)) depth = Math.max(0, depth - 1)
    const isSep = ch === ',' || ch === ';' || (ch === '.' && (i === s.length - 1 || s[i + 1] === ' ') && !/\d/.test(s[i - 1] ?? ''))
    if (depth === 0 && isSep) {
      parts.push(current)
      current = ''
    } else {
      current += ch
    }
  }
  parts.push(current)
  return parts.map((p) => p.trim()).filter((p) => p.length > 0)
}

/** Additive classes whose bracketed contents are usually just INS/E codes. */
const ADDITIVE_CLASSES: [RegExp, string][] = [
  [/emulsifi/i, 'emulsifier'],
  [/raising agent|leavening/i, 'raising-agent'],
  [/acidity regulator|acidifier/i, 'acidity-regulator'],
  [/stabili[sz]er/i, 'stabiliser'],
  [/thickener/i, 'thickener'],
  [/preservative/i, 'preservative'],
  [/antioxidant/i, 'antioxidant'],
  [/colou?r/i, 'colour'],
  [/humectant/i, 'humectant'],
  [/flavou?r enhancer/i, 'flavour-enhancer'],
  [/flour treatment/i, 'flour-treatment-agent'],
  [/anti ?caking/i, 'anticaking-agent'],
  [/glazing/i, 'glazing-agent'],
  [/sweetener/i, 'sweetener'],
  [/sequestrant/i, 'sequestrant'],
  [/antifoaming/i, 'antifoaming-agent'],
  [/dough conditioner|improver/i, 'flour-treatment-agent'],
]

/** Contents that are only additive codes, e.g. "INS 503(ii), 500(ii)" or "E322. E476". */
function onlyCodes(inner: string): boolean {
  return inner
    .split(/[,&;]|\.\s|\band\b/)
    .map((s) => s.trim().replace(/\.$/, ''))
    .filter(Boolean)
    .every((s) => BARE_CODE.test(s))
}

function additiveClassOf(head: string): string | undefined {
  return ADDITIVE_CLASSES.find(([re]) => re.test(head))?.[1]
}

/** Strip label preambles such as "contains one or more of the following:" inside brackets. */
function stripPreamble(inner: string): string {
  return inner.replace(/^\s*(?:contains?\s+)?(?:one or more of the following|any one or more of)\s*[:-]?\s*/i, '').trim()
}

/**
 * Turn one top-level label item into an entry. "X (a, b)" or "X [a, b]" or
 * "X: a, b" gives sub-ingredients; an additive class with only codes stays one
 * entry with an explicit id, so the codes need no vocabulary entries.
 */
export function parseItem(raw: string): IngredientEntryInput {
  const text = tidyCase(raw.trim())
  // Percentage-only brackets such as "(66%)" carry no ingredients; ignore them when looking for sub-ingredients.
  const shape = text.replace(/\s*[([]\s*\d+(?:[.,]\d+)?\s*%\s*[)\]]/g, '').trim()
  const colon = /^([^:([]{2,40}):\s*(.+)$/.exec(shape)
  const bracket = /^(.*?)\s*[([{](.*)[)\]}]\s*(?:\d+(?:[.,]\d+)?\s*%)?\s*$/.exec(shape)

  let head = text
  let inner: string | undefined
  if (colon) {
    head = colon[1].trim()
    inner = colon[2]
  } else if (bracket && bracket[1].trim()) {
    head = bracket[1].trim()
    inner = bracket[2]
  }

  const additive = additiveClassOf(head)
  if (inner === undefined) {
    return additive ? { text, id: additive } : { text }
  }
  inner = stripPreamble(inner)
  if (additive && onlyCodes(inner)) return { text, id: additive }

  // A single bracketed item is kept as a sub-ingredient too. "Edible Vegetable Oil (Palmolein)" must
  // count as containing palm oil; for an alias such as "Refined Wheat Flour (Maida)" it is harmless.
  const items = splitList(inner)
  if (items.length === 0) return additive ? { text, id: additive } : { text }
  return { text, ...(additive ? { id: additive } : {}), contains: items.map(parseItem) }
}

const BARE_CODE = /^(?:ins|e)?\s*-?\s*\d{3,4}[a-z]?(?:\s*\((?:[ivx]+|[a-z]|\d)\))?$/i

/** "Stabilizers - E1422, E415": a bare code after a comma belongs to the previous item. */
function mergeBareCodes(items: string[]): string[] {
  const out: string[] = []
  for (const item of items) {
    if (BARE_CODE.test(item) && out.length > 0) out[out.length - 1] += `, ${item}`
    else out.push(item)
  }
  return out
}

/**
 * Statements at the end of a label that are not ingredients: allergen advisories
 * ("Allergen information: …", "Contains wheat, milk…", "May contain …") and
 * facility or storage notes. "Contains added flavours" is an ingredient
 * statement, so it is kept.
 */
const ALLERGEN_TAIL =
  /(?:^|[.,;]\s*|\s)(?:allergens?\s*(?:information|advice|declaration|note)?\s*:|allergen (?:information|advice|declaration)|may contain\b|made in a facility|manufactured in a facility|store in a cool|contains?\s*:?\s*(?:wheat|milk|soy|soya|nuts?|gluten|peanuts?|tree nuts?|sesame|mustard|cereals?)\b)[^]*$/i

/** Items that are label notes rather than ingredients. */
const NOT_AN_INGREDIENT = /international numbering system|naturally occurring sugars|^used as\b|^as flavouring agent$/i

/** Split at the depth-0 points where `test` matches, keeping brackets intact. */
function splitAtDepth0(s: string, sep: RegExp): string[] {
  const parts: string[] = []
  let depth = 0
  let start = 0
  for (let i = 0; i < s.length; i++) {
    const ch = s[i]
    if (OPEN.includes(ch)) depth++
    else if (CLOSE.includes(ch)) depth = Math.max(0, depth - 1)
    else if (depth === 0) {
      sep.lastIndex = i
      const m = sep.exec(s)
      if (m && m.index === i) {
        parts.push(s.slice(start, i))
        start = i + m[0].length
        i = start - 1
      }
    }
  }
  parts.push(s.slice(start))
  return parts.map((p) => p.trim()).filter(Boolean)
}

/**
 * Split the last-item "and": "Onion and Cabbage" → two items. Labels often
 * use "and"/"&" as the final separator. Phrases that are one ingredient
 * ("Natural and Nature Identical Flavouring Substances", "Seeds and Powder")
 * are kept, except where the "and" follows a closing bracket, which always
 * starts a new item: "Thickeners (508) and Humectant (451)".
 */
const KEEP_AND =
  /flavou?r|seeds (?:and|&) powder|nature.identical|vitamins?\s*(?:and|&)\s*minerals?|vitamins? [a-z]\d?\s*(?:,|&|and)\s*[a-z]\d?\b|spices?\s*(?:and|&)\s*condiments|fruits?\s*(?:and|&)\s*nuts|nuts\s*(?:and|&)\s*seeds|interesterified\s*(?:and|&)\s*hydrogenated/i

function splitAnd(item: string): string[] {
  const afterBracket = splitAtDepth0(item, /(?<=[)\]}])\s+(?:and|&)\s+/y)
  return afterBracket.flatMap((part) =>
    KEEP_AND.test(part) ? [part] : splitAtDepth0(part, /\s+(?:and|&)\s+/y),
  )
}

/** Split a comma list into items, handling final "and", bare additive codes, and non-ingredient notes. */
export function splitList(s: string): string[] {
  return mergeBareCodes(splitTopLevel(s).flatMap(splitAnd)).filter((item) => !NOT_AN_INGREDIENT.test(item))
}

/** "NOODLES: a, b" or "Masala Tastemaker: a, b" at the start of a sentence. */
const SECTION = /^([A-Za-z][^:,.([\]]{1,40}?)\s*:\s*(.+)$/

/**
 * Parse a full ingredient list. Sections such as "Noodles: …. Tastemaker: …"
 * become entries with sub-ingredients. Advisories at the end are dropped.
 */
export function parseIngredients(raw: string): IngredientEntryInput[] {
  const cleaned = cleanText(raw).replace(ALLERGEN_TAIL, '').trim()
  // Sentences first (". " at depth 0), so a section header owns everything up to the next full stop.
  const sentences = splitAtDepth0(cleaned, /\.\s+(?=\S)/y).map((x) => x.replace(/\.$/, ''))
  return sentences.flatMap((sentence): IngredientEntryInput[] => {
    const section = SECTION.exec(sentence)
    if (section && !additiveClassOf(section[1])) {
      return [{ text: tidyCase(section[1].trim()), contains: splitList(section[2]).map(parseItem) }]
    }
    return splitList(sentence).map(parseItem)
  })
}

// ---------------------------------------------------------------------------
// Quantity and nutrition

const UNIT_MAP: Record<string, { unit: NetQuantity['unit']; factor: number }> = {
  g: { unit: 'g', factor: 1 },
  gm: { unit: 'g', factor: 1 },
  gms: { unit: 'g', factor: 1 },
  gram: { unit: 'g', factor: 1 },
  grams: { unit: 'g', factor: 1 },
  kg: { unit: 'g', factor: 1000 },
  ml: { unit: 'ml', factor: 1 },
  l: { unit: 'ml', factor: 1000 },
  ltr: { unit: 'ml', factor: 1000 },
  litre: { unit: 'ml', factor: 1000 },
  liter: { unit: 'ml', factor: 1000 },
}

export function parseQuantity(p: OffProduct): NetQuantity | undefined {
  const m = /(\d+(?:[.,]\d+)?)\s*(kg|gms?|grams?|g|ml|ltr|litre|liter|l)\b/i.exec(p.quantity ?? '')
  if (m) {
    const u = UNIT_MAP[m[2].toLowerCase()]
    return { value: Math.round(parseFloat(m[1].replace(',', '.')) * u.factor * 100) / 100, unit: u.unit }
  }
  const value = Number(p.product_quantity)
  const unit = UNIT_MAP[(p.product_quantity_unit ?? '').toLowerCase()]
  if (value > 0 && unit) return { value: value * unit.factor, unit: unit.unit }
  return undefined
}

function num(n: OffProduct['nutriments'], key: string): number | undefined {
  const v = n?.[key]
  const x = typeof v === 'string' ? parseFloat(v) : v
  return typeof x === 'number' && Number.isFinite(x) && x >= 0 ? x : undefined
}

const round = (x: number, places = 2) => Math.round(x * 10 ** places) / 10 ** places

export function mapNutrition(p: OffProduct, basis: Nutrition['basis']): { nutrition?: Nutrition; missing: string[] } {
  const n = p.nutriments
  const kj = num(n, 'energy-kj_100g') ?? num(n, 'energy_100g')
  const energyKcal = num(n, 'energy-kcal_100g') ?? (kj !== undefined ? kj / 4.184 : undefined)
  const sodiumG = num(n, 'sodium_100g') ?? (num(n, 'salt_100g') !== undefined ? num(n, 'salt_100g')! / 2.5 : undefined)
  const required = {
    energyKcal,
    proteinG: num(n, 'proteins_100g'),
    carbsG: num(n, 'carbohydrates_100g'),
    totalSugarsG: num(n, 'sugars_100g'),
    fatG: num(n, 'fat_100g'),
    satFatG: num(n, 'saturated-fat_100g'),
    // OFF stores sodium in grams; we store mg.
    sodiumMg: sodiumG !== undefined ? sodiumG * 1000 : undefined,
  }
  const missing = Object.entries(required)
    .filter(([, v]) => v === undefined)
    .map(([k]) => k)
  if (missing.length) return { missing }

  const r = required as Record<keyof typeof required, number>
  const nutrition: Nutrition = {
    basis,
    energyKcal: round(r.energyKcal, 0),
    proteinG: round(r.proteinG),
    carbsG: round(r.carbsG),
    totalSugarsG: round(r.totalSugarsG),
    fatG: round(r.fatG),
    satFatG: round(r.satFatG),
    sodiumMg: round(r.sodiumMg, 0),
  }
  const cholesterolG = num(n, 'cholesterol_100g')
  const optional = {
    addedSugarsG: num(n, 'added-sugars_100g'),
    transFatG: num(n, 'trans-fat_100g'),
    fibreG: num(n, 'fiber_100g'),
    cholesterolMg: cholesterolG !== undefined ? cholesterolG * 1000 : undefined,
  }
  for (const [k, v] of Object.entries(optional) as [keyof typeof optional, number | undefined][]) {
    if (v !== undefined) nutrition[k] = round(v)
  }
  return { nutrition, missing: [] }
}

// ---------------------------------------------------------------------------

export function mapOffProduct(p: OffProduct, category: string, fetchedAt: string): MapResult {
  // A product with no name falls back to its generic name ("Roasted chana"), as the backend importer does.
  const name =
    cleanText(p.product_name_en || p.product_name || '') || cleanText(p.generic_name_en || p.generic_name || '')
  const brand = cleanText((p.brands ?? '').split(',')[0] ?? '')
  const ingredientsText = p.ingredients_text_en || p.ingredients_text || ''
  if (!name) return { ok: false, reason: 'no product name' }
  if (!brand) return { ok: false, reason: 'no brand' }
  if (!ingredientsText.trim()) return { ok: false, reason: 'no ingredient list' }
  const netQuantity = parseQuantity(p)
  if (!netQuantity) return { ok: false, reason: `unparseable quantity "${p.quantity ?? ''}"` }
  const { nutrition, missing } = mapNutrition(p, netQuantity.unit === 'ml' ? '100ml' : '100g')
  if (!nutrition) return { ok: false, reason: `missing nutrients: ${missing.join(', ')}` }
  const ingredients = parseIngredients(ingredientsText)
  if (!ingredients.length) return { ok: false, reason: 'empty ingredient list after parsing' }

  return {
    ok: true,
    product: {
      id: `off-${p.code}`,
      name,
      brand,
      category,
      netQuantity,
      gtin: p.code,
      provenance: { source: 'openfoodfacts', url: offProductUrl(p.code), fetchedAt },
      ingredients,
      nutrition,
      offers: [],
    },
  }
}

/**
 * Merge a freshly imported product into an existing one, keeping curated
 * fields: category, notes, name, brand, and the ingredient list (unless
 * `refreshIngredients`). Label facts that OFF may have corrected (nutrition,
 * quantity) and the fetch date are refreshed.
 */
export function mergeProduct(
  existing: CatalogProductJson | undefined,
  fresh: CatalogProductJson,
  refreshIngredients = false,
): CatalogProductJson {
  if (!existing) return fresh
  return {
    ...fresh,
    name: existing.name,
    brand: existing.brand,
    category: existing.category,
    ingredients: refreshIngredients ? fresh.ingredients : existing.ingredients,
    ...(existing.notes ? { notes: existing.notes } : {}),
  }
}
