import { FEWER_ADDITIVES, isExcluded, presetOn, QUICK_EXCLUSIONS, toggleExclusion, togglePreset } from '../domain/quickExclusions'
import type { FilterState } from '../domain/types'
import { useCatalog } from './catalogContext'

/**
 * Common exclusions as on/off switches (ingredient-search, "Quick exclusions" and "Fewer additives preset").
 * Each is on whenever its term is in the exclude list, however it got there.
 */
export function QuickExclusions({ filters, setFilters }: { filters: FilterState; setFilters: (next: FilterState) => void }) {
  const { vocabulary } = useCatalog()
  // Only offer what this catalog's vocabulary knows.
  const exclusions = QUICK_EXCLUSIONS.filter((q) => vocabulary.terms.has(q.termId))
  const preset = FEWER_ADDITIVES.termIds.every((t) => vocabulary.terms.has(t))
  if (exclusions.length === 0) return null
  return (
    <section className="quick" aria-labelledby="quick-heading">
      <h2 id="quick-heading" className="section-heading">
        Commonly avoided
      </h2>
      <ul className="quick-list">
        {exclusions.map((q) => (
          <li key={q.id}>
            <button
              type="button"
              className="toggle"
              aria-pressed={isExcluded(filters, q.termId)}
              aria-describedby={`quick-${q.id}`}
              onClick={() => setFilters(toggleExclusion(filters, q.termId))}
            >
              <span className="toggle-mark" aria-hidden="true" />
              {q.label}
            </button>
            <span id={`quick-${q.id}`} className="toggle-reason">
              {q.reason}
            </span>
          </li>
        ))}
      </ul>
      {preset && (
        <div className="preset">
          <button
            type="button"
            className="toggle toggle-preset"
            aria-pressed={presetOn(filters)}
            aria-describedby="preset-fewer-additives"
            onClick={() => setFilters(togglePreset(filters))}
          >
            <span className="toggle-mark" aria-hidden="true" />
            {FEWER_ADDITIVES.label}
          </button>
          <span id="preset-fewer-additives" className="toggle-reason">
            {FEWER_ADDITIVES.description}
          </span>
        </div>
      )}
    </section>
  )
}
