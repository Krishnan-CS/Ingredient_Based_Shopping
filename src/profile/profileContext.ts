import { createContext, useContext } from 'react'
import type { Preferences } from './preferences'

export type ProfileStatus = 'loading' | 'ready' | 'error'

export interface ProfileContextValue {
  status: ProfileStatus
  /** Saved preferences (empty without a profile). */
  preferences: Preferences
  hasPreferences: boolean
  /** The bearer token, or null when this browser has no profile. */
  token: string | null
  /** Bumped on every change, so views that depend on preferences reload. */
  revision: number
  /** Save, creating the anonymous profile first when there is none. */
  save(preferences: Preferences): Promise<void>
  /** Delete the profile on the server and forget it here. */
  remove(): Promise<void>
  /** The server rejected the token: forget it and show empty preferences. */
  lost(): void
  retry(): void
}

export const ProfileContext = createContext<ProfileContextValue | null>(null)

export function useProfile(): ProfileContextValue {
  const value = useContext(ProfileContext)
  if (!value) throw new Error('useProfile must be used inside <ProfileProvider>')
  return value
}
