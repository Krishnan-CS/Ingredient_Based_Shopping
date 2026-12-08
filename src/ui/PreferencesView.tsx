import { useState } from 'react'
import type { TermId } from '../domain/types'
import {
  addToList,
  DIETS,
  GOALS,
  listOfTerm,
  removeFromList,
  type Preferences,
  type ProfileDiet,
  type TermList,
} from '../profile/preferences'
import { useProfile } from '../profile/profileContext'
import { useCatalog } from './catalogContext'
import { IngredientCombobox } from './IngredientCombobox'
import { LoadError } from './LoadError'

const LISTS: { id: TermList; label: string; hint: string; placeholder: string }[] = [
  {
    id: 'avoid',
    label: 'Avoid',
    hint: 'Never recommended: products whose label lists these, declares them as an allergen, or says it may contain them.',
    placeholder: 'e.g. peanuts, gluten',
  },
  { id: 'limit', label: 'Limit', hint: 'Products whose label lists these rank lower.', placeholder: 'e.g. added sugars, palm oil' },
  { id: 'prefer', label: 'Prefer', hint: 'Products whose label lists these rank higher.', placeholder: 'e.g. millets, whole grains' },
]
const LIST_LABEL: Record<TermList, string> = { avoid: 'Avoid', limit: 'Limit', prefer: 'Prefer' }

/** product-browsing, "Preferences screen". */
export function PreferencesView() {
  const profile = useProfile()
  // Kept here, not in the form: saving or deleting remounts the form with the new preferences.
  const [message, setMessage] = useState('')
  return (
    <section className="preferences" aria-labelledby="preferences-heading">
      <a className="back-link" href="#/">
        ← Back to search
      </a>
      <h1 id="preferences-heading" className="detail-name">
        Your preferences
      </h1>
      <p className="section-note">
        Saved anonymously: no name, email or sign-in. This browser keeps a random key to find them again. Recommendations
        use only what you enter here, never what you search for or open.
      </p>
      {profile.status === 'loading' && (
        <p className="status-message" role="status">
          Loading your preferences…
        </p>
      )}
      {profile.status === 'error' && <LoadError onRetry={profile.retry} />}
      {profile.status === 'ready' && (
        <PreferencesForm key={profile.revision} initial={profile.preferences} setMessage={setMessage} />
      )}
      <p className="pref-message" role="status">
        {message}
      </p>
    </section>
  )
}

function PreferencesForm({ initial, setMessage }: { initial: Preferences; setMessage: (message: string) => void }) {
  const profile = useProfile()
  const { vocabulary } = useCatalog()
  const [draft, setDraft] = useState(initial)
  const [saving, setSaving] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const nameOf = (id: TermId) => vocabulary.terms.get(id)?.name ?? id

  const edit = (next: Preferences, note = '') => {
    setDraft(next)
    setMessage(note)
  }

  const add = (list: TermList, id: TermId) => {
    const from = listOfTerm(draft, id)
    const note = from && from !== list ? `${nameOf(id)} moved from ${LIST_LABEL[from]} to ${LIST_LABEL[list]}.` : `${nameOf(id)} added to ${LIST_LABEL[list]}.`
    edit(addToList(draft, list, id), note)
  }

  const save = async () => {
    setSaving(true)
    try {
      await profile.save(draft)
      setMessage('Preferences saved.')
    } catch (e) {
      console.warn('Could not save preferences', e)
      setMessage('Your preferences could not be saved. Please try again.')
    } finally {
      setSaving(false)
    }
  }

  const remove = async () => {
    try {
      await profile.remove()
      setMessage('Your preferences were deleted.')
    } catch (e) {
      console.warn('Could not delete preferences', e)
      setMessage('Your preferences could not be deleted. Please try again.')
      setConfirming(false)
    }
  }

  return (
    <div className="preferences-form">
      <fieldset className="pref-group">
        <legend>Diet</legend>
        <div className="radio-row">
          {[{ id: null, label: 'No diet rule' }, ...DIETS].map((d) => (
            <label key={d.id ?? 'none'} className="choice">
              <input
                type="radio"
                name="diet"
                checked={draft.diet === d.id}
                onChange={() => edit({ ...draft, diet: d.id as ProfileDiet | null })}
              />
              {d.label}
            </label>
          ))}
        </div>
        <p className="pref-hint">Only products whose label shows they fit your diet are recommended.</p>
      </fieldset>

      {LISTS.map((list) => (
        <fieldset key={list.id} className="pref-group">
          <legend>{list.label}</legend>
          <p className="pref-hint">{list.hint}</p>
          <IngredientCombobox
            label={`Add an ingredient or group to ${list.label.toLowerCase()}`}
            placeholder={list.placeholder}
            onPick={(s) => add(list.id, s.id)}
            stateOf={(id) => {
              const where = listOfTerm(draft, id)
              return where && { kind: where, label: LIST_LABEL[where] }
            }}
          />
          {draft[list.id].length > 0 && (
            <ul className="chip-list" aria-label={`${list.label} list`}>
              {draft[list.id].map((id) => (
                <li key={id} className={`chip chip-${list.id}`}>
                  <span className="chip-name">{nameOf(id)}</span>
                  <button
                    type="button"
                    className="chip-remove"
                    aria-label={`Remove ${nameOf(id)} from ${list.label.toLowerCase()}`}
                    onClick={() => edit(removeFromList(draft, list.id, id), `${nameOf(id)} removed from ${list.label}.`)}
                  >
                    <span aria-hidden="true">×</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </fieldset>
      ))}

      <fieldset className="pref-group">
        <legend>Nutrition goals</legend>
        <div className="radio-row">
          {GOALS.map((g) => (
            <label key={g.id} className="choice">
              <input
                type="checkbox"
                checked={draft.nutritionGoals.includes(g.id)}
                onChange={(e) =>
                  edit({
                    ...draft,
                    nutritionGoals: e.target.checked
                      ? [...draft.nutritionGoals, g.id]
                      : draft.nutritionGoals.filter((x) => x !== g.id),
                  })
                }
              />
              {g.label}
            </label>
          ))}
        </div>
        <p className="pref-hint">Judged per 100 g or 100 ml. A nutrient missing from the label counts neither for nor against.</p>
      </fieldset>

      <div className="pref-actions">
        <button type="button" className="button button-primary" onClick={save} disabled={saving}>
          {saving ? 'Saving…' : 'Save preferences'}
        </button>
        {profile.hasPreferences && <a href="#/?order=rec">See products recommended for you</a>}
      </div>

      {profile.token && (
        <div className="pref-delete">
          {confirming ? (
            <div role="group" aria-labelledby="delete-question">
              <p id="delete-question">Delete your preferences? They are removed from the server and this browser forgets them.</p>
              <button type="button" className="button button-danger" onClick={remove}>
                Yes, delete my preferences
              </button>{' '}
              <button type="button" className="button" onClick={() => setConfirming(false)}>
                Cancel
              </button>
            </div>
          ) : (
            <button type="button" className="button" onClick={() => setConfirming(true)}>
              Delete my preferences
            </button>
          )}
        </div>
      )}
    </div>
  )
}
