import { NUTRIENT_BOUNDS } from './match'
import { isShelf } from './shelves'
import type { FilterState, NutrientBound, NutrientBounds, TermId, Vocabulary } from './types'

function parseList(value: string | null, vocabulary: Vocabulary): TermId[] {
  if (!value) return []
  const ids = value
    .split(',')
    .map((s) => s.trim())
    .filter((id) => vocabulary.terms.has(id))
  return [...new Set(ids)]
}

const BOUND_NAMES = Object.keys(NUTRIENT_BOUNDS) as NutrientBound[]

/** A threshold is a non-negative number; anything else is ignored. */
function parseBound(value: string | null): number | null {
  if (value === null || value.trim() === '') return null
  const n = Number(value)
  return Number.isFinite(n) && n >= 0 ? n : null
}

/**
 * Read filters from a query string such as
 * `in=oats&ex=palm-oil,added-sugars&complete=1&order=rec&shelf=muesli-granola&protein_min=10`.
 * Unknown ids, unknown shelves and invalid thresholds are dropped. An id in both lists is kept only in
 * exclude, the safer reading for someone avoiding an ingredient. Names match the API's query parameters.
 */
export function parseFilters(query: string, vocabulary: Vocabulary): FilterState {
  const params = new URLSearchParams(query.startsWith('?') ? query.slice(1) : query)
  const exclude = parseList(params.get('ex'), vocabulary)
  const include = parseList(params.get('in'), vocabulary).filter((id) => !exclude.includes(id))
  const state: FilterState = { include, exclude }
  if (params.get('complete') === '1') state.completeOnly = true
  if (params.get('order') === 'rec') state.order = 'recommended'
  const shelf = params.get('shelf')
  if (shelf && isShelf(shelf)) state.shelf = shelf
  const nutrients: NutrientBounds = {}
  for (const name of BOUND_NAMES) {
    const value = parseBound(params.get(name))
    if (value !== null) nutrients[name] = value
  }
  if (Object.keys(nutrients).length) state.nutrients = nutrients
  return state
}

/** Write filters as a query string (without `?`). Slugs need no escaping; commas are kept readable. */
export function serializeFilters(filters: FilterState): string {
  const parts: string[] = []
  if (filters.include.length) parts.push(`in=${filters.include.join(',')}`)
  if (filters.exclude.length) parts.push(`ex=${filters.exclude.join(',')}`)
  if (filters.completeOnly) parts.push('complete=1')
  if (filters.order === 'recommended') parts.push('order=rec')
  if (filters.shelf) parts.push(`shelf=${filters.shelf}`)
  for (const name of BOUND_NAMES) {
    const value = filters.nutrients?.[name]
    if (value !== undefined) parts.push(`${name}=${value}`)
  }
  return parts.join('&')
}
