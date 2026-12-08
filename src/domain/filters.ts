import type { FilterList, FilterState, NutrientBound, ShelfId, TermId } from './types'

export const EMPTY_FILTERS: FilterState = { include: [], exclude: [] }

const other = (list: FilterList): FilterList => (list === 'include' ? 'exclude' : 'include')

/** Add a term to one list. It is removed from the other list, and never duplicated. */
export function addTerm(state: FilterState, list: FilterList, id: TermId): FilterState {
  const target = state[list].includes(id) ? state[list] : [...state[list], id]
  return { ...state, [list]: target, [other(list)]: state[other(list)].filter((t) => t !== id) } as FilterState
}

export function removeTerm(state: FilterState, list: FilterList, id: TermId): FilterState {
  return { ...state, [list]: state[list].filter((t) => t !== id) }
}

/** Remove every filter, including the shelf and nutrient thresholds. The chosen order is kept: it is not a filter. */
export function clearAll(state?: FilterState): FilterState {
  return state?.order ? { include: [], exclude: [], order: state.order } : { include: [], exclude: [] }
}

/** Ingredient lists, shelf or nutrient thresholds are set (the label-status checkbox is not counted). */
export function hasFilters(state: FilterState): boolean {
  return hasIngredientFilters(state) || state.shelf !== undefined || Object.keys(state.nutrients ?? {}).length > 0
}

export function hasIngredientFilters(state: FilterState): boolean {
  return state.include.length > 0 || state.exclude.length > 0
}

export function setShelf(state: FilterState, shelf: ShelfId | undefined): FilterState {
  const { shelf: _, ...rest } = state
  return shelf === undefined ? rest : { ...rest, shelf }
}

/** Set a threshold, or remove it with `undefined`. */
export function setBound(state: FilterState, name: NutrientBound, value: number | undefined): FilterState {
  const { [name]: _, ...others } = state.nutrients ?? {}
  const nutrients = value === undefined ? others : { ...others, [name]: value }
  const { nutrients: __, ...rest } = state
  return Object.keys(nutrients).length ? { ...rest, nutrients } : rest
}

export function listOf(state: FilterState, id: TermId): FilterList | null {
  if (state.include.includes(id)) return 'include'
  if (state.exclude.includes(id)) return 'exclude'
  return null
}
