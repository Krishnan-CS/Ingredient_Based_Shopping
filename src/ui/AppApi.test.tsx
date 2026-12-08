/** The real app wired to apiService, with fetch mocked as the catalog API. */
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, it, vi } from 'vitest'
import { App } from './App'
import { apiService } from '../sources/apiSource'
import { apiProduct } from '../test/apiFixtures'
import { testVocabulary } from '../test/fixtures'

afterEach(() => vi.unstubAllGlobals())

it('suggests from the API vocabulary and shows API results', async () => {
  vi.stubGlobal('fetch', async (input: string) => {
    const url = new URL(input, 'http://localhost')
    const body =
      url.pathname === '/api/v1/vocabulary'
        ? {
            ingredients: testVocabulary.ingredients.map((i) => ({ synonyms: [], ...i })),
            groups: testVocabulary.groups.map((g) => ({ synonyms: [], rationale: null, ...g })),
            counts: { 'refined-wheat-flour': 1 },
          }
        : url.pathname === '/api/v1/shelves'
          ? { shelves: [{ id: 'snack-bars', name: 'Snack and nut bars', products: 1, complete: 1 }] }
          : { items: [apiProduct], total: 1, limit: 100, offset: 0, nextOffset: null, ignoredTerms: [] }
    return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })
  })
  window.history.replaceState(null, '', '/#/')
  const user = userEvent.setup()
  render(<App service={apiService} />)

  expect(await screen.findByText('1 product')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: /Oat bar/ })).toHaveTextContent('₹40')

  await user.type(screen.getByRole('combobox'), 'maid')
  expect(screen.getByRole('option', { name: /Refined wheat flour/ })).toHaveTextContent('Refined wheat flour — maida')
})
