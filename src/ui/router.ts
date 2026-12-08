import { useSyncExternalStore } from 'react'

/**
 * Minimal hash router: `#/` (results), `#/p/:id` (detail) and `#/preferences`, each with an
 * optional query string, e.g. `#/?in=oats&ex=palm-oil`. Hash routing works on
 * any static host without rewrite rules.
 */
export interface HashLocation {
  path: string
  query: string
}

const NAV_EVENT = 'hashroute'

export function parseHash(hash: string): HashLocation {
  const raw = hash.replace(/^#/, '') || '/'
  const q = raw.indexOf('?')
  const path = q === -1 ? raw : raw.slice(0, q)
  return { path: path || '/', query: q === -1 ? '' : raw.slice(q + 1) }
}

export function buildHash(path: string, query: string): string {
  return `#${path}${query ? `?${query}` : ''}`
}

/** Go to a hash. `replace` edits the current history entry instead of adding one. */
export function navigate(hash: string, { replace = false }: { replace?: boolean } = {}): void {
  if (hash === window.location.hash) return
  if (replace) window.history.replaceState(window.history.state, '', hash)
  else window.history.pushState(window.history.state, '', hash)
  window.dispatchEvent(new Event(NAV_EVENT))
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener('hashchange', onChange)
  window.addEventListener('popstate', onChange)
  window.addEventListener(NAV_EVENT, onChange)
  return () => {
    window.removeEventListener('hashchange', onChange)
    window.removeEventListener('popstate', onChange)
    window.removeEventListener(NAV_EVENT, onChange)
  }
}

export function useHash(): string {
  return useSyncExternalStore(subscribe, () => window.location.hash)
}

export function useHashLocation(): HashLocation {
  return parseHash(useHash())
}

/** Match `/p/:id`. */
export function matchProductPath(path: string): string | null {
  const m = /^\/p\/([^/]+)$/.exec(path)
  return m ? decodeURIComponent(m[1]) : null
}
