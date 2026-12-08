import { EMPTY_PREFERENCES, type Preferences } from '../profile/preferences'
import { ProfileLostError, type ProfileService } from '../profile/ProfileService'

/** An in-memory profile server: tokens are `<id>.secret`; deleting a profile makes its token fail with 401. */
export function fakeProfiles(initial: Record<string, Preferences> = {}) {
  const profiles = new Map(Object.entries(initial))
  let next = profiles.size + 1
  const calls: string[] = []
  const lookup = (token: string) => {
    const id = token.split('.')[0]
    if (!profiles.has(id)) throw new ProfileLostError()
    return id
  }
  const service: ProfileService = {
    async create() {
      calls.push('create')
      const id = `p${next++}`
      profiles.set(id, EMPTY_PREFERENCES)
      return { id, token: `${id}.secret` }
    },
    async read(token) {
      calls.push('read')
      return profiles.get(lookup(token))!
    },
    async save(token, preferences) {
      calls.push('save')
      profiles.set(lookup(token), preferences)
      return preferences
    },
    async remove(token) {
      calls.push('remove')
      profiles.delete(lookup(token))
    },
  }
  return { service, profiles, calls }
}
