/** Ask page helpers: limits, example requests and the hand-off to the browse page. */
import { FEWER_ADDITIVES } from '../domain/quickExclusions'
import type { TermId } from '../domain/types'
import { serializeFilters } from '../domain/urlState'
import type { AskFilters } from '../sources/CatalogService'

export const MAX_REQUEST = 500

export const EXAMPLE_REQUESTS = [
  'muesli with low added sugars, high protein and clean ingredients',
  'maida free biscuits',
  'namkeen without palm oil, kam namak',
]

/** Terms the browse page excludes for this interpretation: Avoid plus the "Fewer additives" groups. */
export function excludedTerms(a: AskFilters): TermId[] {
  return [...new Set([...a.avoid, ...(a.fewerAdditives ? FEWER_ADDITIVES.termIds : [])])]
}

/**
 * The browse URL for an interpretation (ask, "Open in Browse"): shelf, include, exclusions and nutrient bounds;
 * recommended order when the request has soft preferences. Prefer, Limit and a diet have no browse filter.
 */
export function browseQuery(a: AskFilters): string {
  const exclude = excludedTerms(a)
  return serializeFilters({
    include: a.include.filter((t) => !exclude.includes(t)),
    exclude,
    ...(a.shelf ? { shelf: a.shelf } : {}),
    ...(Object.keys(a.nutrients).length ? { nutrients: a.nutrients } : {}),
    ...(a.prefer.length || a.limit.length ? { order: 'recommended' as const } : {}),
  })
}
