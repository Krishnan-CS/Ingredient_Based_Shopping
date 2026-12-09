import { NUTRIENT_BOUNDS } from '../domain/match'
import { buildVocabulary } from '../domain/vocabulary'
import type { DietMark, FilterState, IndexedProduct, NutrientBound, Product } from '../domain/types'
import type { components } from '../api/schema'
import type {
  Alternatives,
  AskAnswer,
  AskFilters,
  AskResults,
  AskStatus,
  CatalogService,
  ProductPage,
  ProductView,
  ResultItem,
  ShelfSummary,
} from './CatalogService'
import { ProfileLostError } from '../profile/ProfileService'

type ApiProduct = components['schemas']['Product']
type ApiProductPage = components['schemas']['ProductPage']
type ApiVocabulary = components['schemas']['VocabularyResponse']
type ApiAlternatives = components['schemas']['Alternatives']
type ApiReason = components['schemas']['Reason']
type ApiShelves = components['schemas']['ShelvesResponse']
type ApiAskFilters = components['schemas']['AskFilters']
type ApiAskResponse = components['schemas']['AskResponse']
type ApiAskResults = components['schemas']['AskResults']

/** Base URL of the catalog API. The page's own origin by default: the dev server and nginx proxy /api. */
export const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api/v1'

/** A failed API call. `status` is 0 when the server could not be reached at all. */
export class ApiRequestError extends Error {
  status: number
  /** The problem's machine-readable code, e.g. "preferences-required". */
  code?: string
  constructor(status: number, message: string, code?: string) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
    this.code = code
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  /** A profile token, sent as `Authorization: Bearer <token>`. */
  token?: string | null
  signal?: AbortSignal
}

/** Call the API and parse its JSON. A 204 resolves to undefined. */
export async function requestJson<T>(path: string, { method = 'GET', body, token, signal }: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      signal,
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiRequestError(0, 'The catalog service could not be reached.')
  }
  if (!res.ok) {
    const problem = (await res.json().catch(() => null)) as { detail?: string; code?: string } | null
    throw new ApiRequestError(res.status, problem?.detail ?? `Request failed with status ${res.status}.`, problem?.code)
  }
  return (res.status === 204 ? undefined : await res.json()) as T
}

const getJson = <T,>(path: string, signal?: AbortSignal) => requestJson<T>(path, { signal })

/** API records use null for "not given"; the domain types use absent fields. Unknown nutrients stay null. */
export function toProduct(p: ApiProduct): IndexedProduct {
  const product: Product = {
    id: p.id,
    name: p.name,
    brand: p.brand,
    category: p.category,
    ...(p.netQuantity ? { netQuantity: p.netQuantity } : {}),
    ...(p.gtin ? { gtin: p.gtin } : {}),
    ...(p.provenance ? { provenance: p.provenance } : {}),
    ingredients: p.ingredients,
    // The sample catalog always has the core nutrients; null is kept (and shown as "—") if one is missing.
    nutrition: p.nutrition as Product['nutrition'],
    offers: p.offers.map((o) => ({
      source: o.source,
      priceInr: o.priceInr,
      ...(o.mrpInr != null ? { mrpInr: o.mrpInr } : {}),
      ...(o.url != null ? { url: o.url } : {}),
      ...(o.available != null ? { available: o.available } : {}),
      ...(o.updatedAt != null ? { updatedAt: o.updatedAt } : {}),
    })),
    ...(p.notes ? { notes: p.notes } : {}),
    labelStatus: p.labelStatus,
    nutritionComplete: p.nutritionComplete,
    allergens: p.allergens,
    traces: p.traces,
    diets: p.diets,
    ...(p.novaGroup != null ? { novaGroup: p.novaGroup } : {}),
    shelves: p.shelves,
    dietMarks: p.dietMarks.filter((m): m is DietMark => DIET_MARKS.has(m)),
  }
  // The server has already applied text hits; the browser never filters API results again.
  return { ...product, composition: new Set(p.composition), textHits: new Set() }
}

const DIET_MARKS = new Set<string>(['vegetarian', 'non-vegetarian', 'vegan'] satisfies DietMark[])

/** Drop null fields of a reason or broken rule. */
function compact<T extends object>(o: T): { [K in keyof T]: Exclude<T[K], null> } {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null)) as { [K in keyof T]: Exclude<T[K], null> }
}

function toResultItem(p: ApiProduct): ResultItem {
  const item: ResultItem = toProduct(p)
  if (p.recommendation) {
    item.recommendation = { score: p.recommendation.score, reasons: p.recommendation.reasons.map((r: ApiReason) => compact(r)) }
  }
  return item
}

/** A 401 on a call that sent a token means the profile is gone: the caller forgets it. */
export async function withToken<T>(call: () => Promise<T>): Promise<T> {
  try {
    return await call()
  } catch (e) {
    if (e instanceof ApiRequestError && e.status === 401) throw new ProfileLostError()
    throw e
  }
}

function filterParams(filters: FilterState, limit: number, offset: number): URLSearchParams {
  const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
  if (filters.include.length) params.set('in', filters.include.join(','))
  if (filters.exclude.length) params.set('ex', filters.exclude.join(','))
  if (filters.completeOnly) params.set('complete', '1')
  if (filters.shelf) params.set('shelf', filters.shelf)
  for (const name of Object.keys(NUTRIENT_BOUNDS) as NutrientBound[]) {
    const value = filters.nutrients?.[name]
    if (value !== undefined) params.set(name, String(value))
  }
  return params
}

function toPage(body: ApiProductPage): ProductPage {
  return {
    items: body.items.map(toResultItem),
    total: body.total,
    nextOffset: body.nextOffset,
    ...(body.leftOut != null ? { leftOut: body.leftOut } : {}),
    ...(body.leftOutNutrition != null ? { leftOutNutrition: body.leftOutNutrition } : {}),
  }
}

function toAskFilters(a: ApiAskFilters): AskFilters {
  return {
    shelf: a.shelf ?? null,
    include: a.include ?? [],
    avoid: a.avoid ?? [],
    prefer: a.prefer ?? [],
    limit: a.limit ?? [],
    nutrients: (a.nutrients ?? {}) as AskFilters['nutrients'],
    diet: a.diet ?? null,
    fewerAdditives: a.fewerAdditives,
  }
}

function toAskResults(body: ApiAskResults): AskResults {
  return { page: toPage(body.results), recommended: body.recommended, savedPreferencesApplied: body.savedPreferencesApplied }
}

export const apiService: CatalogService = {
  id: 'api',
  async loadVocabulary(signal) {
    const body = await getJson<ApiVocabulary>('/vocabulary', signal)
    const { vocabulary, errors } = buildVocabulary({
      ingredients: body.ingredients,
      groups: body.groups.map((g) => ({ ...g, rationale: g.rationale ?? undefined })),
    })
    if (errors.length) console.warn('Vocabulary from the API has problems', errors)
    return { vocabulary, counts: new Map(Object.entries(body.counts)) }
  },
  async loadShelves(signal): Promise<ShelfSummary[]> {
    return (await getJson<ApiShelves>('/shelves', signal)).shelves
  },
  async searchProducts(filters: FilterState, { limit, offset }, signal) {
    return toPage(await getJson<ApiProductPage>(`/products?${filterParams(filters, limit, offset)}`, signal))
  },
  async getProduct(id, signal, token) {
    try {
      const body = await withToken(() => requestJson<ApiProduct>(`/products/${encodeURIComponent(id)}`, { signal, token }))
      const product: ProductView = toProduct(body)
      if (body.fit) product.fit = { eligible: body.fit.eligible, brokenRules: body.fit.brokenRules.map((r) => compact(r)) }
      return product
    } catch (e) {
      if (e instanceof ApiRequestError && e.status === 404) return null
      throw e
    }
  },
  async recommend(filters, { limit, offset }, token, signal) {
    const params = filterParams(filters, limit, offset)
    params.set('order', 'recommended')
    return toPage(await withToken(() => requestJson<ApiProductPage>(`/products?${params}`, { signal, token })))
  },
  async alternatives(id, token, signal): Promise<Alternatives> {
    const body = await withToken(() =>
      requestJson<ApiAlternatives>(`/products/${encodeURIComponent(id)}/alternatives`, { signal, token }),
    )
    return { items: body.items.map(toResultItem), viewedEligible: body.viewedEligible }
  },
  async askStatus(signal): Promise<AskStatus> {
    return getJson<AskStatus>('/ask/status', signal)
  },
  async ask(query, token, signal): Promise<AskAnswer> {
    const body = await withToken(() => requestJson<ApiAskResponse>('/ask', { method: 'POST', body: { query }, token, signal }))
    return { ...toAskResults(body), interpretation: toAskFilters(body.interpretation), notUnderstood: body.notUnderstood }
  },
  async askResults(interpretation, { limit, offset }, token, signal): Promise<AskResults> {
    const body = await withToken(() =>
      requestJson<ApiAskResults>('/ask/results', { method: 'POST', body: { interpretation, limit, offset }, token, signal }),
    )
    return toAskResults(body)
  },
}
