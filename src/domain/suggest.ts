import { listOf } from './filters'
import { normalize } from './normalize'
import type { FilterList, FilterState, TermId, TermKind, Vocabulary } from './types'

export interface Suggestion {
  id: TermId
  name: string
  kind: TermKind
  /** The synonym that matched, when it is not the display name (e.g. "maida"). */
  matchedSynonym?: string
  /** Which list the term is already in, if any. */
  state: FilterList | null
}

export const SUGGESTION_LIMIT = 8

// Lower is better.
const EXACT = 0
const NAME_PREFIX = 1
const SYNONYM_PREFIX = 2
const WORD_PREFIX = 3

function rankOf(candidate: string, query: string, isName: boolean): number | null {
  if (candidate === query) return EXACT
  if (candidate.startsWith(query)) return isName ? NAME_PREFIX : SYNONYM_PREFIX
  if (candidate.includes(` ${query}`)) return WORD_PREFIX
  return null
}

/**
 * Suggest ingredients and groups whose display name or a synonym starts with
 * the query at the start of any word. Each term appears once.
 */
export function suggest(
  vocabulary: Vocabulary,
  query: string,
  filters: FilterState,
  counts: ReadonlyMap<TermId, number> = new Map(),
  limit = SUGGESTION_LIMIT,
): Suggestion[] {
  const q = normalize(query)
  if (!q) return []

  const scored: { suggestion: Suggestion; rank: number; count: number }[] = []
  for (const term of vocabulary.terms.values()) {
    let best: { rank: number; synonym?: string } | null = null
    const nameRank = rankOf(normalize(term.name), q, true)
    if (nameRank !== null) best = { rank: nameRank }
    for (const syn of term.synonyms) {
      const r = rankOf(normalize(syn), q, false)
      if (r !== null && (best === null || r < best.rank)) best = { rank: r, synonym: syn }
    }
    if (best === null) continue
    scored.push({
      suggestion: {
        id: term.id,
        name: term.name,
        kind: term.kind,
        matchedSynonym: best.synonym,
        state: listOf(filters, term.id),
      },
      rank: best.rank,
      count: counts.get(term.id) ?? 0,
    })
  }

  return scored
    .sort((a, b) => a.rank - b.rank || b.count - a.count || a.suggestion.name.localeCompare(b.suggestion.name))
    .slice(0, limit)
    .map((s) => s.suggestion)
}
