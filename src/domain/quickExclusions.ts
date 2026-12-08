import data from '../data/curation/quick-exclusions.json'
import { addTerm, removeTerm } from './filters'
import type { FilterState, TermId } from './types'

/** A one-action exclusion (ingredient-search, "Quick exclusions"). */
export interface QuickExclusion {
  id: string
  termId: TermId
  label: string
  reason: string
}

export const QUICK_EXCLUSIONS: readonly QuickExclusion[] = data.exclusions
export const FEWER_ADDITIVES = data.presets['fewer-additives']

/** On whenever the term is in the exclude list, however it got there. */
export function isExcluded(filters: FilterState, termId: TermId): boolean {
  return filters.exclude.includes(termId)
}

export function toggleExclusion(filters: FilterState, termId: TermId): FilterState {
  return isExcluded(filters, termId) ? removeTerm(filters, 'exclude', termId) : addTerm(filters, 'exclude', termId)
}

/** On when all of its groups are excluded. */
export function presetOn(filters: FilterState, termIds: readonly TermId[] = FEWER_ADDITIVES.termIds): boolean {
  return termIds.every((t) => isExcluded(filters, t))
}

/** Switching on excludes every group of the preset; switching off removes all of them. */
export function togglePreset(filters: FilterState, termIds: readonly TermId[] = FEWER_ADDITIVES.termIds): FilterState {
  const on = presetOn(filters, termIds)
  return termIds.reduce((f, t) => (on ? removeTerm(f, 'exclude', t) : addTerm(f, 'exclude', t)), filters)
}
