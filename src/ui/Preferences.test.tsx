/** product-browsing, "Preferences screen": the real App on the bundled fixture with an in-memory profile server. */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { EMPTY_PREFERENCES, type Preferences } from '../profile/preferences'
import { readStoredProfile, STORAGE_KEY } from '../profile/storage'
import type { ProductSource } from '../sources/ProductSource'
import { localService } from '../sources/localService'
import { fakeProfiles } from '../test/fakeProfiles'
import { testCatalog } from '../test/fixtures'
import { App } from './App'

const source: ProductSource = { id: 'test', load: async () => testCatalog }

async function renderPreferences(fake = fakeProfiles()) {
  window.history.replaceState(null, '', '/#/preferences')
  const user = userEvent.setup()
  const view = render(<App service={localService(source)} profiles={fake.service} />)
  await screen.findByRole('heading', { name: 'Your preferences' })
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
  return { user, fake, view }
}

function storeToken(id: string) {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id, token: `${id}.secret` }))
}

const list = (name: string) => screen.queryByRole('list', { name: `${name} list` })
const status = () => screen.getAllByRole('status').find((s) => s.classList.contains('pref-message'))!

beforeEach(() => {
  window.localStorage.clear()
  window.history.replaceState(null, '', '/')
})

describe('preferences screen', () => {
  it('is reachable from every view and explains that preferences are anonymous', async () => {
    window.history.replaceState(null, '', '/#/')
    const user = userEvent.setup()
    render(<App service={localService(source)} profiles={fakeProfiles().service} />)
    await user.click(await screen.findByRole('link', { name: 'Your preferences' }))
    expect(window.location.hash).toBe('#/preferences')
    expect(await screen.findByText(/Saved anonymously: no name, email or sign-in/)).toBeInTheDocument()
  })

  it('creates a profile on the first save and shows it again after a reload', async () => {
    const { user, fake, view } = await renderPreferences()
    expect(fake.calls).toEqual([])
    expect(screen.queryByRole('button', { name: 'Delete my preferences' })).not.toBeInTheDocument()

    await user.click(screen.getByRole('radio', { name: 'Vegetarian' }))
    await user.click(screen.getByRole('button', { name: 'Save preferences' }))
    expect(await screen.findByText('Preferences saved.')).toBeInTheDocument()
    expect(fake.calls).toEqual(['create', 'save'])
    expect(readStoredProfile()?.id).toBe('p1')

    view.unmount()
    await renderPreferences(fake)
    expect(screen.getByRole('radio', { name: 'Vegetarian' })).toBeChecked()
    expect(screen.getByRole('link', { name: 'See products recommended for you' })).toHaveAttribute('href', '#/?order=rec')
  })

  it('moves a term to the new list instead of keeping it in two', async () => {
    const { user } = await renderPreferences(fakeProfiles())
    await user.type(screen.getByRole('combobox', { name: 'Add an ingredient or group to prefer' }), 'sugar')
    await user.keyboard('{Enter}')
    expect(within(list('Prefer')!).getByText('Sugar')).toBeInTheDocument()

    const avoid = screen.getByRole('combobox', { name: 'Add an ingredient or group to avoid' })
    await user.type(avoid, 'sugar')
    // The suggestion says where the term is now.
    expect(screen.getByRole('option', { name: /^Sugar/ })).toHaveTextContent('Prefer')
    await user.keyboard('{Enter}')
    expect(within(list('Avoid')!).getByText('Sugar')).toBeInTheDocument()
    expect(list('Prefer')).toBeNull()
    expect(status()).toHaveTextContent('Sugar moved from Prefer to Avoid.')
  })

  it('saves lists and goals', async () => {
    const { user, fake } = await renderPreferences()
    await user.type(screen.getByRole('combobox', { name: 'Add an ingredient or group to limit' }), 'palm')
    await user.keyboard('{Enter}')
    await user.type(screen.getByRole('combobox', { name: 'Add an ingredient or group to prefer' }), 'mill')
    await user.keyboard('{Enter}')
    await user.click(screen.getByRole('checkbox', { name: 'Low sugar' }))
    await user.click(screen.getByRole('button', { name: 'Remove Palm oil from limit' }))
    await user.click(screen.getByRole('button', { name: 'Save preferences' }))
    await screen.findByText('Preferences saved.')
    expect(fake.profiles.get('p1')).toEqual<Preferences>({
      diet: null,
      avoid: [],
      limit: [],
      prefer: ['millets'],
      nutritionGoals: ['low-sugar'],
    })
  })

  it('deletes preferences after confirmation and forgets the profile', async () => {
    storeToken('p1')
    const { user, fake } = await renderPreferences(fakeProfiles({ p1: { ...EMPTY_PREFERENCES, diet: 'vegan', avoid: ['sugar'] } }))
    expect(screen.getByRole('radio', { name: 'Vegan' })).toBeChecked()

    await user.click(screen.getByRole('button', { name: 'Delete my preferences' }))
    await user.click(screen.getByRole('button', { name: 'Cancel' }))
    expect(fake.profiles.has('p1')).toBe(true)

    await user.click(screen.getByRole('button', { name: 'Delete my preferences' }))
    expect(screen.getByText(/Delete your preferences\?/)).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Yes, delete my preferences' }))
    expect(await screen.findByText('Your preferences were deleted.')).toBeInTheDocument()
    expect(fake.profiles.has('p1')).toBe(false)
    expect(readStoredProfile()).toBeNull()
    expect(screen.getByRole('radio', { name: 'No diet rule' })).toBeChecked()
    expect(list('Avoid')).toBeNull()
  })

  it('shows empty preferences, without an error, when the stored profile is rejected', async () => {
    storeToken('deleted-elsewhere')
    await renderPreferences(fakeProfiles())
    expect(screen.getByRole('radio', { name: 'No diet rule' })).toBeChecked()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    expect(readStoredProfile()).toBeNull()
  })

  it('can be used with the keyboard only', async () => {
    const { user, fake } = await renderPreferences()
    const noDiet = screen.getByRole('radio', { name: 'No diet rule' })
    noDiet.focus()
    await user.keyboard('{ArrowRight}') // radio group: arrows move and select
    expect(screen.getByRole('radio', { name: 'Vegetarian' })).toBeChecked()

    await user.tab() // leaves the radio group for the Avoid box
    expect(screen.getByRole('combobox', { name: 'Add an ingredient or group to avoid' })).toHaveFocus()
    await user.keyboard('almo{ArrowDown}{Enter}')
    expect(within(list('Avoid')!).getByText('Almonds')).toBeInTheDocument()

    screen.getByRole('checkbox', { name: 'High fibre' }).focus()
    await user.keyboard(' ')
    await user.tab()
    expect(screen.getByRole('button', { name: 'Save preferences' })).toHaveFocus()
    await user.keyboard('{Enter}')
    await screen.findByText('Preferences saved.')
    expect(fake.profiles.get('p1')).toMatchObject({ diet: 'vegetarian', avoid: ['almonds'], nutritionGoals: ['high-fibre'] })
  })
})
