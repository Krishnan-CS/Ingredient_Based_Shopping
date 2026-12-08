import { useEffect, useState, type ReactNode } from 'react'
import { CatalogContext, type CatalogContextValue } from './catalogContext'
import type { CatalogService } from '../sources/CatalogService'
import { LoadError } from './LoadError'

type VocabularyState = { status: 'ready'; value: CatalogContextValue } | { status: 'failed' }

/**
 * Loads the vocabulary (and term counts) once. Products are fetched per view. If loading fails,
 * the URL, and so the user's filters, is left as it was, and the user can try again.
 */
export function CatalogProvider({ service, children }: { service: CatalogService; children: ReactNode }) {
  const [attempt, setAttempt] = useState(0)
  // Each settled result is tagged with the attempt and service it answers; anything else is still loading.
  const [settled, setSettled] = useState<{ attempt: number; service: CatalogService; state: VocabularyState } | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    service.loadVocabulary(controller.signal).then(
      ({ vocabulary, counts }) =>
        !controller.signal.aborted && setSettled({ attempt, service, state: { status: 'ready', value: { service, vocabulary, counts } } }),
      (e: unknown) => {
        if (controller.signal.aborted) return
        console.warn('Could not load the vocabulary', e)
        setSettled({ attempt, service, state: { status: 'failed' } })
      },
    )
    return () => controller.abort()
  }, [service, attempt])

  const state = settled?.attempt === attempt && settled.service === service ? settled.state : null
  if (state === null) return <p className="status-message" role="status">Loading products…</p>
  if (state.status === 'failed') return <LoadError onRetry={() => setAttempt((n) => n + 1)} />
  return <CatalogContext.Provider value={state.value}>{children}</CatalogContext.Provider>
}
