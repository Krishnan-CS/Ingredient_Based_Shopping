import { useCallback, useEffect, useRef, useState } from 'react'
import { serializeFilters } from '../domain/urlState'
import type { FilterState, IndexedProduct } from '../domain/types'
import type { ProductPage } from '../sources/CatalogService'
import { useCatalog } from './catalogContext'

export type Loadable<T> = { status: 'loading' } | { status: 'ready'; data: T } | { status: 'error' }

/** Results are capped at one page for now; paging controls come with the full catalog. */
export const RESULTS_PAGE_SIZE = 100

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

export function useProducts(filters: FilterState) {
  const { service } = useCatalog()
  return useLoadable<ProductPage>(`${service.id}|${serializeFilters(filters)}`, (signal) =>
    service.searchProducts(filters, { limit: RESULTS_PAGE_SIZE, offset: 0 }, signal),
  )
}

export function useProduct(id: string) {
  const { service } = useCatalog()
  return useLoadable<IndexedProduct | null>(`${service.id}|${id}`, (signal) => service.getProduct(id, signal))
}
