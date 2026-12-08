import type { Preferences } from './preferences'
import type { StoredProfile } from './storage'

/** The server no longer accepts this profile's token (deleted elsewhere, or never valid). */
export class ProfileLostError extends Error {
  constructor() {
    super('The stored profile is no longer valid.')
    this.name = 'ProfileLostError'
  }
}

/** Anonymous preference profiles. Calls with a token reject with ProfileLostError on a 401. */
export interface ProfileService {
  create(): Promise<StoredProfile>
  read(token: string, signal?: AbortSignal): Promise<Preferences>
  save(token: string, preferences: Preferences): Promise<Preferences>
  remove(token: string): Promise<void>
}
