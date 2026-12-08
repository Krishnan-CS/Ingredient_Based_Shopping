import { useId, useMemo, useState, type KeyboardEvent } from 'react'
import { EMPTY_FILTERS } from '../domain/filters'
import { suggest, type Suggestion } from '../domain/suggest'
import type { TermId } from '../domain/types'
import { useCatalog } from './catalogContext'

/** Which list a suggested term is already in, as a badge: `kind` styles it, `label` is its text. */
export interface TermState {
  kind: string
  label: string
}

interface Props {
  onPick: (s: Suggestion) => void
  stateOf: (id: TermId) => TermState | null
  /** Accessible name of the search box. */
  label?: string
  placeholder?: string
}

/**
 * Ingredient search box with suggestions, following the ARIA combobox pattern
 * (list autocomplete, arrow keys to move, Enter to pick, Escape to close).
 * Only suggested terms can be picked; free text is never added.
 */
export function IngredientCombobox({
  onPick,
  stateOf,
  label = 'Ingredient',
  placeholder = 'Search an ingredient, e.g. palm oil, maida',
}: Props) {
  const { vocabulary, counts } = useCatalog()
  const [query, setQuery] = useState('')
  const [active, setActive] = useState(0)
  const [open, setOpen] = useState(false)
  const id = useId()
  const listId = `${id}-list`

  const suggestions = useMemo(() => suggest(vocabulary, query, EMPTY_FILTERS, counts), [vocabulary, query, counts])
  const hasQuery = query.trim().length > 0
  const expanded = open && suggestions.length > 0
  const activeIndex = Math.min(active, suggestions.length - 1)

  const pick = (s: Suggestion) => {
    onPick(s)
    setQuery('')
    setActive(0)
    setOpen(false)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setOpen(true)
      if (suggestions.length) setActive((activeIndex + 1) % suggestions.length)
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setOpen(true)
      if (suggestions.length) setActive((activeIndex - 1 + suggestions.length) % suggestions.length)
    } else if (e.key === 'Enter') {
      if (expanded && suggestions[activeIndex]) {
        e.preventDefault()
        pick(suggestions[activeIndex])
      }
    } else if (e.key === 'Escape') {
      if (open) setOpen(false)
      else setQuery('')
    }
  }

  return (
    <div className="combobox">
      <label htmlFor={`${id}-input`} className="visually-hidden">
        {label}
      </label>
      <input
        id={`${id}-input`}
        className="combobox-input"
        type="text"
        role="combobox"
        placeholder={placeholder}
        autoComplete="off"
        spellCheck={false}
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={listId}
        aria-activedescendant={expanded ? `${id}-opt-${activeIndex}` : undefined}
        value={query}
        onChange={(e) => {
          setQuery(e.target.value)
          setActive(0)
          setOpen(true)
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={onKeyDown}
      />
      <ul id={listId} role="listbox" aria-label="Ingredient suggestions" className="combobox-list" hidden={!expanded}>
        {suggestions.map((s, i) => (
          <li
            key={s.id}
            id={`${id}-opt-${i}`}
            role="option"
            aria-selected={i === activeIndex}
            className="combobox-option"
            // mousedown, so the pick happens before the input loses focus
            onMouseDown={(e) => {
              e.preventDefault()
              pick(s)
            }}
            onMouseMove={() => setActive(i)}
          >
            <span className="option-name">
              {s.name}
              {s.matchedSynonym && <span className="option-synonym"> — {s.matchedSynonym}</span>}
            </span>
            {s.kind === 'group' && <span className="badge badge-group">group</span>}
            <StateBadge state={stateOf(s.id)} />
          </li>
        ))}
      </ul>
      <p className="combobox-hint" role="status">
        {hasQuery && suggestions.length === 0 ? `No matching ingredient for “${query.trim()}”.` : ''}
      </p>
    </div>
  )
}

function StateBadge({ state }: { state: TermState | null }) {
  return state && <span className={`badge badge-${state.kind}`}>{state.label}</span>
}
