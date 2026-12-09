/** The API client against a mocked fetch: vocabulary, search parameters, null mapping, 404 and outages. */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { apiService, ApiRequestError, toProduct } from './apiSource'
import { resolveIngredient } from '../domain/vocabulary'
import { testVocabulary } from '../test/fixtures'
import { apiProduct } from '../test/apiFixtures'

function mockFetch(handler: (url: URL) => { status?: number; body: unknown } | 'network-error') {
  const calls: URL[] = []
  vi.stubGlobal('fetch', async (input: string) => {
    const url = new URL(input, 'http://localhost')
    calls.push(url)
    const res = handler(url)
    if (res === 'network-error') throw new TypeError('Failed to fetch')
    return new Response(JSON.stringify(res.body), {
      status: res.status ?? 200,
      headers: { 'Content-Type': res.status && res.status >= 400 ? 'application/problem+json' : 'application/json' },
    })
  })
  return calls
}

afterEach(() => vi.unstubAllGlobals())

describe('apiService', () => {
  it('builds the vocabulary and counts from /vocabulary', async () => {
    mockFetch(() => ({
      body: {
        ingredients: testVocabulary.ingredients.map((i) => ({ synonyms: [], ...i })),
        groups: testVocabulary.groups.map((g) => ({ synonyms: [], rationale: null, ...g })),
        counts: { oats: 2 },
      },
    }))
    const { vocabulary, counts } = await apiService.loadVocabulary()
    expect(resolveIngredient(vocabulary, 'Maida')).toBe('refined-wheat-flour')
    expect(counts.get('oats')).toBe(2)
  })

  it('sends include, exclude and paging to /products', async () => {
    const calls = mockFetch(() => ({ body: { items: [apiProduct], total: 1, limit: 100, offset: 0, nextOffset: null, ignoredTerms: [] } }))
    const page = await apiService.searchProducts({ include: ['oats'], exclude: ['palm-oil', 'sugar'] }, { limit: 100, offset: 0 })
    expect(calls[0].pathname).toBe('/api/v1/products')
    expect(calls[0].searchParams.get('in')).toBe('oats')
    expect(calls[0].searchParams.get('ex')).toBe('palm-oil,sugar')
    expect(calls[0].searchParams.get('limit')).toBe('100')
    expect(page.total).toBe(1)
    expect(page.items[0].composition.has('oats')).toBe(true)
    expect(calls[0].searchParams.has('complete')).toBe(false)
  })

  it('sends complete=1 for "Only fully recognised labels"', async () => {
    const calls = mockFetch(() => ({ body: { items: [], total: 0, limit: 10, offset: 0, nextOffset: null, ignoredTerms: [] } }))
    await apiService.searchProducts({ include: [], exclude: ['palm-oil'], completeOnly: true }, { limit: 10, offset: 0 })
    expect(calls[0].searchParams.get('complete')).toBe('1')
  })

  it('maps label status, diets and an unknown quantity', () => {
    const p = toProduct({ ...apiProduct, netQuantity: null, labelStatus: 'partial', novaGroup: 3 })
    expect(p.netQuantity).toBeUndefined()
    expect(p.labelStatus).toBe('partial')
    expect(p.diets?.vegan).toBe('yes')
    expect(p.novaGroup).toBe(3)
    expect(toProduct(apiProduct).novaGroup).toBeUndefined()
  })

  it('maps nulls to absent fields but keeps unknown nutrients as null', () => {
    const p = toProduct(apiProduct)
    expect(p.gtin).toBeUndefined()
    expect(p.provenance).toBeUndefined()
    expect(p.offers[0]).toEqual({ source: 'shop', priceInr: 40 })
    expect(p.nutrition.fibreG).toBeNull()
  })

  it('returns null for an unknown product', async () => {
    mockFetch(() => ({ status: 404, body: { status: 404, code: 'product-not-found', detail: 'No product' } }))
    expect(await apiService.getProduct('nope')).toBeNull()
  })

  it('reports an unreachable service with status 0', async () => {
    mockFetch(() => 'network-error')
    await expect(apiService.searchProducts({ include: [], exclude: [] }, { limit: 10, offset: 0 })).rejects.toEqual(
      expect.objectContaining({ name: 'ApiRequestError', status: 0 }),
    )
  })

  it('reports server errors with their status and message', async () => {
    mockFetch(() => ({ status: 500, body: { status: 500, code: 'internal-error', detail: 'Something went wrong' } }))
    const error = await apiService.getProduct('p1').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiRequestError)
    expect(error).toMatchObject({ status: 500, message: 'Something went wrong' })
  })

  describe('ask', () => {
    const interpretation = {
      shelf: 'muesli-granola',
      include: [],
      avoid: ['refined-wheat-flour'],
      prefer: [],
      limit: [],
      nutrients: { protein_min: 10 },
      diet: null,
      fewerAdditives: true,
    }
    const page = { items: [apiProduct], total: 1, limit: 20, offset: 0, nextOffset: null, ignoredTerms: [] }

    function stubPost(status: number, body: unknown) {
      const calls: { url: URL; init: RequestInit }[] = []
      vi.stubGlobal('fetch', async (input: string, init: RequestInit) => {
        calls.push({ url: new URL(input, 'http://localhost'), init })
        return Response.json(body, { status })
      })
      return calls
    }

    it('posts the request with the profile token and maps the answer', async () => {
      const calls = stubPost(200, {
        interpretation,
        notUnderstood: ['cheap'],
        recommended: false,
        savedPreferencesApplied: true,
        results: page,
      })
      const answer = await apiService.ask!('maida free muesli', 'p1.secret')
      expect(calls[0].url.pathname).toBe('/api/v1/ask')
      expect(calls[0].init.method).toBe('POST')
      expect(JSON.parse(calls[0].init.body as string)).toEqual({ query: 'maida free muesli' })
      expect((calls[0].init.headers as Record<string, string>).Authorization).toBe('Bearer p1.secret')
      expect(answer.interpretation).toEqual(interpretation)
      expect(answer.notUnderstood).toEqual(['cheap'])
      expect(answer.savedPreferencesApplied).toBe(true)
      expect(answer.page.items[0].composition.has('oats')).toBe(true)
    })

    it('re-runs an edited interpretation through /ask/results', async () => {
      const calls = stubPost(200, { recommended: true, savedPreferencesApplied: false, results: page })
      const results = await apiService.askResults!({ ...interpretation, shelf: null }, { limit: 20, offset: 20 }, null)
      expect(calls[0].url.pathname).toBe('/api/v1/ask/results')
      expect(JSON.parse(calls[0].init.body as string)).toEqual({
        interpretation: { ...interpretation, shelf: null },
        limit: 20,
        offset: 20,
      })
      expect((calls[0].init.headers as Record<string, string>).Authorization).toBeUndefined()
      expect(results.recommended).toBe(true)
    })

    it('reports a request that is too long (422)', async () => {
      stubPost(422, { status: 422, code: 'invalid-parameter', detail: 'Invalid value for: query' })
      await expect(apiService.ask!('x'.repeat(501), null)).rejects.toMatchObject({ status: 422, code: 'invalid-parameter' })
    })

    it('reports AI search as unavailable (503)', async () => {
      stubPost(503, { status: 503, code: 'ask-unavailable', detail: 'AI search is unavailable right now.' })
      await expect(apiService.ask!('oats', null)).rejects.toMatchObject({ status: 503, code: 'ask-unavailable' })
    })

    it('reads the status', async () => {
      stubPost(200, { enabled: false, model: null })
      expect(await apiService.askStatus!()).toEqual({ enabled: false, model: null })
    })
  })
})
