import { useCallback, useMemo } from 'react'
import { parseFilters, serializeFilters } from '../domain/urlState'
import type { FilterState } from '../domain/types'
import { useCatalog } from './catalogContext'
import { buildHash, navigate, useHashLocation } from './router'

/**
 * Filters live in the URL query string, which is the single source of truth.
 * Edits use `replace`, so the back button does not step through every chip.
 */
export function useFilters(): { filters: FilterState; query: string; setFilters: (next: FilterState) => void } {
  const { vocabulary } = useCatalog()
  const { path, query } = useHashLocation()
  const filters = useMemo(() => parseFilters(query, vocabulary), [query, vocabulary])
  const normalizedQuery = serializeFilters(filters)

  const setFilters = useCallback((next: FilterState) => navigate(buildHash(path, serializeFilters(next)), { replace: true }), [path])

  return { filters, query: normalizedQuery, setFilters }
}
