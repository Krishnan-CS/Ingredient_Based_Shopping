/** product-browsing: paging, label status, "Only fully recognised labels" and the recommended order (against the fake API). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { STORAGE_KEY } from '../profile/storage'
import { apiService } from '../sources/apiSource'
import { fakeApi, item, type FakeApiConfig } from '../test/fakeApi'
import { App } from './App'

async function renderAt(hash: string, config: FakeApiConfig) {
  const api = fakeApi(config)
  window.history.replaceState(null, '', `/${hash}`)
  const user = userEvent.setup()
  render(<App service={apiService} />)
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
  return { user, api }
}

const count = () => screen.getByText(/^\d+ products?$/)
const cards = () => screen.getAllByRole('link').filter((a) => a.getAttribute('href')?.startsWith('#/p/'))
const card = (name: string) => screen.getByRole('link', { name: new RegExp(`^Brand${name}`) })
const signIn = (token = 'p1.secret') => window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'p1', token }))

const many = Array.from({ length: 230 }, (_, i) => item(`n${String(i).padStart(3, '0')}`))
const mixed = [
  item('complete', { name: 'Complete bar' }),
  item('partial', { name: 'Partial bar', labelStatus: 'partial', composition: ['oats'] }),
  item('missing', { name: 'Missing bar', labelStatus: 'missing', composition: [], ingredients: [] }),
  item('palm', { name: 'Palm bar', composition: ['palm-oil'] }),
]

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('show more', () => {
  it('appends the next page, keeps the total count and the scroll position', async () => {
    const { user } = await renderAt('#/', { products: many })
    expect(count()).toHaveTextContent('230 products')
    expect(cards()).toHaveLength(50)
    expect(screen.getByText('Showing 50 of 230')).toBeInTheDocument()

    const scrollTo = vi.fn()
    vi.stubGlobal('scrollTo', scrollTo)
    const button = screen.getByRole('button', { name: 'Show more' })
    await user.click(button)
    await waitFor(() => expect(cards()).toHaveLength(100))
    expect(count()).toHaveTextContent('230 products')
    expect(cards()[50]).toHaveAccessibleName(/Product n050/)
    expect(scrollTo).not.toHaveBeenCalled()
    expect(button).toHaveFocus() // still in place, so keyboard users carry on

    for (const shown of [150, 200, 230]) {
      await user.click(await screen.findByRole('button', { name: 'Show more' }))
      await waitFor(() => expect(cards()).toHaveLength(shown))
    }
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
  })

  it('starts again from the first page when the filters change', async () => {
    const { user } = await renderAt('#/', { products: many })
    await user.click(screen.getByRole('button', { name: 'Show more' }))
    await waitFor(() => expect(cards()).toHaveLength(100))
    await user.click(screen.getByRole('checkbox', { name: 'Only fully recognised labels' }))
    await waitFor(() => expect(cards()).toHaveLength(50))
  })
})

describe('label status', () => {
  it('badges partial and missing labels', async () => {
    await renderAt('#/', { products: mixed })
    expect(card('Partial bar')).toHaveTextContent('Some ingredients not recognised')
    expect(card('Missing bar')).toHaveTextContent('No ingredient list')
    expect(card('Complete bar')).not.toHaveTextContent(/not recognised|No ingredient list/)
  })

  it('shows the partial-label notice with the free-of indicator', async () => {
    await renderAt('#/?ex=palm-oil', { products: mixed })
    expect(count()).toHaveTextContent('2 products') // the missing label never passes a filter
    const partial = card('Partial bar')
    expect(partial).toHaveTextContent('No palm oil listed')
    expect(partial).toHaveTextContent('Some ingredients not recognised')
  })

  it('restores "Only fully recognised labels" from the URL and writes it back', async () => {
    const { user, api } = await renderAt('#/?ex=palm-oil&complete=1', { products: mixed })
    const toggle = screen.getByRole('checkbox', { name: 'Only fully recognised labels' })
    expect(toggle).toBeChecked()
    expect(api.requests.at(-1)?.searchParams.get('complete')).toBe('1')
    expect(count()).toHaveTextContent('1 product')

    await user.click(toggle)
    expect(window.location.hash).toBe('#/?ex=palm-oil')
    await waitFor(() => expect(count()).toHaveTextContent('2 products'))
  })
})

describe('recommended order', () => {
  const ranked: FakeApiConfig = {
    products: mixed,
    profiles: { 'p1.secret': { avoid: ['palm-oil'], nutritionGoals: ['low-sugar'] } },
    ranked: [
      { id: 'complete', reasons: ['Low sugar: 3 g per 100 g', 'Palm oil is not listed on the label', 'Contains oats, which you prefer', 'Fourth reason'] },
    ],
  }

  it('invites a user without preferences to set them, instead of offering the order', async () => {
    await renderAt('#/', { products: mixed })
    expect(screen.getByRole('link', { name: 'Set your preferences' })).toHaveAttribute('href', '#/preferences')
    expect(screen.queryByRole('button', { name: 'Recommended for you' })).not.toBeInTheDocument()
  })

  it('reorders the results with reasons and says how many were left out', async () => {
    signIn()
    const { user } = await renderAt('#/', ranked)
    expect(screen.queryByRole('link', { name: 'Set your preferences' })).not.toBeInTheDocument()
    await user.click(await screen.findByRole('button', { name: 'Recommended for you' }))
    expect(window.location.hash).toBe('#/?order=rec')

    await waitFor(() => expect(count()).toHaveTextContent('1 product'))
    expect(screen.getByRole('button', { name: 'Recommended for you' })).toHaveAttribute('aria-pressed', 'true')
    const top = card('Complete bar')
    expect(top).toHaveTextContent('Low sugar: 3 g per 100 g')
    expect(top).toHaveTextContent('Palm oil is not listed on the label')
    expect(top).not.toHaveTextContent('Fourth reason') // at most three on a card
    const leftOut = screen.getByText(/3 matching products were left out by your preferences/)
    expect(within(leftOut).getByRole('link', { name: 'Review your preferences' })).toHaveAttribute('href', '#/preferences')

    await user.click(screen.getByRole('button', { name: 'A to Z' }))
    await waitFor(() => expect(count()).toHaveTextContent('4 products'))
    expect(screen.queryByText(/left out/)).not.toBeInTheDocument()
  })

  it('keeps the recommended order and the filters when going to a product and back', async () => {
    signIn()
    const { user } = await renderAt('#/?ex=sugar&order=rec', ranked)
    await waitFor(() => expect(count()).toHaveTextContent('1 product'))
    await user.click(card('Complete bar'))
    expect(window.location.hash).toBe('#/p/complete?ex=sugar&order=rec')
  })

  it('falls back to name order when the stored profile is rejected', async () => {
    signIn('deleted.secret')
    await renderAt('#/?order=rec', ranked)
    await waitFor(() => expect(count()).toHaveTextContent('4 products'))
    expect(screen.getByRole('link', { name: 'Set your preferences' })).toBeInTheDocument()
    expect(window.localStorage.getItem(STORAGE_KEY)).toBeNull()
  })
})
