/** The anonymous profile this browser remembers: its id and bearer token. Nothing else is stored. */
export interface StoredProfile {
  id: string
  token: string
}

export const STORAGE_KEY = 'ibs.profile'

export function readStoredProfile(): StoredProfile | null {
  try {
    const value: unknown = JSON.parse(window.localStorage.getItem(STORAGE_KEY) ?? 'null')
    if (value && typeof value === 'object' && 'id' in value && 'token' in value) {
      const { id, token } = value as Record<string, unknown>
      if (typeof id === 'string' && typeof token === 'string') return { id, token }
    }
  } catch {
    // Unreadable storage or a corrupt value: behave as if there were no profile.
  }
  return null
}

export function storeProfile(profile: StoredProfile): void {
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(profile))
  } catch {
    // Storage full or blocked: the profile lasts for this page only.
  }
}

export function forgetProfile(): void {
  try {
    window.localStorage.removeItem(STORAGE_KEY)
  } catch {
    // Nothing to forget.
  }
}
