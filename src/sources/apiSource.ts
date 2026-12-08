import { buildVocabulary } from '../domain/vocabulary'
import type { FilterState, IndexedProduct, Product } from '../domain/types'
import type { components } from '../api/schema'
import type { CatalogService } from './CatalogService'

type ApiProduct = components['schemas']['Product']
type ApiProductPage = components['schemas']['ProductPage']
type ApiVocabulary = components['schemas']['VocabularyResponse']

/** Base URL of the catalog API. The page's own origin by default: the dev server and nginx proxy /api. */
export const API_BASE: string = import.meta.env.VITE_API_BASE ?? '/api/v1'

/** A failed API call. `status` is 0 when the server could not be reached at all. */
export class ApiRequestError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiRequestError'
    this.status = status
  }
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, { headers: { Accept: 'application/json' }, signal })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiRequestError(0, 'The catalog service could not be reached.')
  }
  if (!res.ok) {
    const problem = (await res.json().catch(() => null)) as { detail?: string } | null
    throw new ApiRequestError(res.status, problem?.detail ?? `Request failed with status ${res.status}.`)
  }
  return (await res.json()) as T
}

/** API records use null for "not given"; the domain types use absent fields. Unknown nutrients stay null. */
export function toProduct(p: ApiProduct): IndexedProduct {
  const product: Product = {
    id: p.id,
    name: p.name,
    brand: p.brand,
    category: p.category,
    netQuantity: p.netQuantity,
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
  }
  return { ...product, composition: new Set(p.composition) }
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
  async searchProducts(filters: FilterState, { limit, offset }, signal) {
    const params = new URLSearchParams({ limit: String(limit), offset: String(offset) })
    if (filters.include.length) params.set('in', filters.include.join(','))
    if (filters.exclude.length) params.set('ex', filters.exclude.join(','))
    const body = await getJson<ApiProductPage>(`/products?${params}`, signal)
    return { items: body.items.map(toProduct), total: body.total, nextOffset: body.nextOffset }
  },
  async getProduct(id, signal) {
    try {
      return toProduct(await getJson<ApiProduct>(`/products/${encodeURIComponent(id)}`, signal))
    } catch (e) {
      if (e instanceof ApiRequestError && e.status === 404) return null
      throw e
    }
  },
}
