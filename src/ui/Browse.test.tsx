/**
 * The browse page (product-browsing: navigation, shelf grid, quick exclusions, nutrient controls, left-out
 * note; product detail's pack mark), against the fake API.
 */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { VocabularyInput } from '../domain/vocabulary'
import { apiService } from '../sources/apiSource'
import { apiProduct } from '../test/apiFixtures'
import { fakeApi, item, type FakeApiConfig } from '../test/fakeApi'
import { testVocabulary } from '../test/fixtures'
import { App } from './App'

/** The fixture vocabulary plus the groups behind the quick exclusions. */
const vocabulary: VocabularyInput = {
  ingredients: [
    ...testVocabulary.ingredients,
    { id: 'tartrazine', name: 'Tartrazine' },
    { id: 'sucralose', name: 'Sucralose' },
    { id: 'sodium-benzoate', name: 'Sodium benzoate' },
    { id: 'msg', name: 'Monosodium glutamate' },
    { id: 'vanaspati', name: 'Vanaspati' },
  ],
  groups: [
    ...testVocabulary.groups,
    { id: 'palm-oil-group', name: 'Palm oil and derivatives', members: ['palm-oil'] },
    { id: 'refined-flours', name: 'Refined flours', members: ['refined-wheat-flour'] },
    { id: 'hydrogenated-fats', name: 'Hydrogenated fats', members: ['vanaspati'] },
    { id: 'artificial-colours', name: 'Artificial colours', members: ['tartrazine'] },
    { id: 'artificial-sweeteners', name: 'Artificial sweeteners', members: ['sucralose'] },
    { id: 'preservative-additives', name: 'Preservative additives', members: ['sodium-benzoate'] },
    { id: 'flavour-enhancer-additives', name: 'Flavour enhancer additives', members: ['msg'] },
  ],
}

const nutrition = (extra: Partial<typeof apiProduct.nutrition>) => ({ ...apiProduct.nutrition, ...extra })
const products = [
  item('muesli', { name: 'Nut muesli', shelves: ['breakfast-cereals', 'muesli-granola'], nutrition: nutrition({ proteinG: 12 }) }),
  item('palm-muesli', {
    name: 'Palm muesli',
    shelves: ['breakfast-cereals', 'muesli-granola'],
    composition: ['palm-oil', 'palm-oil-group'],
    nutrition: nutrition({ proteinG: 4 }),
  }),
  item('bar', { name: 'Peanut bar', shelves: ['protein-bars'], nutrition: nutrition({ proteinG: 22, sodiumMg: null }) }),
  item('cookie', {
    name: 'Butter cookie',
    shelves: ['biscuits-cookies'],
    composition: ['tartrazine', 'artificial-colours'],
    nutrition: nutrition({ proteinG: 5 }),
    dietMarks: ['vegetarian'],
  }),
]

const config: FakeApiConfig = { products, vocabulary }

async function renderAt(hash: string) {
  const api = fakeApi(config)
  window.history.replaceState(null, '', `/${hash}`)
  const user = userEvent.setup()
  render(<App service={apiService} />)
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
  return { user, api }
}

const count = () => screen.getByText(/^\d+ products?$/)
const names = () =>
  screen
    .getAllByRole('link')
    .filter((a) => a.getAttribute('href')?.startsWith('#/p/'))
    .map((a) => a.querySelector('.card-name')?.textContent)
const params = () => new URLSearchParams(window.location.hash.split('?')[1] ?? '')
const toggle = (name: string | RegExp) => screen.getByRole('button', { name })

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('navigation', () => {
  it('moves between Browse, Ask and Your preferences, marking the current page', async () => {
    const { user } = await renderAt('#/?ex=palm-oil-group')
    const nav = screen.getByRole('navigation', { name: 'Site' })
    expect(within(nav).getByRole('link', { name: 'Browse' })).toHaveAttribute('aria-current', 'page')

    await user.click(within(nav).getByRole('link', { name: /Ask/ }))
    expect(window.location.hash).toBe('#/ask')
    expect(screen.getByRole('heading', { name: 'Ask' })).toBeInTheDocument()
    expect(await screen.findByText(/AI search is off/)).toBeInTheDocument()
    expect(within(nav).getByRole('link', { name: /Ask/ })).toHaveAttribute('aria-current', 'page')
    expect(within(nav).getByRole('link', { name: 'Browse' })).not.toHaveAttribute('aria-current')

    await user.click(within(nav).getByRole('link', { name: 'Your preferences' }))
    expect(window.location.hash).toBe('#/preferences')
    expect(within(nav).getByRole('link', { name: 'Your preferences' })).toHaveAttribute('aria-current', 'page')

    await user.click(within(nav).getByRole('link', { name: 'Browse' }))
    await waitFor(() => expect(count()).toHaveTextContent('4 products'))
    expect(within(nav).getByRole('link', { name: 'Browse' })).toHaveAttribute('aria-current', 'page')
  })

  it('links back to Browse from the Ask page', async () => {
    const { user } = await renderAt('#/ask')
    await user.click(await screen.findByRole('link', { name: 'Browse products' }))
    expect(window.location.hash).toBe('#/')
  })
})

describe('shelves', () => {
  it('lists shelves with counts, and choosing one limits the results', async () => {
    const { user, api } = await renderAt('#/')
    const grid = screen.getByRole('region', { name: 'Shop by shelf' })
    expect(within(grid).getByRole('button', { name: /Muesli and granola/ })).toHaveTextContent('2 products · 2 fully recognised')
    expect(within(grid).queryByRole('button', { name: /Chips and crisps/ })).not.toBeInTheDocument() // empty shelf

    await user.click(within(grid).getByRole('button', { name: /Muesli and granola/ }))
    expect(params().get('shelf')).toBe('muesli-granola')
    await waitFor(() => expect(count()).toHaveTextContent('2 products'))
    expect(names()).toEqual(['Nut muesli', 'Palm muesli'])
    expect(api.requests.at(-1)?.searchParams.get('shelf')).toBe('muesli-granola')
    expect(screen.getByRole('button', { name: 'Remove shelf Muesli and granola' })).toBeInTheDocument()
    // The shelves stay in the sidebar, with the chosen one pressed; choosing it again clears it.
    const chosen = within(screen.getByRole('region', { name: 'Shop by shelf' })).getByRole('button', { name: /Muesli and granola/ })
    expect(chosen).toHaveAttribute('aria-pressed', 'true')
    await user.click(chosen)
    expect(params().get('shelf')).toBeNull()
  })

  it('removing the shelf chip keeps the other filters', async () => {
    const { user } = await renderAt('#/?ex=palm-oil-group&shelf=muesli-granola')
    await waitFor(() => expect(count()).toHaveTextContent('1 product'))
    await user.click(screen.getByRole('button', { name: 'Remove shelf Muesli and granola' }))
    expect(params().get('shelf')).toBeNull()
    expect(params().get('ex')).toBe('palm-oil-group')
    await waitFor(() => expect(count()).toHaveTextContent('3 products'))
    expect(names()).not.toContain('Palm muesli')
  })
})

describe('quick exclusions', () => {
  it('switches an exclusion on and off, with its reason', async () => {
    const { user } = await renderAt('#/')
    const palm = toggle('Palm oil')
    expect(palm).toHaveAttribute('aria-pressed', 'false')
    expect(palm).toHaveAccessibleDescription(/deforestation/)

    await user.click(palm)
    expect(params().get('ex')).toBe('palm-oil-group')
    expect(toggle('Palm oil')).toHaveAttribute('aria-pressed', 'true')
    await waitFor(() => expect(count()).toHaveTextContent('3 products'))

    await user.click(toggle('Palm oil'))
    expect(params().get('ex')).toBeNull()
  })

  it('explains each exclusion behind a "?" next to its name', async () => {
    const { user } = await renderAt('#/')
    const hint = screen.getByRole('button', { name: 'Why avoid palm oil?' })
    expect(hint).toHaveAccessibleDescription(/saturated fat/)
    // Tapping it opens the reason without switching the exclusion on.
    await user.click(hint)
    expect(hint.closest('.hint')).toHaveAttribute('data-mode', 'open')
    expect(toggle('Palm oil')).toHaveAttribute('aria-pressed', 'false')
    await user.keyboard('{Escape}')
    expect(hint.closest('.hint')).toHaveAttribute('data-mode', 'closed')
  })

  it('shows as on when the term was excluded another way', async () => {
    await renderAt('#/?ex=refined-flours')
    expect(toggle('Refined flour')).toHaveAttribute('aria-pressed', 'true')
    expect(toggle('Palm oil')).toHaveAttribute('aria-pressed', 'false')
  })

  it('"Fewer additives" adds and removes its four groups, leaving other exclusions alone', async () => {
    const { user } = await renderAt('#/?ex=palm-oil-group')
    const preset = toggle('Fewer additives')
    expect(preset).toHaveAccessibleDescription(/emulsifiers and raising agents, are still allowed/)

    await user.click(preset)
    expect(params().get('ex')?.split(',')).toEqual([
      'palm-oil-group',
      'artificial-colours',
      'artificial-sweeteners',
      'preservative-additives',
      'flavour-enhancer-additives',
    ])
    expect(toggle('Fewer additives')).toHaveAttribute('aria-pressed', 'true')
    expect(toggle('Artificial colours')).toHaveAttribute('aria-pressed', 'true')
    await waitFor(() => expect(names()).not.toContain('Butter cookie'))

    await user.click(toggle('Fewer additives'))
    expect(params().get('ex')).toBe('palm-oil-group')
  })
})

describe('nutrition', () => {
  it('a preset sets the threshold and shows a removable chip', async () => {
    const { user } = await renderAt('#/')
    await user.click(screen.getByText('Nutrition', { selector: 'summary' }))
    await user.click(toggle('Protein 10 g or more'))
    expect(params().get('protein_min')).toBe('10')
    await waitFor(() => expect(count()).toHaveTextContent('2 products'))
    expect(names()).toEqual(['Nut muesli', 'Peanut bar'])
    expect(toggle('Protein 10 g or more')).toHaveAttribute('aria-pressed', 'true')

    await user.click(screen.getByRole('button', { name: 'Remove Protein ≥ 10 g' }))
    expect(params().get('protein_min')).toBeNull()
    await waitFor(() => expect(count()).toHaveTextContent('4 products'))
  })

  it('takes a custom value, and rejects one that is not a number', async () => {
    const { user } = await renderAt('#/')
    await user.click(screen.getByText('Nutrition', { selector: 'summary' }))
    const field = screen.getByLabelText('Protein at least (g)')
    await user.type(field, '20{Enter}')
    expect(params().get('protein_min')).toBe('20')
    await waitFor(() => expect(names()).toEqual(['Peanut bar']))
    expect(screen.getByRole('button', { name: 'Remove Protein ≥ 20 g' })).toBeInTheDocument()

    const sugar = screen.getByLabelText('Sugar at most (g)')
    await user.type(sugar, 'lots{Enter}')
    expect(sugar).toHaveAttribute('aria-invalid', 'true')
    expect(params().get('sugar_max')).toBeNull()
  })

  it('says how many products were left out because their labels do not state a nutrient', async () => {
    await renderAt('#/?sodium_max=200')
    await waitFor(() => expect(count()).toHaveTextContent('3 products'))
    expect(screen.getByText("1 product was left out because its label doesn’t state sodium.")).toBeInTheDocument()
    expect(screen.getByText('Nutrition', { selector: 'summary' })).toHaveTextContent('Nutrition (1 set)')
  })

  it('reads thresholds and the shelf from the URL, ignoring invalid ones', async () => {
    const { api } = await renderAt('#/?protein_min=10&sugar_max=-3&shelf=no-such-shelf')
    expect(screen.getByRole('button', { name: 'Remove Protein ≥ 10 g' })).toBeInTheDocument()
    const sent = api.requests.find((u) => u.pathname.endsWith('/products'))!
    expect(sent.searchParams.get('protein_min')).toBe('10')
    expect(sent.searchParams.has('sugar_max')).toBe(false)
    expect(sent.searchParams.has('shelf')).toBe(false)
  })
})

describe('product detail', () => {
  it('shows the diet mark printed on the pack', async () => {
    await renderAt('#/p/cookie')
    const marks = await screen.findByRole('list', { name: 'Marks on the pack' })
    expect(marks).toHaveTextContent('Vegetarian mark on pack')
  })

  it('shows no pack mark when none is recorded', async () => {
    await renderAt('#/p/muesli')
    await screen.findByRole('heading', { name: 'Ingredients' })
    expect(screen.queryByRole('list', { name: 'Marks on the pack' })).not.toBeInTheDocument()
  })
})
