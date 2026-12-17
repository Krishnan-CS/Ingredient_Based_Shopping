/** product-browsing, "Product detail" and "Better choices on product detail" (against the fake API). */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { STORAGE_KEY } from '../profile/storage'
import { apiService } from '../sources/apiSource'
import { fakeApi, item, type FakeApiConfig } from '../test/fakeApi'
import { App } from './App'

const products = [
  item('partial', {
    name: 'Kokum bar',
    labelStatus: 'partial',
    ingredients: [
      { text: 'Rolled oats', id: 'oats', contains: [] },
      { text: 'INS 476', id: null, contains: [] },
      { text: 'Salt', id: 'salt', contains: [] },
    ],
    traces: ['almonds', 'milk-solids', 'milk-and-dairy'],
    diets: { vegetarian: 'yes', eggetarian: 'yes', vegan: 'no', jain: 'unknown' },
  }),
  item('paste', {
    name: 'Chocolate muesli',
    ingredients: [
      { text: 'Dark Chocolate Paste', id: null, contains: [{ text: 'Sugar', id: 'sugar', contains: [] }] },
      { text: 'Spices', id: 'spices', contains: [{ text: 'Kokum', id: null, contains: [] }] },
    ],
  }),
  item('missing', { name: 'Unlabelled bar', labelStatus: 'missing', ingredients: [], composition: [] }),
  item('palm', { name: 'Palm biscuit', category: 'Biscuits', composition: ['palm-oil'] }),
  item('better1', { name: 'Ragi biscuit', category: 'Biscuits' }),
  item('better2', { name: 'Oat biscuit', category: 'Biscuits' }),
]

const withProfile: FakeApiConfig = {
  products,
  profiles: { 'p1.secret': { avoid: ['palm-oil'], nutritionGoals: ['low-sugar'] } },
  fit: { palm: { eligible: false, brokenRules: [{ kind: 'avoid-ingredient', text: 'Lists palm oil, which you avoid', termId: 'palm-oil' }] } },
  alternatives: {
    palm: [
      { id: 'better1', reasons: ['Less sugar: 4 g vs 18 g per 100 g', 'Palm oil is not listed on its label, which you limit'] },
      { id: 'better2', reasons: ['More fibre: 7 g vs 2 g per 100 g'] },
    ],
  },
}

async function openDetail(hash: string, config: FakeApiConfig, profile = false) {
  if (profile) window.localStorage.setItem(STORAGE_KEY, JSON.stringify({ id: 'p1', token: 'p1.secret' }))
  fakeApi(config)
  window.history.replaceState(null, '', `/${hash}`)
  const user = userEvent.setup()
  render(<App service={apiService} />)
  await screen.findByRole('heading', { level: 1 })
  await waitFor(() => expect(screen.queryByText(/^Loading |Looking for/)).not.toBeInTheDocument())
  return user
}

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('product detail', () => {
  it('marks an unrecognised entry in its label position', async () => {
    await openDetail('#/p/partial', { products })
    const entries = screen.getAllByRole('listitem').filter((li) => li.closest('ol.ingredients'))
    expect(entries.map((li) => li.textContent)).toEqual(['Rolled oats', 'INS 476 not recognised', 'Salt'])
    expect(screen.getByText('Label').nextElementSibling).toHaveTextContent('Some ingredients not recognised')
  })

  it('flags neither a compound whose parts are all known nor a known parent of an unknown part', async () => {
    await openDetail('#/p/paste', { products })
    const entries = screen.getAllByRole('listitem').filter((li) => li.closest('ol.ingredients'))
    expect(entries.map((li) => li.firstChild?.textContent)).toEqual([
      'Dark Chocolate Paste',
      'Sugar',
      'Spices',
      'Kokum not recognised',
    ])
  })

  it('shows "may contain" apart from the ingredients, without repeating a group', async () => {
    await openDetail('#/p/partial', { products })
    expect(screen.getByText('May contain:').parentElement).toHaveTextContent('May contain: almonds, milk solids')
  })

  it('shows diet compatibility from the label', async () => {
    await openDetail('#/p/partial', { products })
    const diets = screen.getByRole('list', { name: 'Diet, from the label' })
    expect(within(diets).getAllByRole('listitem').map((li) => li.textContent)).toEqual([
      'Vegetarian',
      'Eggetarian',
      'Not vegan',
      'Not known to be Jain',
    ])
  })

  it('says when there is no ingredient list', async () => {
    await openDetail('#/p/missing', { products })
    expect(screen.getByText(/No ingredient list is available for this product/)).toBeInTheDocument()
  })

  it('has no fit statement or better choices without preferences', async () => {
    await openDetail('#/p/palm', { products })
    expect(screen.queryByText(/your preferences/)).not.toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'Better choices' })).not.toBeInTheDocument()
  })
})

describe('better choices', () => {
  it('says which rule the product breaks and lists better choices with reasons', async () => {
    await openDetail('#/p/palm?ex=sugar', withProfile, true)
    const fit = screen.getByRole('region', { name: "Doesn't fit your preferences" })
    expect(fit).toHaveTextContent('Lists palm oil, which you avoid')

    const better = screen.getByRole('region', { name: 'Better choices' })
    const links = within(better).getAllByRole('link')
    expect(links).toHaveLength(2)
    expect(links[0]).toHaveTextContent('Ragi biscuit')
    expect(links[0]).toHaveTextContent('Less sugar: 4 g vs 18 g per 100 g')
    expect(links[0]).toHaveAttribute('href', '#/p/better1?ex=sugar')
  })

  it('opens a better choice, and going back returns to the previous product', async () => {
    const user = await openDetail('#/p/palm', withProfile, true)
    await user.click(within(screen.getByRole('region', { name: 'Better choices' })).getAllByRole('link')[0])
    expect(await screen.findByRole('heading', { level: 1, name: 'Ragi biscuit' })).toBeInTheDocument()
    expect(screen.getByText(/Fits your preferences/)).toBeInTheDocument()

    window.history.back()
    expect(await screen.findByRole('heading', { level: 1, name: 'Palm biscuit' })).toBeInTheDocument()
  })

  it('shows a calm message when there are no better choices', async () => {
    await openDetail('#/p/better1', withProfile, true)
    expect(screen.getByText('No better choices in biscuits for your preferences.')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})
