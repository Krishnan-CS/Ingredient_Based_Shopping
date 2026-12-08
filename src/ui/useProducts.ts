import { useCallback, useEffect, useRef, useState } from 'react'
import { serializeFilters } from '../domain/urlState'
import type { FilterState } from '../domain/types'
import { useProfile, type ProfileContextValue } from '../profile/profileContext'
import { ProfileLostError } from '../profile/ProfileService'
import type { Alternatives, ProductPage, ProductView } from '../sources/CatalogService'
import { useCatalog } from './catalogContext'

export type Loadable<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error' }

/** Products per page; "Show more" appends the next page. */
export const RESULTS_PAGE_SIZE = 50

/**
 * Run `load` whenever `key` changes (or on retry). A newer request aborts the older one, and a late
 * response to an older request is ignored, so the view always shows the result for the latest key.
 * Each settled result is tagged with the request it answers; anything else reads as loading.
 */
function useLoadable<T>(key: string, load: (signal: AbortSignal) => Promise<T>): { state: Loadable<T>; retry: () => void } {
  const [attempt, setAttempt] = useState(0)
  const request = `${attempt}|${key}`
  const [settled, setSettled] = useState<{ request: string; state: Loadable<T> } | null>(null)
  const loadRef = useRef(load)
  useEffect(() => {
    loadRef.current = load
  })

  useEffect(() => {
    const controller = new AbortController()
    loadRef.current(controller.signal).then(
      (data) => !controller.signal.aborted && setSettled({ request, state: { status: 'ready', data } }),
      (e: unknown) => {
        if (controller.signal.aborted) return
        console.warn('Request failed', e)
        setSettled({ request, state: { status: 'error' } })
      },
    )
    return () => controller.abort()
  }, [request])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  const state: Loadable<T> = settled?.request === request ? settled.state : { status: 'loading' }
  return { state, retry }
}

/** The results to show: recommended order when asked for and possible, else name order. */
export function useResultsOrder(filters: FilterState): { recommended: boolean; offered: boolean } {
  const { service } = useCatalog()
  const profile = useProfile()
  const offered = profile.hasPreferences && service.recommend !== undefined && profile.token !== null
  return { offered, recommended: offered && filters.order === 'recommended' }
}

/** Call with the profile token; if the server rejects it, forget the profile and make the call without it. */
async function withProfile<T>(profile: ProfileContextValue, withToken: () => Promise<T>, without: () => Promise<T>): Promise<T> {
  try {
    return await withToken()
  } catch (e) {
    if (!(e instanceof ProfileLostError)) throw e
    profile.lost()
    return without()
  }
}

export type MoreState = 'idle' | 'loading' | 'error'

/**
 * The first page loads with the filters; "Show more" appends the next page. A change of filters, order or
 * preferences starts again from the first page. A rejected profile token is forgotten and the results fall
 * back to name order.
 */
export function useProducts(filters: FilterState) {
  const { service } = useCatalog()
  const profile = useProfile()
  const { recommended } = useResultsOrder(filters)
  const { token, revision } = profile
  const key = `${service.id}|${serializeFilters({ ...filters, order: undefined })}|${recommended ? `rec|${token}|${revision}` : 'name'}`

  const fetchPage = (offset: number, signal?: AbortSignal): Promise<ProductPage> => {
    const page = { limit: RESULTS_PAGE_SIZE, offset }
    const byName = () => service.searchProducts(filters, page, signal)
    const recommend = service.recommend
    if (!recommended || !recommend || !token) return byName()
    return withProfile(profile, () => recommend(filters, page, token, signal), byName)
  }

  const first = useLoadable<ProductPage>(key, (signal) => fetchPage(0, signal))
  const [more, setMore] = useState<{ key: string; pages: ProductPage[]; state: MoreState }>({ key, pages: [], state: 'idle' })
  const extra = more.key === key ? more : { key, pages: [], state: 'idle' as MoreState }

  const loadMore = () => {
    if (first.state.status !== 'ready' || extra.state === 'loading') return
    const last = extra.pages.at(-1) ?? first.state.data
    if (last.nextOffset === null) return
    setMore({ key, pages: extra.pages, state: 'loading' })
    fetchPage(last.nextOffset).then(
      (page) => setMore((m) => (m.key === key ? { key, pages: [...extra.pages, page], state: 'idle' } : m)),
      (e: unknown) => {
        console.warn('Could not load more products', e)
        setMore((m) => (m.key === key ? { key, pages: extra.pages, state: 'error' } : m))
      },
    )
  }

  let state: Loadable<ProductPage> = first.state
  if (first.state.status === 'ready' && extra.pages.length) {
    const pages = [first.state.data, ...extra.pages]
    const last = pages.at(-1)!
    state = { status: 'ready', data: { ...first.state.data, items: pages.flatMap((p) => p.items), nextOffset: last.nextOffset } }
  }
  return { state, retry: first.retry, loadMore, more: extra.state, recommended }
}

export function useProduct(id: string) {
  const { service } = useCatalog()
  const profile = useProfile()
  const token = profile.hasPreferences ? profile.token : null
  return useLoadable<ProductView | null>(`${service.id}|${id}|${token}|${profile.revision}`, (signal) => {
    const plain = () => service.getProduct(id, signal)
    return token ? withProfile(profile, () => service.getProduct(id, signal, token), plain) : plain()
  })
}

/** Better choices for the viewed product; idle without preferences or when the service has none. */
export function useAlternatives(id: string) {
  const { service } = useCatalog()
  const profile = useProfile()
  const token = profile.hasPreferences ? profile.token : null
  const enabled = token !== null && service.alternatives !== undefined
  const loadable = useLoadable<Alternatives | null>(`${service.id}|${id}|${token}|${profile.revision}`, (signal) => {
    const alternatives = service.alternatives
    if (!alternatives || !token) return Promise.resolve(null)
    return withProfile(profile, () => alternatives(id, token, signal), () => Promise.resolve(null))
  })
  return { ...loadable, enabled }
}

/** The shelves with their counts; they change only when the catalog is reloaded. */
export function useShelves() {
  const { service } = useCatalog()
  return useLoadable(`${service.id}|shelves`, (signal) => service.loadShelves(signal))
}
