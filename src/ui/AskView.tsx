import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { FEWER_ADDITIVES } from '../domain/quickExclusions'
import { shelfLabel } from '../domain/shelves'
import type { NutrientBound } from '../domain/types'
import { useProfile } from '../profile/profileContext'
import { ProfileLostError } from '../profile/ProfileService'
import { ApiRequestError } from '../sources/apiSource'
import type { AskAnswer, AskFilters, AskResults, CatalogService, PageRequest } from '../sources/CatalogService'
import { useCatalog } from './catalogContext'
import { resultsHref } from './format'
import { chipLabel, NUTRIENT_ORDER, nutrientList } from './nutrients'
import { ProductCard } from './ResultsView'
import { browseQuery, EXAMPLE_REQUESTS, excludedTerms, MAX_REQUEST } from './askFilters'

const PAGE: PageRequest = { limit: 20, offset: 0 }

const DIET_LABEL: Record<NonNullable<AskFilters['diet']>, string> = {
  vegetarian: 'Vegetarian',
  eggetarian: 'Eggetarian',
  vegan: 'Vegan',
  jain: 'Jain',
}

type TermList = 'include' | 'avoid' | 'prefer' | 'limit'
const LIST_LABEL: Record<TermList, string> = { include: 'Must contain', avoid: 'Avoid', prefer: 'Prefer', limit: 'Limit' }
const LIST_CHIP: Record<TermList, string> = { include: 'chip-include', avoid: 'chip-avoid', prefer: 'chip-prefer', limit: 'chip-limit' }

type Status = 'checking' | 'on' | 'off'
type Phase =
  | { kind: 'idle' }
  | { kind: 'asking' }
  | { kind: 'error'; message: string }
  | { kind: 'answered'; answer: AskAnswer; results: 'ready' | 'loading' | 'error'; more: 'idle' | 'loading' | 'error' }

const unavailable = (e: unknown) => e instanceof ApiRequestError && e.status === 503

/** AI search status: off when the service has no Ask, or says so, or cannot say. */
function useAskStatus(service: CatalogService): [Status, (s: Status) => void] {
  const [status, setStatus] = useState<Status>(service.askStatus ? 'checking' : 'off')
  useEffect(() => {
    const askStatus = service.askStatus
    if (!askStatus) return
    const controller = new AbortController()
    askStatus(controller.signal).then(
      (s) => !controller.signal.aborted && setStatus(s.enabled ? 'on' : 'off'),
      (e: unknown) => {
        if (controller.signal.aborted) return
        console.warn('Could not read the AI search status', e)
        setStatus('off')
      },
    )
    return () => controller.abort()
  }, [service])
  return [status, setStatus]
}

/** The Ask page: a request in plain language becomes filters and products (spec: ask). */
export function AskView() {
  const { service, vocabulary } = useCatalog()
  const profile = useProfile()
  const [status, setStatus] = useAskStatus(service)
  const [text, setText] = useState('')
  const [phase, setPhase] = useState<Phase>({ kind: 'idle' })
  const latest = useRef(0)
  const inputId = useId()
  const counterId = useId()
  const nameOf = (id: string) => vocabulary.terms.get(id)?.name ?? id

  /** Call with the profile token; a rejected token is forgotten and the call made without it. */
  async function withProfile<T>(call: (token: string | null) => Promise<T>): Promise<T> {
    try {
      return await call(profile.token)
    } catch (e) {
      if (!(e instanceof ProfileLostError)) throw e
      profile.lost()
      return call(null)
    }
  }

  const failed = (e: unknown, fallback: string) => {
    if (unavailable(e)) setStatus('off')
    else console.warn('Ask request failed', e)
    return fallback
  }

  async function submit(event?: FormEvent) {
    event?.preventDefault()
    const ask = service.ask
    const query = text.trim()
    if (!ask || !query || text.length > MAX_REQUEST) return
    const id = ++latest.current
    setPhase({ kind: 'asking' })
    try {
      const answer = await withProfile((token) => ask(query, token))
      if (id === latest.current) setPhase({ kind: 'answered', answer, results: 'ready', more: 'idle' })
    } catch (e) {
      if (id !== latest.current) return
      const message =
        e instanceof ApiRequestError && e.status === 422
          ? `Please write between 1 and ${MAX_REQUEST} characters.`
          : 'Your request could not be answered. Please try again.'
      setPhase({ kind: 'error', message: failed(e, message) })
    }
  }

  /** Re-run the results for an edited interpretation, without the model. */
  async function edit(interpretation: AskFilters) {
    if (phase.kind !== 'answered' || !service.askResults) return
    const askResults = service.askResults
    const id = ++latest.current
    const previous = phase.answer
    const answer: AskAnswer = { ...previous, interpretation }
    setPhase({ kind: 'answered', answer, results: 'loading', more: 'idle' })
    try {
      const results = await withProfile((token) => askResults(interpretation, PAGE, token))
      if (id === latest.current) setPhase({ kind: 'answered', answer: { ...answer, ...results }, results: 'ready', more: 'idle' })
    } catch (e) {
      if (id !== latest.current) return
      failed(e, '')
      setPhase({ kind: 'answered', answer, results: 'error', more: 'idle' })
    }
  }

  async function showMore() {
    if (phase.kind !== 'answered' || phase.answer.page.nextOffset === null || !service.askResults) return
    const askResults = service.askResults
    const id = latest.current
    const { answer } = phase
    const offset = answer.page.nextOffset
    if (offset === null) return
    setPhase({ ...phase, more: 'loading' })
    try {
      const next: AskResults = await withProfile((token) => askResults(answer.interpretation, { ...PAGE, offset }, token))
      if (id !== latest.current) return
      const page = { ...next.page, items: [...answer.page.items, ...next.page.items] }
      setPhase({ kind: 'answered', answer: { ...answer, page }, results: 'ready', more: 'idle' })
    } catch (e) {
      if (id !== latest.current) return
      failed(e, '')
      setPhase({ kind: 'answered', answer, results: 'ready', more: 'error' })
    }
  }

  if (status === 'off') return <AskOff />

  const remaining = MAX_REQUEST - text.length
  return (
    <section className="ask" aria-labelledby="ask-heading">
      <h1 id="ask-heading" className="detail-name">
        Ask
      </h1>
      <form className="ask-form" onSubmit={submit}>
        <label htmlFor={inputId} className="ask-label">
          Describe what you are looking for
        </label>
        <textarea
          id={inputId}
          className="ask-input"
          rows={3}
          maxLength={MAX_REQUEST}
          value={text}
          aria-describedby={counterId}
          placeholder="For example: maida free biscuits"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              void submit()
            }
          }}
        />
        <div className="ask-row">
          <span id={counterId} className="ask-counter">
            {text.length} of {MAX_REQUEST} characters
            <span className="visually-hidden">{remaining <= 50 ? `, ${remaining} left` : ''}</span>
          </span>
          <button type="submit" className="button ask-submit" disabled={!text.trim() || phase.kind === 'asking'}>
            {phase.kind === 'asking' ? 'Asking…' : 'Ask'}
          </button>
        </div>
        <div className="ask-examples">
          <span className="ask-examples-label">Try:</span>
          {EXAMPLE_REQUESTS.map((example) => (
            <button key={example} type="button" className="ask-example" onClick={() => setText(example)}>
              {example}
            </button>
          ))}
        </div>
        <p className="ask-privacy">
          Your request is read by a model running on this app’s own server. It is not saved or logged.
        </p>
      </form>

      <div aria-live="polite" aria-atomic="false">
        {phase.kind === 'asking' && <p className="ask-status">Working out what you mean…</p>}
        {phase.kind === 'error' && (
          <p role="alert" className="ask-error">
            {phase.message}
          </p>
        )}
      </div>

      {phase.kind === 'answered' && (
        <>
          <Understood answer={phase.answer} nameOf={nameOf} onEdit={edit} />
          <AskResultsList
            answer={phase.answer}
            state={phase.results}
            more={phase.more}
            nameOf={nameOf}
            onRetry={() => void edit(phase.answer.interpretation)}
            onMore={() => void showMore()}
          />
        </>
      )}
    </section>
  )
}

function AskOff() {
  return (
    <section className="ask" aria-labelledby="ask-heading">
      <h1 id="ask-heading" className="detail-name">
        Ask
      </h1>
      <div className="ask-off" role="status">
        <p className="empty-title">AI search is off right now.</p>
        <p>
          When it is on, you can describe what you want, such as “muesli with low added sugars and high protein”, and
          the filters are set for you.
        </p>
        <p>
          <a href="#/" className="button">
            Browse products
          </a>{' '}
          and set the filters yourself in the meantime.
        </p>
      </div>
    </section>
  )
}

/** "Here's what I understood": removable chips by kind, what was not understood, and the saved-preferences note. */
function Understood({ answer, nameOf, onEdit }: { answer: AskAnswer; nameOf: (id: string) => string; onEdit: (a: AskFilters) => void }) {
  const a = answer.interpretation
  const bounds = NUTRIENT_ORDER.filter((b) => a.nutrients[b] !== undefined)
  const empty = !a.shelf && !a.include.length && !a.avoid.length && !a.prefer.length && !a.limit.length && !bounds.length && !a.diet && !a.fewerAdditives
  const dropped = [a.prefer.length ? 'Prefer' : '', a.limit.length ? 'Limit' : '', a.diet ? 'the diet' : ''].filter(Boolean)
  const withoutBound = (b: NutrientBound) => {
    const nutrients = { ...a.nutrients }
    delete nutrients[b]
    return { ...a, nutrients }
  }

  return (
    <section className="ask-understood" aria-labelledby="understood-heading">
      <h2 id="understood-heading" className="ask-heading">
        Here’s what I understood
      </h2>
      {empty ? (
        <p className="ask-note">Nothing in the request matched a filter, so every product is shown.</p>
      ) : (
        <div className="chips">
          {a.shelf && (
            <ChipGroup heading="Shelf">
              <Chip className="chip-shelf" name={shelfLabel(a.shelf)} onRemove={() => onEdit({ ...a, shelf: null })} />
            </ChipGroup>
          )}
          {(['include', 'avoid', 'prefer', 'limit'] as const).map(
            (list) =>
              a[list].length > 0 && (
                <ChipGroup key={list} heading={LIST_LABEL[list]}>
                  {a[list].map((id) => (
                    <Chip
                      key={id}
                      className={LIST_CHIP[list]}
                      name={nameOf(id)}
                      removeLabel={`Remove ${nameOf(id)} from ${LIST_LABEL[list].toLowerCase()}`}
                      onRemove={() => onEdit({ ...a, [list]: a[list].filter((x) => x !== id) })}
                    />
                  ))}
                </ChipGroup>
              ),
          )}
          {bounds.length > 0 && (
            <ChipGroup heading="Nutrition">
              {bounds.map((b) => (
                <Chip key={b} className="chip-nutrient" name={chipLabel(b, a.nutrients[b]!)} onRemove={() => onEdit(withoutBound(b))} />
              ))}
            </ChipGroup>
          )}
          {a.diet && (
            <ChipGroup heading="Diet">
              <Chip className="chip-shelf" name={DIET_LABEL[a.diet]} onRemove={() => onEdit({ ...a, diet: null })} />
            </ChipGroup>
          )}
          {a.fewerAdditives && (
            <ChipGroup heading="Additives">
              <Chip className="chip-avoid" name={FEWER_ADDITIVES.label} onRemove={() => onEdit({ ...a, fewerAdditives: false })} />
            </ChipGroup>
          )}
        </div>
      )}
      {answer.notUnderstood.length > 0 && (
        <p className="ask-not-understood">
          <strong>Not understood:</strong> {answer.notUnderstood.join(', ')}. These parts weren’t used.
        </p>
      )}
      {answer.savedPreferencesApplied && (
        <p className="ask-note">
          Your saved diet and avoided ingredients also apply. <a href="#/preferences">Review your preferences</a>
        </p>
      )}
      <p className="ask-browse">
        <a href={resultsHref(browseQuery(a))} className="button">
          Open in Browse
        </a>
        {dropped.length > 0 && (
          <span className="ask-note">
            {' '}
            Browse has no {dropped.join(', ').replace(/, ([^,]*)$/, ' or $1')} filter, so {dropped.length === 1 ? 'it isn’t' : 'they aren’t'}{' '}
            carried over; Browse orders by your saved preferences instead.
          </span>
        )}
      </p>
    </section>
  )
}

function ChipGroup({ heading, children }: { heading: string; children: ReactNode }) {
  return (
    <div className="chip-group">
      <h3 className="chip-heading">{heading}</h3>
      <ul className="chip-list">{children}</ul>
    </div>
  )
}

function Chip({ className, name, removeLabel, onRemove }: { className: string; name: string; removeLabel?: string; onRemove: () => void }) {
  return (
    <li className={`chip ${className}`}>
      <span className="chip-name">{name}</span>
      <button type="button" className="chip-remove" aria-label={removeLabel ?? `Remove ${name}`} onClick={onRemove}>
        <span aria-hidden="true">×</span>
      </button>
    </li>
  )
}

function AskResultsList({
  answer,
  state,
  more,
  nameOf,
  onRetry,
  onMore,
}: {
  answer: AskAnswer
  state: 'ready' | 'loading' | 'error'
  more: 'idle' | 'loading' | 'error'
  nameOf: (id: string) => string
  onRetry: () => void
  onMore: () => void
}) {
  const { page, recommended, interpretation } = answer
  const query = browseQuery(interpretation)
  const excluded = excludedTerms(interpretation).map(nameOf)
  const bounds = NUTRIENT_ORDER.filter((b) => interpretation.nutrients[b] !== undefined)
  return (
    <section className="results" aria-labelledby="ask-results-count" aria-busy={state === 'loading'}>
      <p id="ask-results-count" className="results-count" aria-live="polite" aria-atomic="true">
        {state === 'loading'
          ? 'Loading products…'
          : state === 'error'
            ? 'Products could not be loaded'
            : `${page.total} ${page.total === 1 ? 'product' : 'products'}${recommended ? ', recommended first' : ''}`}
      </p>
      {state === 'error' && (
        <button type="button" className="button" onClick={onRetry}>
          Try again
        </button>
      )}
      {state === 'ready' && (
        <>
          {recommended && page.leftOut !== undefined && page.leftOut > 0 && (
            <p className="left-out">
              {page.leftOut} matching {page.leftOut === 1 ? 'product was' : 'products were'} left out because{' '}
              {page.leftOut === 1 ? 'its label is' : 'their labels are'} incomplete or break a rule.
            </p>
          )}
          {page.leftOutNutrition !== undefined && page.leftOutNutrition > 0 && (
            <p className="left-out left-out-nutrition">
              {page.leftOutNutrition} {page.leftOutNutrition === 1 ? 'product was' : 'products were'} left out because{' '}
              {page.leftOutNutrition === 1 ? 'its label doesn’t' : 'their labels don’t'} state {nutrientList(bounds)}.
            </p>
          )}
          {page.items.length === 0 ? (
            <p className="empty-title">No products match. Remove a chip above to widen the search.</p>
          ) : (
            <ul className="result-grid">
              {page.items.map((p) => (
                <li key={p.id}>
                  <ProductCard product={p} query={query} excluded={excluded} />
                </li>
              ))}
            </ul>
          )}
          {page.nextOffset !== null && (
            <div className="show-more">
              <p className="show-more-count">
                Showing {page.items.length} of {page.total}
              </p>
              <button type="button" className="button" onClick={onMore} disabled={more === 'loading'}>
                {more === 'loading' ? 'Loading more…' : 'Show more'}
              </button>
              {more === 'error' && (
                <p role="alert" className="show-more-error">
                  More products could not be loaded. Please try again.
                </p>
              )}
            </div>
          )}
        </>
      )}
    </section>
  )
}
