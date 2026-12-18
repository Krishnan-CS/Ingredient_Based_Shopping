import { normalize } from './normalize'
import type { CatalogError, Term, TermId, Vocabulary } from './types'

export interface VocabularyInput {
  ingredients: {
    id: string
    name: string
    synonyms?: string[]
    offIds?: string[]
    offAllergenIds?: string[]
    /** Diets this ingredient may rule out ("no" always, "maybe" depending on source): additives, and hand-written foods whose recipe or source varies. Used by the backend's diet rules. */
    dietOrigin?: Record<string, string | undefined>
    /** A hand-written term (chocolate, taurine): its dietOrigin counts only when the label lists no parts. */
    handWritten?: boolean
    /** Plainer ingredients this one also counts as: "Hydrogenated palm oil" is palm oil too. */
    countsAs?: string[]
  }[]
  groups: {
    id: string
    name: string
    synonyms?: string[]
    members: string[]
    rationale?: string
    offIds?: string[]
    offAllergenIds?: string[]
  }[]
  /** Broad Open Food Facts taxonomy parents never used to resolve an entry (used by the backend importer). */
  offStopList?: string[]
}

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/
const OFF_ID = /^[a-z]{2,3}:\S+$/

/**
 * Open Food Facts taxonomy ids and allergen tags must each point to exactly one term.
 * Only the backend importer resolves through them; validation is mirrored here so both sides agree.
 */
function checkOffIds(input: VocabularyInput, errors: CatalogError[]) {
  const offOwner = new Map<string, string>()
  const allergenOwner = new Map<string, string>()
  const check = (owner: Map<string, string>, label: string, termId: string, ids: string[] | undefined) => {
    for (const offId of ids ?? []) {
      if (!OFF_ID.test(offId)) {
        errors.push({ message: `${label} "${offId}" on "${termId}" is not of the form "en:name"` })
        continue
      }
      const existing = owner.get(offId)
      if (existing !== undefined && existing !== termId) {
        errors.push({ message: `${label} "${offId}" maps to both "${existing}" and "${termId}"` })
        continue
      }
      owner.set(offId, termId)
    }
  }
  const seen = new Set<string>()
  for (const t of [...input.ingredients, ...input.groups]) {
    if (seen.has(t.id)) continue // duplicate slugs are reported elsewhere
    seen.add(t.id)
    if ('members' in t && t.offIds?.length) {
      errors.push({ message: `Group "${t.id}" lists taxonomy ids; only ingredients may` })
    } else {
      check(offOwner, 'Taxonomy id', t.id, t.offIds)
    }
    check(allergenOwner, 'Allergen tag', t.id, t.offAllergenIds)
  }
}

/**
 * Build lookup structures from the vocabulary JSON. Ingredients and groups
 * share one slug namespace. Returns every problem found rather than stopping
 * at the first.
 */
export function buildVocabulary(input: VocabularyInput): { vocabulary: Vocabulary; errors: CatalogError[] } {
  const errors: CatalogError[] = []
  const terms = new Map<TermId, Term>()

  const addTerm = (term: Term) => {
    if (!SLUG.test(term.id)) {
      errors.push({ message: `Vocabulary id "${term.id}" is not a lowercase-hyphenated slug` })
    }
    if (terms.has(term.id)) {
      errors.push({ message: `Vocabulary id "${term.id}" is used more than once` })
      return
    }
    terms.set(term.id, term)
  }

  for (const i of input.ingredients) {
    addTerm({ id: i.id, name: i.name, kind: 'ingredient', synonyms: i.synonyms ?? [], members: [] })
  }
  for (const g of input.groups) {
    addTerm({
      id: g.id,
      name: g.name,
      kind: 'group',
      synonyms: g.synonyms ?? [],
      members: g.members,
      rationale: g.rationale,
    })
  }

  // Every name and synonym (of ingredients and groups) must point to exactly one term,
  // so a name typed in the search box or printed on a label is never ambiguous.
  const owner = new Map<string, TermId>()
  const ingredientLookup = new Map<string, TermId>()
  for (const term of terms.values()) {
    for (const name of [term.name, ...term.synonyms]) {
      const key = normalize(name)
      if (!key) continue
      const existing = owner.get(key)
      if (existing && existing !== term.id) {
        errors.push({ message: `Synonym "${name}" maps to both "${existing}" and "${term.id}"` })
        continue
      }
      owner.set(key, term.id)
      if (term.kind === 'ingredient') ingredientLookup.set(key, term.id)
    }
  }

  const groupsOf = new Map<TermId, TermId[]>()
  for (const term of terms.values()) {
    if (term.kind !== 'group') continue
    if (term.members.length === 0) {
      errors.push({ message: `Group "${term.id}" has no members` })
    }
    for (const m of term.members) {
      const member = terms.get(m)
      if (!member || member.kind !== 'ingredient') {
        errors.push({ message: `Group "${term.id}" lists "${m}", which is not a known ingredient` })
        continue
      }
      groupsOf.set(m, [...(groupsOf.get(m) ?? []), term.id])
    }
  }

  // "Hydrogenated palm oil" counts as palm oil too, with palm oil's groups: one label entry, both terms.
  for (const i of input.ingredients) {
    for (const other of i.countsAs ?? []) {
      if (terms.get(other)?.kind !== 'ingredient') {
        errors.push({ message: `"${i.id}" counts as "${other}", which is not a known ingredient` })
        continue
      }
      const own = groupsOf.get(i.id) ?? []
      for (const t of [other, ...(groupsOf.get(other) ?? [])]) if (!own.includes(t)) own.push(t)
      groupsOf.set(i.id, own)
    }
  }

  checkOffIds(input, errors)

  return { vocabulary: { terms, ingredientLookup, groupsOf }, errors }
}

/** Resolve a name or synonym to an ingredient id (groups are not returned). */
export function resolveIngredient(vocabulary: Vocabulary, name: string): TermId | undefined {
  return vocabulary.ingredientLookup.get(normalize(name))
}
