import { useState } from 'react'
import { addTerm, clearAll, hasFilters, listOf, removeTerm, setBound, setShelf } from '../domain/filters'
import { shelfLabel } from '../domain/shelves'
import type { FilterList, FilterState, NutrientBound } from '../domain/types'
import { useCatalog } from './catalogContext'
import { IngredientCombobox } from './IngredientCombobox'
import { chipLabel, NUTRIENT_ORDER } from './nutrients'

interface Props {
  filters: FilterState
  setFilters: (next: FilterState) => void
}

const LIST_LABEL: Record<FilterList, string> = { include: 'Include', exclude: 'Exclude' }
const GLYPH: Record<FilterList, string> = { include: '+', exclude: '−' }
const STATE_LABEL: Record<FilterList, string> = { include: 'Included', exclude: 'Excluded' }

/** Search box, Include/Exclude choice (defaults to Exclude, the main use case), and chips. */
export function FilterBar({ filters, setFilters }: Props) {
  const [mode, setMode] = useState<FilterList>('exclude')

  return (
    <section className="filter-bar" aria-label="Ingredient filters">
      <div className="filter-row">
        <IngredientCombobox
          onPick={(s) => setFilters(addTerm(filters, mode, s.id))}
          stateOf={(id) => {
            const list = listOf(filters, id)
            return list && { kind: list, label: STATE_LABEL[list] }
          }}
        />
        <div className="segmented" role="group" aria-label="Add picked ingredient to">
          {(['exclude', 'include'] as const).map((list) => (
            <button
              key={list}
              type="button"
              className={`segment segment-${list}`}
              aria-pressed={mode === list}
              onClick={() => setMode(list)}
            >
              <span aria-hidden="true">{GLYPH[list]}</span> {LIST_LABEL[list]}
            </button>
          ))}
        </div>
      </div>
      <ChipLists filters={filters} setFilters={setFilters} />
    </section>
  )
}

function ChipLists({ filters, setFilters }: Props) {
  const { vocabulary } = useCatalog()
  if (!hasFilters(filters)) return null

  const bounds = NUTRIENT_ORDER.filter((b) => filters.nutrients?.[b] !== undefined)
  return (
    <div className="chips">
      {filters.shelf && (
        <div className="chip-group">
          <h2 className="chip-heading">Shelf</h2>
          <ul className="chip-list">
            <RemovableChip
              className="chip-shelf"
              name={shelfLabel(filters.shelf)}
              removeLabel={`Remove shelf ${shelfLabel(filters.shelf)}`}
              onRemove={() => setFilters(setShelf(filters, undefined))}
            />
          </ul>
        </div>
      )}
      {(['include', 'exclude'] as const).map(
        (list) =>
          filters[list].length > 0 && (
            <div key={list} className="chip-group">
              <h2 className="chip-heading">{LIST_LABEL[list]}</h2>
              <ul className="chip-list">
                {filters[list].map((id) => {
                  const name = vocabulary.terms.get(id)?.name ?? id
                  return (
                    <li key={id} className={`chip chip-${list}`}>
                      <span className="chip-glyph" aria-hidden="true">
                        {GLYPH[list]}
                      </span>
                      <span className="chip-name">{name}</span>
                      <button
                        type="button"
                        className="chip-remove"
                        aria-label={`Remove ${name} from ${LIST_LABEL[list].toLowerCase()}`}
                        onClick={() => setFilters(removeTerm(filters, list, id))}
                      >
                        <span aria-hidden="true">×</span>
                      </button>
                    </li>
                  )
                })}
              </ul>
            </div>
          ),
      )}
      {bounds.length > 0 && (
        <div className="chip-group">
          <h2 className="chip-heading">Nutrition</h2>
          <ul className="chip-list">
            {bounds.map((b: NutrientBound) => {
              const label = chipLabel(b, filters.nutrients![b]!)
              return (
                <RemovableChip
                  key={b}
                  className="chip-nutrient"
                  name={label}
                  removeLabel={`Remove ${label}`}
                  onRemove={() => setFilters(setBound(filters, b, undefined))}
                />
              )
            })}
          </ul>
        </div>
      )}
      <button type="button" className="clear-all" onClick={() => setFilters(clearAll(filters))}>
        Clear all
      </button>
    </div>
  )
}

function RemovableChip({
  className,
  name,
  removeLabel,
  onRemove,
}: {
  className: string
  name: string
  removeLabel: string
  onRemove: () => void
}) {
  return (
    <li className={`chip ${className}`}>
      <span className="chip-name">{name}</span>
      <button type="button" className="chip-remove" aria-label={removeLabel} onClick={onRemove}>
        <span aria-hidden="true">×</span>
      </button>
    </li>
  )
}
