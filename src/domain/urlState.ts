import type { FilterState, TermId, Vocabulary } from './types'

function parseList(value: string | null, vocabulary: Vocabulary): TermId[] {
  if (!value) return []
  const ids = value
    .split(',')
    .map((s) => s.trim())
    .filter((id) => vocabulary.terms.has(id))
  return [...new Set(ids)]
}

/**
 * Read filters from a query string such as `in=oats&ex=palm-oil,added-sugars&complete=1&order=rec`.
 * Unknown ids are dropped. An id in both lists is kept only in exclude, the
 * safer reading for someone avoiding an ingredient.
 */
export function parseFilters(query: string, vocabulary: Vocabulary): FilterState {
  const params = new URLSearchParams(query.startsWith('?') ? query.slice(1) : query)
  const exclude = parseList(params.get('ex'), vocabulary)
  const include = parseList(params.get('in'), vocabulary).filter((id) => !exclude.includes(id))
  const state: FilterState = { include, exclude }
  if (params.get('complete') === '1') state.completeOnly = true
  if (params.get('order') === 'rec') state.order = 'recommended'
  return state
}

/** Write filters as a query string (without `?`). Slugs need no escaping; commas are kept readable. */
export function serializeFilters(filters: FilterState): string {
  const parts: string[] = []
  if (filters.include.length) parts.push(`in=${filters.include.join(',')}`)
  if (filters.exclude.length) parts.push(`ex=${filters.exclude.join(',')}`)
  if (filters.completeOnly) parts.push('complete=1')
  if (filters.order === 'recommended') parts.push('order=rec')
  return parts.join('&')
}
