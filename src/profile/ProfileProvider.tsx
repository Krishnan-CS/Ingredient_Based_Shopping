import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { EMPTY_PREFERENCES, hasPreferences, type Preferences } from './preferences'
import { ProfileContext, type ProfileContextValue, type ProfileStatus } from './profileContext'
import { ProfileLostError, type ProfileService } from './ProfileService'
import { forgetProfile, readStoredProfile, storeProfile } from './storage'

interface State {
  status: ProfileStatus
  token: string | null
  preferences: Preferences
  revision: number
}

/**
 * The browser's anonymous profile (product-browsing, "Preferences screen"). Only `{id, token}` is kept in
 * localStorage; the preferences themselves are read from the server.
 */
export function ProfileProvider({ service, children }: { service: ProfileService; children: ReactNode }) {
  const [state, setState] = useState<State>(() => {
    const stored = readStoredProfile()
    return { status: stored ? 'loading' : 'ready', token: stored?.token ?? null, preferences: EMPTY_PREFERENCES, revision: 0 }
  })
  const [attempt, setAttempt] = useState(0)

  const lost = useCallback(() => {
    forgetProfile()
    setState((s) => ({ status: 'ready', token: null, preferences: EMPTY_PREFERENCES, revision: s.revision + 1 }))
  }, [])

  const { token, status } = state
  useEffect(() => {
    if (status !== 'loading' || !token) return
    const controller = new AbortController()
    service.read(token, controller.signal).then(
      (preferences) => !controller.signal.aborted && setState((s) => ({ ...s, status: 'ready', preferences })),
      (e: unknown) => {
        if (controller.signal.aborted) return
        if (e instanceof ProfileLostError) return lost()
        console.warn('Could not load preferences', e)
        setState((s) => ({ ...s, status: 'error' }))
      },
    )
    return () => controller.abort()
  }, [service, token, status, attempt, lost])

  const save = useCallback(
    async (preferences: Preferences) => {
      let current = token
      if (!current) {
        const created = await service.create()
        storeProfile(created)
        current = created.token
      }
      let saved: Preferences
      try {
        saved = await service.save(current, preferences)
      } catch (e) {
        if (!(e instanceof ProfileLostError)) throw e
        // Deleted elsewhere: start a new anonymous profile with what the user just entered.
        forgetProfile()
        const created = await service.create()
        storeProfile(created)
        current = created.token
        saved = await service.save(current, preferences)
      }
      const savedToken = current
      setState((s) => ({ status: 'ready', token: savedToken, preferences: saved, revision: s.revision + 1 }))
    },
    [service, token],
  )

  const remove = useCallback(async () => {
    if (token) {
      try {
        await service.remove(token)
      } catch (e) {
        if (!(e instanceof ProfileLostError)) throw e
      }
    }
    lost()
  }, [service, token, lost])

  const retry = useCallback(() => {
    setState((s) => ({ ...s, status: s.token ? 'loading' : 'ready' }))
    setAttempt((n) => n + 1)
  }, [])

  const value = useMemo<ProfileContextValue>(
    () => ({
      status: state.status,
      preferences: state.preferences,
      hasPreferences: state.status === 'ready' && hasPreferences(state.preferences),
      token: state.token,
      revision: state.revision,
      save,
      remove,
      lost,
      retry,
    }),
    [state, save, remove, lost, retry],
  )
  return <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>
}
