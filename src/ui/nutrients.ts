import type { NutrientBound } from '../domain/types'

/** How each nutrient threshold is shown. Values are per 100 g or 100 ml. */
export const NUTRIENTS: Record<NutrientBound, { name: string; unit: 'g' | 'mg'; kind: 'min' | 'max' }> = {
  protein_min: { name: 'Protein', unit: 'g', kind: 'min' },
  fibre_min: { name: 'Fibre', unit: 'g', kind: 'min' },
  sugar_max: { name: 'Sugar', unit: 'g', kind: 'max' },
  added_sugar_max: { name: 'Added sugars', unit: 'g', kind: 'max' },
  sodium_max: { name: 'Sodium', unit: 'mg', kind: 'max' },
  satfat_max: { name: 'Saturated fat', unit: 'g', kind: 'max' },
}

export const NUTRIENT_ORDER = Object.keys(NUTRIENTS) as NutrientBound[]

/** One-step presets (ingredient-search, "Nutrient presets"); the values match the nutrition goals. */
export const NUTRIENT_PRESETS: { bound: NutrientBound; value: number }[] = [
  { bound: 'protein_min', value: 10 },
  { bound: 'fibre_min', value: 6 },
  { bound: 'sugar_max', value: 5 },
  { bound: 'sodium_max', value: 120 },
  { bound: 'satfat_max', value: 1.5 },
]

const number = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 2 })

/** "Protein 10 g or more" */
export function presetLabel(bound: NutrientBound, value: number): string {
  const n = NUTRIENTS[bound]
  return `${n.name} ${number.format(value)} ${n.unit} or ${n.kind === 'min' ? 'more' : 'less'}`
}

/** "Protein ≥ 10 g" */
export function chipLabel(bound: NutrientBound, value: number): string {
  const n = NUTRIENTS[bound]
  return `${n.name} ${n.kind === 'min' ? '≥' : '≤'} ${number.format(value)} ${n.unit}`
}

/** "sodium", "protein or sodium", "protein, fibre or sodium" */
export function nutrientList(bounds: NutrientBound[]): string {
  const names = bounds.map((b) => NUTRIENTS[b].name.toLowerCase())
  return names.length > 1 ? `${names.slice(0, -1).join(', ')} or ${names.at(-1)}` : (names[0] ?? '')
}
