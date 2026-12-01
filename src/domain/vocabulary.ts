import { normalize } from './normalize'
import type { CatalogError, Term, TermId, Vocabulary } from './types'

export interface VocabularyInput {
  ingredients: { id: string; name: string; synonyms?: string[] }[]
  groups: { id: string; name: string; synonyms?: string[]; members: string[]; rationale?: string }[]
}

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/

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

  return { vocabulary: { terms, ingredientLookup, groupsOf }, errors }
}

/** Resolve a name or synonym to an ingredient id (groups are not returned). */
export function resolveIngredient(vocabulary: Vocabulary, name: string): TermId | undefined {
  return vocabulary.ingredientLookup.get(normalize(name))
}
