import type { FilterList, FilterState, TermId } from './types'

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

/** Remove every filter. The chosen order is kept: it is not a filter. */
export function clearAll(state?: FilterState): FilterState {
  return state?.order ? { include: [], exclude: [], order: state.order } : { include: [], exclude: [] }
}

export function hasFilters(state: FilterState): boolean {
  return state.include.length > 0 || state.exclude.length > 0
}

export function listOf(state: FilterState, id: TermId): FilterList | null {
  if (state.include.includes(id)) return 'include'
  if (state.exclude.includes(id)) return 'exclude'
  return null
}
