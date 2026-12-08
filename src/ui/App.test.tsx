import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { App } from './App'
import type { ProductSource } from '../sources/ProductSource'
import { localService } from '../sources/localService'
import { makeProduct, baseNutrition, testCatalog, testVocabulary } from '../test/fixtures'

const source: ProductSource = { id: 'test', load: async () => testCatalog }

async function renderAt(hash: string, src: ProductSource = source) {
  window.history.replaceState(null, '', `/${hash}`)
  const user = userEvent.setup()
  render(<App service={localService(src)} />)
  await settled()
  return user
}

/** Wait until nothing on the page is still loading. */
async function settled() {
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
}

const count = () => screen.getByText(/^\d+ products?$/)

beforeEach(() => {
  window.history.replaceState(null, '', '/')
})

describe('results and URL state', () => {
  it('shows every product with no filters, with a live count', async () => {
    await renderAt('#/')
    expect(count()).toHaveTextContent('6 products')
    expect(count()).toHaveAttribute('aria-live', 'polite')
  })

  it('restores filters from the URL and ignores unknown terms', async () => {
    await renderAt('#/?in=oats&ex=added-sugars,xyz')
    const filters = screen.getByRole('region', { name: 'Ingredient filters' })
    expect(within(filters).getByText('Oats')).toBeInTheDocument()
    expect(within(filters).getByText('Added sugars')).toBeInTheDocument()
    expect(within(filters).queryByText('xyz')).not.toBeInTheDocument()
    expect(count()).toHaveTextContent('1 product')
  })

  it('writes filter changes to the URL without adding history entries', async () => {
    const user = await renderAt('#/')
    const before = window.history.length
    await user.type(screen.getByRole('combobox'), 'palm')
    await user.keyboard('{Enter}')
    expect(window.location.hash).toBe('#/?ex=palm-oil')
    expect(window.history.length).toBe(before)
  })
})

describe('filter builder', () => {
  it('adds a term with the keyboard only, defaulting to Exclude', async () => {
    const user = await renderAt('#/')
    expect(screen.getByRole('button', { name: /Exclude/ })).toHaveAttribute('aria-pressed', 'true')
    const input = screen.getByRole('combobox')
    await user.click(input)
    await user.keyboard('maid')
    expect(input).toHaveAttribute('aria-expanded', 'true')
    const option = screen.getByRole('option', { name: /Refined wheat flour/ })
    expect(option).toHaveTextContent('Refined wheat flour — maida')
    expect(option).toHaveAttribute('aria-selected', 'true')
    await user.keyboard('{ArrowDown}{ArrowUp}{Enter}')
    expect(screen.getByRole('button', { name: 'Remove Refined wheat flour from exclude' })).toBeInTheDocument()
    expect(input).toHaveValue('')
    expect(count()).toHaveTextContent('5 products')
  })

  it('adds to Include when Include is chosen, and shows a + glyph', async () => {
    const user = await renderAt('#/')
    await user.click(screen.getByRole('button', { name: /Include/ }))
    await user.type(screen.getByRole('combobox'), 'oats{Enter}')
    const chip = screen.getByRole('button', { name: 'Remove Oats from include' }).closest('li')!
    expect(chip).toHaveTextContent('+')
    expect(count()).toHaveTextContent('2 products')
  })

  it('picking Palm oil with Exclude adds an exclude chip and updates results', async () => {
    const user = await renderAt('#/')
    await user.type(screen.getByRole('combobox'), 'palm')
    await user.click(screen.getByRole('option', { name: /Palm oil/ }))
    const chip = screen.getByRole('button', { name: 'Remove Palm oil from exclude' }).closest('li')!
    expect(chip).toHaveTextContent('−')
    expect(count()).toHaveTextContent('5 products')
  })

  it('shows a group badge and the current state of selected terms', async () => {
    const user = await renderAt('#/?ex=sugar')
    await user.type(screen.getByRole('combobox'), 'sug')
    expect(within(screen.getByRole('option', { name: /Added sugars/ })).getByText('group')).toBeInTheDocument()
    expect(within(screen.getByRole('option', { name: /^Sugar/ })).getByText('Excluded')).toBeInTheDocument()
  })

  it('tells the user when nothing matches and adds nothing', async () => {
    const user = await renderAt('#/')
    await user.type(screen.getByRole('combobox'), 'unobtainium{Enter}')
    expect(screen.getByText(/No matching ingredient/)).toBeInTheDocument()
    expect(window.location.hash).toBe('#/')
    expect(count()).toHaveTextContent('6 products')
  })

  it('removes one chip, and clears all', async () => {
    const user = await renderAt('#/?ex=palm-oil,sugar')
    await user.click(screen.getByRole('button', { name: 'Remove Sugar from exclude' }))
    expect(window.location.hash).toBe('#/?ex=palm-oil')
    await user.click(screen.getByRole('button', { name: 'Clear all' }))
    expect(window.location.hash).toBe('#/')
    expect(count()).toHaveTextContent('6 products')
  })

  it('tells include and exclude chips apart without colour', async () => {
    await renderAt('#/?in=oats&ex=palm-oil')
    expect(screen.getByRole('heading', { name: 'Include' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Exclude' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Remove Oats from include' }).closest('li')).toHaveTextContent('+')
    expect(screen.getByRole('button', { name: 'Remove Palm oil from exclude' }).closest('li')).toHaveTextContent('−')
  })
})

describe('results list', () => {
  it('shows "No … listed" on every result when excluding', async () => {
    await renderAt('#/?ex=palm-oil')
    const cards = screen.getAllByRole('link', { name: /Product / })
    expect(cards).toHaveLength(5)
    for (const card of cards) expect(card).toHaveTextContent('No palm oil listed')
  })

  it('shows quantity and "Price unavailable" when there are no offers', async () => {
    await renderAt('#/')
    const card = screen.getAllByRole('link', { name: /Product / })[0]
    expect(card).toHaveTextContent('100 g')
    expect(card).toHaveTextContent('Price unavailable')
  })

  it('shows the lowest available offer price', async () => {
    const withOffers: ProductSource = {
      id: 'offers',
      load: async () => ({
        vocabulary: testVocabulary,
        products: [
          makeProduct('priced', [{ text: 'Oats' }], {
            offers: [
              { source: 'a', priceInr: 55 },
              { source: 'b', priceInr: 40 },
              { source: 'c', priceInr: 10, available: false },
            ],
          }),
        ],
      }),
    }
    await renderAt('#/', withOffers)
    expect(screen.getByRole('link', { name: /Product priced/ })).toHaveTextContent('₹40')
  })

  it('shows an empty state naming the filters, with clear all', async () => {
    const user = await renderAt('#/?in=almonds&ex=added-sugars')
    expect(count()).toHaveTextContent('0 products')
    expect(screen.getByText('No products match these filters.')).toBeInTheDocument()
    expect(screen.getByText('Must contain: Almonds')).toBeInTheDocument()
    expect(screen.getByText('Must not contain: Added sugars')).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Clear all filters' }))
    await settled()
    expect(count()).toHaveTextContent('6 products')
  })
})

describe('product detail', () => {
  it('opens from a result, highlights included terms, and goes back with the filters', async () => {
    const user = await renderAt('#/?in=oats&ex=palm-oil')
    await user.click(screen.getByRole('link', { name: /Product oat-almond-bar/ }))
    expect(window.location.hash).toBe('#/p/oat-almond-bar?in=oats&ex=palm-oil')
    expect(await screen.findByRole('heading', { level: 1, name: 'Product oat-almond-bar' })).toBeInTheDocument()

    const ingredients = screen.getByRole('region', { name: 'Ingredients' })
    const items = within(ingredients).getAllByRole('listitem')
    expect(items.map((li) => li.textContent)).toEqual([expect.stringContaining('Rolled Oats 40%'), 'Almonds', 'Jaggery'])
    expect(within(ingredients).getByText('Rolled Oats 40%').tagName).toBe('MARK')
    expect(within(ingredients).getByText('Almonds').tagName).not.toBe('MARK')

    // Browser back returns to the results with the same filters.
    await act(async () => {
      window.history.back()
      await new Promise((r) => window.addEventListener('popstate', r, { once: true }))
    })
    expect(window.location.hash).toBe('#/?in=oats&ex=palm-oil')
    expect(await screen.findByText('2 products')).toBeInTheDocument()
  })

  it('has a back link that keeps the filters', async () => {
    await renderAt('#/p/oat-plain?in=oats')
    expect(screen.getByRole('link', { name: '← Back to results' })).toHaveAttribute('href', '#/?in=oats')
  })

  it('shows nested sub-ingredients in label order', async () => {
    await renderAt('#/p/choc-cookie')
    const ingredients = screen.getByRole('region', { name: 'Ingredients' })
    const nested = within(ingredients).getAllByRole('list')[1]
    expect(within(nested).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['sugar', 'cocoa butter', 'milk solids'])
  })

  it('highlights members of an included group', async () => {
    await renderAt('#/p/oat-almond-bar?in=added-sugars')
    expect(screen.getByText('Jaggery').tagName).toBe('MARK')
  })

  it('shows "Product not found" for an unknown id, with a link back', async () => {
    await renderAt('#/p/nope')
    expect(screen.getByRole('heading', { name: 'Product not found' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to search' })).toHaveAttribute('href', '#/')
  })
})

describe('nutrition table', () => {
  const beverage: ProductSource = {
    id: 'bev',
    load: async () => ({
      vocabulary: testVocabulary,
      products: [makeProduct('juice', [{ text: 'Sugar' }], { netQuantity: { value: 200, unit: 'ml' }, nutrition: { ...baseNutrition, basis: '100ml', fibreG: 1.5 } })],
    }),
  }

  it('states "per 100 ml" for a beverage', async () => {
    await renderAt('#/p/juice', beverage)
    expect(screen.getByRole('columnheader', { name: 'per 100 ml' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /Dietary fibre/ })).toHaveTextContent('1.5 g')
  })

  it('shows "—" for an unknown nutrient, not 0', async () => {
    await renderAt('#/p/oat-plain')
    expect(screen.getByRole('columnheader', { name: 'per 100 g' })).toBeInTheDocument()
    expect(screen.getByRole('row', { name: /Dietary fibre/ })).toHaveTextContent('—')
    expect(screen.getByRole('row', { name: /Sodium/ })).toHaveTextContent('300 mg')
  })
})

describe('footer', () => {
  it.each(['#/', '#/p/oat-plain', '#/preferences'])('shows the crowdsourced-data disclaimer and credits Open Food Facts on %s', async (hash) => {
    await renderAt(hash)
    const footer = screen.getByRole('contentinfo')
    expect(footer).toHaveTextContent('Product data is crowdsourced from Open Food Facts and may be incomplete or out of date.')
    expect(footer).toHaveTextContent('Always check the pack')
    expect(within(footer).getByRole('link', { name: 'Open Food Facts' })).toHaveAttribute('href', 'https://world.openfoodfacts.org')
    expect(within(footer).getByRole('link', { name: /ODbL/ })).toHaveAttribute('href', 'https://opendatacommons.org/licenses/odbl/1-0/')
  })
})
