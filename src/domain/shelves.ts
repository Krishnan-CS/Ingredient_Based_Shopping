import shelvesJson from '../data/curation/shelves.json'
import type { ShelfId } from './types'

/**
 * Shop-by shelves (spec: shelves). The API assigns them at load (backend/app/domain/shelves.py); this mirror
 * lets the bundled sample have shelves too. shared/test-vectors/shelves.json keeps the two in step.
 */
export interface Shelf {
  id: ShelfId
  label: string
  offTags: ReadonlySet<string>
  nameMatch: RegExp | null
  excludeNameMatch: RegExp | null
}

interface ShelfInput {
  id: string
  label: string
  offTags?: string[]
  nameMatch?: string
  excludeNameMatch?: string
}

/** Whole words, case-insensitive: the same as Python's `\b(?:…)\b` with re.IGNORECASE for these patterns. */
const words = (pattern: string | undefined): RegExp | null => (pattern ? new RegExp(`\\b(?:${pattern})\\b`, 'i') : null)

export function parseShelves(data: { shelves: ShelfInput[] }): Shelf[] {
  return data.shelves.map((s) => ({
    id: s.id,
    label: s.label,
    offTags: new Set(s.offTags ?? []),
    nameMatch: words(s.nameMatch),
    excludeNameMatch: words(s.excludeNameMatch),
  }))
}

export const SHELVES: readonly Shelf[] = parseShelves(shelvesJson)
const BY_ID = new Map(SHELVES.map((s) => [s.id, s]))

export function isShelf(id: string): boolean {
  return BY_ID.has(id)
}

export function shelfLabel(id: ShelfId): string {
  return BY_ID.get(id)?.label ?? id
}

/** Shelf ids a product is on, in shelf order: a tag or name match, unless the name is excluded. */
export function assignShelves(name: string, offCategories: Iterable<string>, shelves: readonly Shelf[] = SHELVES): ShelfId[] {
  const tags = new Set(offCategories)
  return shelves
    .filter((s) => {
      if (s.excludeNameMatch?.test(name)) return false
      return [...s.offTags].some((t) => tags.has(t)) || (s.nameMatch?.test(name) ?? false)
    })
    .map((s) => s.id)
}
