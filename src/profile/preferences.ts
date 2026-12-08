import type { TermId } from '../domain/types'

/** The profile's diet; null means no diet rule. */
export type ProfileDiet = 'vegetarian' | 'eggetarian' | 'vegan' | 'jain'
export type Goal = 'low-sugar' | 'low-sodium' | 'low-sat-fat' | 'high-protein' | 'high-fibre'
export type TermList = 'avoid' | 'limit' | 'prefer'

export interface Preferences {
  diet: ProfileDiet | null
  avoid: TermId[]
  limit: TermId[]
  prefer: TermId[]
  nutritionGoals: Goal[]
}

export const TERM_LISTS: readonly TermList[] = ['avoid', 'limit', 'prefer']
export const DIETS: readonly { id: ProfileDiet; label: string }[] = [
  { id: 'vegetarian', label: 'Vegetarian' },
  { id: 'eggetarian', label: 'Eggetarian' },
  { id: 'vegan', label: 'Vegan' },
  { id: 'jain', label: 'Jain' },
]
export const GOALS: readonly { id: Goal; label: string }[] = [
  { id: 'low-sugar', label: 'Low sugar' },
  { id: 'low-sodium', label: 'Low sodium' },
  { id: 'low-sat-fat', label: 'Low saturated fat' },
  { id: 'high-protein', label: 'High protein' },
  { id: 'high-fibre', label: 'High fibre' },
]

export const EMPTY_PREFERENCES: Preferences = { diet: null, avoid: [], limit: [], prefer: [], nutritionGoals: [] }

export function hasPreferences(p: Preferences): boolean {
  return p.diet !== null || p.nutritionGoals.length > 0 || TERM_LISTS.some((l) => p[l].length > 0)
}

export function listOfTerm(p: Preferences, id: TermId): TermList | null {
  return TERM_LISTS.find((l) => p[l].includes(id)) ?? null
}

/** Put a term in one list, taking it out of the others: a term is never in two lists. */
export function addToList(p: Preferences, list: TermList, id: TermId): Preferences {
  const next = { ...p }
  for (const l of TERM_LISTS) next[l] = l === list ? (p[l].includes(id) ? p[l] : [...p[l], id]) : p[l].filter((t) => t !== id)
  return next
}

export function removeFromList(p: Preferences, list: TermList, id: TermId): Preferences {
  return { ...p, [list]: p[list].filter((t) => t !== id) }
}
