/** Loading, unavailable and retry states, and out-of-order responses (product-browsing › Loading and unavailable states). */
import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { App } from './App'
import type { CatalogService, ProductPage } from '../sources/CatalogService'
import type { FilterState } from '../domain/types'
import { localService } from '../sources/localService'
import { testCatalog } from '../test/fixtures'

const real = localService({ id: 'test', load: async () => testCatalog })

interface Pending {
  filters: FilterState
  resolve: () => Promise<void>
  reject: () => void
}

/** A service whose searches wait until the test releases them, in any order. */
function controlledService() {
  const pending: Pending[] = []
  let down = false
  const service: CatalogService = {
    id: 'controlled',
    loadVocabulary: (signal) => real.loadVocabulary(signal),
    getProduct: (id, signal) => real.getProduct(id, signal),
    loadShelves: (signal) => real.loadShelves(signal),
    searchProducts(filters, page, signal) {
      return new Promise<ProductPage>((resolve, reject) => {
        if (down) return reject(new Error('service down'))
        pending.push({
          filters,
          resolve: async () => resolve(await real.searchProducts(filters, page, signal)),
          reject: () => reject(new Error('service down')),
        })
      })
    },
  }
  return {
    service,
    pending,
    setDown: (value: boolean) => {
      down = value
    },
  }
}

const count = () => screen.getByText(/^(\d+ products?|Loading products…|Products could not be loaded)$/)

beforeEach(() => {
  window.history.replaceState(null, '', '/')
  vi.spyOn(console, 'warn').mockImplementation(() => {})
})

async function start(hash: string, service: CatalogService) {
  window.history.replaceState(null, '', `/${hash}`)
  const user = userEvent.setup()
  render(<App service={service} />)
  await screen.findByRole('combobox')
  return user
}

describe('loading and unavailable states', () => {
  it('shows loading while results arrive, with the filter chips still usable', async () => {
    const c = controlledService()
    const user = await start('#/?ex=palm-oil,sugar', c.service)
    expect(count()).toHaveTextContent('Loading products…')
    expect(screen.getByRole('region', { name: 'Ingredient filters' })).toBeInTheDocument()

    // Chips work while loading.
    await user.click(screen.getByRole('button', { name: 'Remove Sugar from exclude' }))
    expect(window.location.hash).toBe('#/?ex=palm-oil')

    await act(async () => {
      for (const p of c.pending) await p.resolve()
    })
    await waitFor(() => expect(count()).toHaveTextContent('5 products'))
  })

  it('says products could not be loaded, keeps the chips, and recovers on retry', async () => {
    const c = controlledService()
    c.setDown(true)
    const user = await start('#/?ex=palm-oil', c.service)

    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent('Couldn’t load products.')
    // Not presented as "no products match".
    expect(screen.queryByText('No products match these filters.')).not.toBeInTheDocument()
    const filters = screen.getByRole('region', { name: 'Ingredient filters' })
    expect(within(filters).getByText('Palm oil')).toBeInTheDocument()
    expect(window.location.hash).toBe('#/?ex=palm-oil')

    c.setDown(false)
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    await act(async () => {
      for (const p of c.pending) await p.resolve()
    })
    await waitFor(() => expect(count()).toHaveTextContent('5 products'))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('shows only the latest filters’ results when responses arrive out of order', async () => {
    const c = controlledService()
    const user = await start('#/', c.service)
    await act(async () => c.pending.shift()!.resolve())
    await waitFor(() => expect(count()).toHaveTextContent('6 products'))

    // Two quick changes: exclude palm oil, then also sugar.
    await user.type(screen.getByRole('combobox'), 'palm')
    await user.keyboard('{Enter}')
    await user.type(screen.getByRole('combobox'), 'sugar')
    await user.keyboard('{Enter}')
    expect(c.pending.map((p) => p.filters.exclude)).toEqual([['palm-oil'], ['palm-oil', 'sugar']])

    // Excluding palm oil alone matches 5 fixture products; palm oil and sugar together, 4.
    const [first, second] = c.pending
    await act(async () => second.resolve())
    await waitFor(() => expect(count()).toHaveTextContent('4 products'))
    await act(async () => first.resolve()) // the stale answer arrives late
    expect(count()).toHaveTextContent('4 products')
  })

  it('offers retry when the vocabulary cannot be loaded, keeping the URL', async () => {
    let fail = true
    const service: CatalogService = {
      ...real,
      loadVocabulary: (signal) => (fail ? Promise.reject(new Error('down')) : real.loadVocabulary(signal)),
    }
    window.history.replaceState(null, '', '/#/?ex=palm-oil')
    const user = userEvent.setup()
    render(<App service={service} />)
    const alert = await screen.findByRole('alert')
    expect(window.location.hash).toBe('#/?ex=palm-oil')
    fail = false
    await user.click(within(alert).getByRole('button', { name: 'Try again' }))
    await waitFor(() => expect(count()).toHaveTextContent('5 products'))
  })
})
