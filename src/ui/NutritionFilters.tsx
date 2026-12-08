import { useState } from 'react'
import { setBound } from '../domain/filters'
import type { FilterState, NutrientBound } from '../domain/types'
import { NUTRIENT_ORDER, NUTRIENT_PRESETS, NUTRIENTS, presetLabel } from './nutrients'

interface Props {
  filters: FilterState
  setFilters: (next: FilterState) => void
}

/** The "Nutrition" section: presets and custom thresholds (ingredient-search, "Nutrient thresholds"). */
export function NutritionFilters({ filters, setFilters }: Props) {
  const active = Object.keys(filters.nutrients ?? {}).length
  return (
    <details className="nutrition-filters">
      <summary>
        Nutrition{active > 0 && <span className="summary-count"> ({active} set)</span>}
      </summary>
      <p className="nutrition-note">Per 100 g, or per 100 ml for drinks. A product whose label doesn't state a nutrient never meets its threshold.</p>
      <ul className="preset-list" aria-label="Nutrition presets">
        {NUTRIENT_PRESETS.map(({ bound, value }) => {
          const on = filters.nutrients?.[bound] === value
          return (
            <li key={bound}>
              <button
                type="button"
                className="toggle"
                aria-pressed={on}
                onClick={() => setFilters(setBound(filters, bound, on ? undefined : value))}
              >
                <span className="toggle-mark" aria-hidden="true" />
                {presetLabel(bound, value)}
              </button>
            </li>
          )
        })}
      </ul>
      <div className="custom-bounds">
        {NUTRIENT_ORDER.map((bound) => (
          <BoundInput
            // Re-mount when the URL value changes, so the field shows it.
            key={`${bound}|${filters.nutrients?.[bound] ?? ''}`}
            bound={bound}
            value={filters.nutrients?.[bound]}
            onCommit={(v) => setFilters(setBound(filters, bound, v))}
          />
        ))}
      </div>
    </details>
  )
}

/** A custom threshold; applied when the field is left or Enter is pressed. Empty removes it. */
function BoundInput({ bound, value, onCommit }: { bound: NutrientBound; value: number | undefined; onCommit: (v: number | undefined) => void }) {
  const n = NUTRIENTS[bound]
  const [draft, setDraft] = useState(value === undefined ? '' : String(value))
  const [invalid, setInvalid] = useState(false)
  const id = `bound-${bound}`
  const commit = () => {
    const text = draft.trim()
    if (text === '') {
      setInvalid(false)
      if (value !== undefined) onCommit(undefined)
      return
    }
    const v = Number(text)
    if (!Number.isFinite(v) || v < 0) {
      setInvalid(true)
      return
    }
    setInvalid(false)
    if (v !== value) onCommit(v)
  }
  return (
    <div className="bound">
      <label htmlFor={id}>
        {n.name} {n.kind === 'min' ? 'at least' : 'at most'} ({n.unit})
      </label>
      <input
        id={id}
        type="text"
        inputMode="decimal"
        autoComplete="off"
        value={draft}
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? `${id}-error` : undefined}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === 'Enter') commit()
        }}
      />
      {invalid && (
        <span id={`${id}-error`} className="bound-error">
          Enter a number, 0 or more.
        </span>
      )}
    </div>
  )
}
