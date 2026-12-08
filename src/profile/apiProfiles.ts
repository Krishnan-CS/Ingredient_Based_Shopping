import type { components } from '../api/schema'
import { requestJson, withToken as authed } from '../sources/apiSource'
import type { Preferences } from './preferences'
import type { ProfileService } from './ProfileService'

type ApiPreferences = components['schemas']['Preferences']
type ApiCreated = components['schemas']['CreatedProfile']
type ApiProfile = components['schemas']['ProfileResponse']

export function toPreferences(p: ApiPreferences): Preferences {
  return {
    diet: p.diet && p.diet !== 'none' ? p.diet : null,
    avoid: p.avoid ?? [],
    limit: p.limit ?? [],
    prefer: p.prefer ?? [],
    nutritionGoals: p.nutritionGoals ?? [],
  }
}

export const apiProfileService: ProfileService = {
  async create() {
    const body = await requestJson<ApiCreated>('/profiles', { method: 'POST' })
    return { id: body.id, token: body.token }
  },
  async read(token, signal) {
    const body = await authed(() => requestJson<ApiProfile>('/profiles/me', { token, signal }))
    return toPreferences(body.preferences)
  },
  async save(token, preferences) {
    const body = await authed(() => requestJson<ApiProfile>('/profiles/me', { method: 'PUT', token, body: preferences }))
    return toPreferences(body.preferences)
  },
  async remove(token) {
    await authed(() => requestJson<void>('/profiles/me', { method: 'DELETE', token }))
  },
}
