/**
 * A stand-in for the catalog API behind a stubbed fetch, so App tests run the real apiService and profile client.
 * Name order filters and pages like the server; recommended order, fit and alternatives come from the test's
 * configuration (the backend tests check how the server computes them).
 */
import { vi } from 'vitest'
import type { components } from '../api/schema'
import { leftOutForNutrition, NUTRIENT_BOUNDS, passesNutrients } from '../domain/match'
import { FEWER_ADDITIVES } from '../domain/quickExclusions'
import { SHELVES } from '../domain/shelves'
import type { NutrientBound, NutrientBounds } from '../domain/types'
import { apiProduct } from './apiFixtures'
import { testVocabulary } from './fixtures'
import type { VocabularyInput } from '../domain/vocabulary'

type ApiProduct = components['schemas']['Product']
type ApiPreferences = components['schemas']['Preferences']
type ApiReason = components['schemas']['Reason']
type ApiFit = components['schemas']['Fit']
type ApiAskFilters = components['schemas']['AskFilters']

export function item(id: string, extra: Partial<ApiProduct> = {}): ApiProduct {
  return { ...apiProduct, id, name: `Product ${id}`, ...extra }
}

export interface FakeApiConfig {
  products: ApiProduct[]
  /** The vocabulary served; the shared fixture vocabulary by default. */
  vocabulary?: VocabularyInput
  /** Saved profiles by token. */
  profiles?: Record<string, ApiPreferences>
  /** Recommended order: the eligible products, best first, each with its reasons. */
  ranked?: { id: string; reasons: string[] }[]
  fit?: Record<string, ApiFit>
  alternatives?: Record<string, { id: string; reasons: string[] }[]>
  /** AI search: off unless given. `answer` is the model's interpretation for every request; 'unavailable' gives 503. */
  ask?: {
    enabled: boolean
    answer?: { interpretation: ApiAskFilters; notUnderstood?: string[] } | 'unavailable'
    savedPreferencesApplied?: boolean
  }
}

const reason = (text: string): ApiReason => ({ kind: 'goal-met', text })
const json = (body: unknown, status = 200) =>
  status === 204 ? new Response(null, { status }) : Response.json(body, { status })
const problem = (status: number, code: string, detail: string) => json({ status, code, detail }, status)

export function fakeApi(config: FakeApiConfig) {
  const profiles = new Map(Object.entries(config.profiles ?? {}))
  const requests: URL[] = []
  /** Parsed JSON bodies of POST requests, by path. */
  const posted: { path: string; body: unknown }[] = []
  const byId = new Map(config.products.map((p) => [p.id, p]))
  const hasPrefs = (p: ApiPreferences) =>
    (p.diet && p.diet !== 'none') || [p.avoid, p.limit, p.prefer, p.nutritionGoals].some((l) => l && l.length > 0)

  function search(q: { inc: string[]; exc: string[]; shelf: string | null; complete: boolean; bounds: NutrientBounds }) {
    const filtering = q.inc.length > 0 || q.exc.length > 0
    const others = config.products.filter(
      (p) =>
        (!filtering || p.labelStatus !== 'missing') &&
        q.inc.every((t) => p.composition.includes(t)) &&
        !q.exc.some((t) => p.composition.includes(t)) &&
        (!q.complete || p.labelStatus === 'complete') &&
        (q.shelf === null || p.shelves.includes(q.shelf)),
    )
    const matches = others.filter((p) => passesNutrients(p.nutrition, q.bounds)).sort((a, b) => a.name.localeCompare(b.name))
    const leftOutNutrition = Object.keys(q.bounds).length ? others.filter((p) => leftOutForNutrition(p.nutrition, q.bounds)).length : null
    return { matches, leftOutNutrition }
  }

  /** Ask results in name order (the backend tests check the real ordering). */
  function askResults(a: ApiAskFilters, limit: number, offset: number) {
    const exc = [...(a.avoid ?? []), ...(a.fewerAdditives ? FEWER_ADDITIVES.termIds : [])]
    const { matches, leftOutNutrition } = search({
      inc: a.include ?? [],
      exc,
      shelf: a.shelf ?? null,
      complete: false,
      bounds: (a.nutrients ?? {}) as NutrientBounds,
    })
    const next = offset + limit
    return {
      recommended: false,
      savedPreferencesApplied: config.ask?.savedPreferencesApplied ?? false,
      results: {
        items: matches.slice(offset, next),
        total: matches.length,
        limit,
        offset,
        nextOffset: next < matches.length ? next : null,
        ignoredTerms: [],
        leftOutNutrition,
      },
    }
  }

  const handler = async (input: string, init: RequestInit = {}) => {
    const url = new URL(input, 'http://localhost')
    requests.push(url)
    const method = init.method ?? 'GET'
    const auth = (init.headers as Record<string, string> | undefined)?.Authorization
    const token = auth?.replace(/^Bearer /, '')
    const path = url.pathname.replace(/^\/api\/v1/, '')
    if (token !== undefined && !profiles.has(token)) return problem(401, 'unauthorized', 'A valid profile token is required.')
    const prefs = token ? profiles.get(token)! : null

    if (method === 'POST' && init.body) posted.push({ path, body: JSON.parse(init.body as string) })
    if (path === '/ask/status') return json({ enabled: config.ask?.enabled ?? false, model: config.ask?.enabled ? 'fake' : null })
    if (path === '/ask') {
      const answer = config.ask?.answer
      if (!config.ask?.enabled || !answer || answer === 'unavailable') {
        return problem(503, 'ask-unavailable', 'AI search is unavailable right now.')
      }
      return json({ ...askResults(answer.interpretation, 20, 0), interpretation: answer.interpretation, notUnderstood: answer.notUnderstood ?? [] })
    }
    if (path === '/ask/results') {
      if (config.ask?.answer === 'unavailable') return problem(503, 'ask-unavailable', 'AI search is unavailable right now.')
      const body = JSON.parse(init.body as string) as { interpretation: ApiAskFilters; limit: number; offset: number }
      return json(askResults(body.interpretation, body.limit, body.offset))
    }
    if (path === '/vocabulary') {
      return json({
        ingredients: (config.vocabulary ?? testVocabulary).ingredients.map((i) => ({ synonyms: [], ...i })),
        groups: (config.vocabulary ?? testVocabulary).groups.map((g) => ({ synonyms: [], rationale: null, ...g })),
        counts: {},
      })
    }
    if (path === '/profiles' && method === 'POST') {
      const t = `p${profiles.size + 1}.secret`
      profiles.set(t, {})
      return json({ id: t.split('.')[0], token: t, preferences: {} }, 201)
    }
    if (path === '/profiles/me') {
      if (method === 'PUT') profiles.set(token!, JSON.parse(init.body as string) as ApiPreferences)
      if (method === 'DELETE') {
        profiles.delete(token!)
        return json(null, 204)
      }
      return json({ id: 'p', preferences: profiles.get(token!), createdAt: '', updatedAt: '' })
    }
    if (path === '/shelves') {
      return json({
        shelves: SHELVES.map((s) => {
          const on = config.products.filter((p) => p.shelves.includes(s.id))
          return { id: s.id, name: s.label, products: on.length, complete: on.filter((p) => p.labelStatus === 'complete').length }
        }),
      })
    }
    if (path === '/products') {
      const bounds: NutrientBounds = {}
      for (const name of Object.keys(NUTRIENT_BOUNDS) as NutrientBound[]) {
        const value = url.searchParams.get(name)
        if (value !== null) bounds[name] = Number(value)
      }
      const { matches, leftOutNutrition } = search({
        inc: url.searchParams.get('in')?.split(',') ?? [],
        exc: url.searchParams.get('ex')?.split(',') ?? [],
        shelf: url.searchParams.get('shelf'),
        complete: url.searchParams.get('complete') === '1',
        bounds,
      })
      const limit = Number(url.searchParams.get('limit'))
      const offset = Number(url.searchParams.get('offset'))
      let items: ApiProduct[] = matches
      let leftOut: number | null = null
      if (url.searchParams.get('order') === 'recommended') {
        if (!prefs || !hasPrefs(prefs)) return problem(409, 'preferences-required', 'Set your preferences first.')
        const ids = new Set(matches.map((p) => p.id))
        const ranked = (config.ranked ?? []).filter((r) => ids.has(r.id))
        items = ranked.map((r, i) => ({ ...byId.get(r.id)!, recommendation: { score: 10 - i, reasons: r.reasons.map(reason) } }))
        leftOut = matches.length - items.length
      }
      const next = offset + limit
      return json({
        items: items.slice(offset, next),
        total: items.length,
        limit,
        offset,
        nextOffset: next < items.length ? next : null,
        ignoredTerms: [],
        leftOut,
        leftOutNutrition,
      })
    }
    const alt = /^\/products\/([^/]+)\/alternatives$/.exec(path)
    if (alt) {
      if (!prefs || !hasPrefs(prefs)) return problem(409, 'preferences-required', 'Set your preferences first.')
      const list = config.alternatives?.[decodeURIComponent(alt[1])] ?? []
      return json({
        items: list.map((a, i) => ({ ...byId.get(a.id)!, recommendation: { score: 10 - i, reasons: a.reasons.map(reason) } })),
        viewedEligible: false,
        viewedScore: null,
      })
    }
    const one = /^\/products\/([^/]+)$/.exec(path)
    if (one) {
      const p = byId.get(decodeURIComponent(one[1]))
      if (!p) return problem(404, 'product-not-found', 'No product')
      return json({ ...p, fit: prefs && hasPrefs(prefs) ? (config.fit?.[p.id] ?? { eligible: true, brokenRules: [] }) : null })
    }
    return problem(404, 'not-found', path)
  }
  vi.stubGlobal('fetch', vi.fn(handler))
  return { requests, profiles, posted }
}
