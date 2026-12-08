import { act, render, screen, waitFor } from '@testing-library/react'
import { useEffect } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fakeProfiles } from '../test/fakeProfiles'
import { apiProfileService } from './apiProfiles'
import { addToList, EMPTY_PREFERENCES, hasPreferences } from './preferences'
import { useProfile, type ProfileContextValue } from './profileContext'
import { ProfileProvider } from './ProfileProvider'
import { ProfileLostError, type ProfileService } from './ProfileService'
import { readStoredProfile, STORAGE_KEY } from './storage'

let profile: ProfileContextValue
function Probe() {
  const value = useProfile()
  useEffect(() => {
    profile = value
  })
  return <p>{`${value.status}|${value.preferences.diet ?? 'no diet'}`}</p>
}

function mount(service: ProfileService) {
  return render(
    <ProfileProvider service={service}>
      <Probe />
    </ProfileProvider>,
  )
}

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('profile client', () => {
  it('creates the profile on the first save and remembers only its id and token', async () => {
    const fake = fakeProfiles()
    mount(fake.service)
    expect(screen.getByText('ready|no diet')).toBeInTheDocument()
    expect(fake.calls).toEqual([]) // nothing is created just by visiting

    await act(() => profile.save({ ...EMPTY_PREFERENCES, diet: 'vegetarian' }))
    expect(fake.calls).toEqual(['create', 'save'])
    expect(readStoredProfile()).toEqual({ id: 'p1', token: 'p1.secret' })
    expect(JSON.parse(window.localStorage.getItem(STORAGE_KEY)!)).toEqual({ id: 'p1', token: 'p1.secret' })
    expect(screen.getByText('ready|vegetarian')).toBeInTheDocument()
    expect(profile.hasPreferences).toBe(true)

    await act(() => profile.save({ ...EMPTY_PREFERENCES, diet: 'vegan' }))
    expect(fake.calls).toEqual(['create', 'save', 'save']) // the same profile is reused
  })

  it('reads the saved preferences back after a reload', async () => {
    const fake = fakeProfiles({ p1: { ...EMPTY_PREFERENCES, diet: 'jain' } })
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'p1', token: 'p1.secret' }))
    mount(fake.service)
    expect(screen.getByText('loading|no diet')).toBeInTheDocument()
    expect(await screen.findByText('ready|jain')).toBeInTheDocument()
    expect(profile.token).toBe('p1.secret')
  })

  it('forgets a profile the server rejects and shows empty preferences', async () => {
    const fake = fakeProfiles()
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'gone', token: 'gone.secret' }))
    mount(fake.service)
    expect(await screen.findByText('ready|no diet')).toBeInTheDocument()
    expect(readStoredProfile()).toBeNull()
    expect(profile.token).toBeNull()
  })

  it('saves into a new profile when the stored one was deleted elsewhere', async () => {
    const fake = fakeProfiles({ p1: EMPTY_PREFERENCES })
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'p1', token: 'p1.secret' }))
    mount(fake.service)
    await screen.findByText('ready|no diet')
    fake.profiles.delete('p1')
    await act(() => profile.save({ ...EMPTY_PREFERENCES, diet: 'vegan' }))
    expect(readStoredProfile()?.id).toBe('p2')
    expect(fake.profiles.get('p2')?.diet).toBe('vegan')
  })

  it('deletes the profile and forgets it', async () => {
    const fake = fakeProfiles({ p1: { ...EMPTY_PREFERENCES, diet: 'vegan' } })
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'p1', token: 'p1.secret' }))
    mount(fake.service)
    await screen.findByText('ready|vegan')
    await act(() => profile.remove())
    expect(fake.profiles.has('p1')).toBe(false)
    expect(readStoredProfile()).toBeNull()
    expect(screen.getByText('ready|no diet')).toBeInTheDocument()
  })

  it('ignores a corrupt stored value', () => {
    window.localStorage.setItem(STORAGE_KEY, '{not json')
    expect(readStoredProfile()).toBeNull()
  })
})

describe('preferences', () => {
  it('moves a term between lists instead of duplicating it', () => {
    const withSugar = addToList(EMPTY_PREFERENCES, 'prefer', 'sugar')
    const moved = addToList(withSugar, 'avoid', 'sugar')
    expect(moved.avoid).toEqual(['sugar'])
    expect(moved.prefer).toEqual([])
    expect(addToList(moved, 'avoid', 'sugar').avoid).toEqual(['sugar'])
    expect(hasPreferences(EMPTY_PREFERENCES)).toBe(false)
  })
})

describe('API profile client', () => {
  it('sends the bearer token and maps a 401 to a lost profile', async () => {
    const requests: Request[] = []
    vi.stubGlobal('fetch', async (input: string, init: RequestInit) => {
      requests.push(new Request(new URL(input, 'http://localhost'), init))
      if (init.method === 'POST') return Response.json({ id: 'p9', token: 'p9.s', preferences: {} }, { status: 201 })
      if (init.method === 'DELETE') return new Response(null, { status: 204 })
      if ((init.headers as Record<string, string>).Authorization === 'Bearer bad') {
        return Response.json({ status: 401, code: 'unauthorized', detail: 'A valid profile token is required.' }, { status: 401 })
      }
      return Response.json({ id: 'p9', preferences: { diet: 'none', avoid: ['peanuts'], nutritionGoals: ['low-sugar'] } })
    })
    expect(await apiProfileService.create()).toEqual({ id: 'p9', token: 'p9.s' })
    expect(await apiProfileService.read('p9.s')).toEqual({
      diet: null,
      avoid: ['peanuts'],
      limit: [],
      prefer: [],
      nutritionGoals: ['low-sugar'],
    })
    expect(requests[1].headers.get('Authorization')).toBe('Bearer p9.s')
    await apiProfileService.save('p9.s', { ...EMPTY_PREFERENCES, diet: 'vegan' })
    expect(requests[2].method).toBe('PUT')
    expect(await requests[2].json()).toMatchObject({ diet: 'vegan' })
    await expect(apiProfileService.remove('p9.s')).resolves.toBeUndefined()
    await expect(apiProfileService.read('bad')).rejects.toBeInstanceOf(ProfileLostError)
    await waitFor(() => expect(requests).toHaveLength(5))
  })
})
