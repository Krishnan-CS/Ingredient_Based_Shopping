/** The Ask page (spec: ask) against the fake API: submitting, chips, results, editing without the model, the
 * hand-off to Browse and the unavailable state. */
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { components } from '../api/schema'
import type { VocabularyInput } from '../domain/vocabulary'
import { apiService } from '../sources/apiSource'
import { apiProduct } from '../test/apiFixtures'
import { fakeApi, item, type FakeApiConfig } from '../test/fakeApi'
import { testVocabulary } from '../test/fixtures'
import { App } from './App'
import { browseQuery } from './askFilters'

type ApiAskFilters = components['schemas']['AskFilters']

const vocabulary: VocabularyInput = {
  ingredients: [...testVocabulary.ingredients, { id: 'tartrazine', name: 'Tartrazine' }],
  groups: [
    ...testVocabulary.groups,
    { id: 'artificial-colours', name: 'Artificial colours', members: ['tartrazine'] },
    { id: 'artificial-sweeteners', name: 'Artificial sweeteners', members: ['tartrazine'] },
    { id: 'preservative-additives', name: 'Preservative additives', members: ['tartrazine'] },
    { id: 'flavour-enhancer-additives', name: 'Flavour enhancer additives', members: ['tartrazine'] },
  ],
}

const nutrition = (extra: Partial<typeof apiProduct.nutrition>) => ({ ...apiProduct.nutrition, ...extra })
const products = [
  item('oat-muesli', {
    name: 'Oat muesli',
    shelves: ['muesli-granola'],
    composition: ['oats'],
    nutrition: nutrition({ proteinG: 12, addedSugarsG: 2 }),
  }),
  item('plain-muesli', {
    name: 'Plain muesli',
    shelves: ['muesli-granola'],
    composition: ['rice'],
    nutrition: nutrition({ proteinG: 11, addedSugarsG: 3 }),
  }),
  item('colour-muesli', {
    name: 'Colourful muesli',
    shelves: ['muesli-granola'],
    composition: ['oats', 'tartrazine', 'artificial-colours'],
    nutrition: nutrition({ proteinG: 15, addedSugarsG: 1 }),
  }),
  item('weak-muesli', { name: 'Weak muesli', shelves: ['muesli-granola'], nutrition: nutrition({ proteinG: 4, addedSugarsG: 1 }) }),
  item('cookie', { name: 'Cookie', shelves: ['biscuits-cookies'] }),
]

const interpretation: ApiAskFilters = {
  shelf: 'muesli-granola',
  include: ['oats'],
  avoid: [],
  prefer: [],
  limit: [],
  nutrients: { added_sugar_max: 5, protein_min: 10 },
  diet: null,
  fewerAdditives: true,
}

const REQUEST = 'muesli with oats, low added sugars, high protein and clean ingredients, cheap'

async function renderAsk(ask: FakeApiConfig['ask'] = { enabled: true, answer: { interpretation, notUnderstood: ['cheap'] } }) {
  const api = fakeApi({ products, vocabulary, ask })
  window.history.replaceState(null, '', '/#/ask')
  const user = userEvent.setup()
  render(<App service={apiService} />)
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
  return { user, api }
}

async function submit(user: ReturnType<typeof userEvent.setup>, text = REQUEST) {
  await user.type(await screen.findByRole('textbox', { name: /Describe what you are looking for/ }), text)
  await user.click(screen.getByRole('button', { name: 'Ask' }))
  await screen.findByRole('heading', { name: 'Here’s what I understood' })
  await waitFor(() => expect(screen.queryByText(/^Loading /)).not.toBeInTheDocument())
}

const understood = () => screen.getByRole('region', { name: 'Here’s what I understood' })
const names = () =>
  screen
    .getAllByRole('link')
    .filter((a) => a.getAttribute('href')?.startsWith('#/p/'))
    .map((a) => a.querySelector('.card-name')?.textContent)
const asks = (api: ReturnType<typeof fakeApi>) => api.posted.filter((p) => p.path === '/ask')

beforeEach(() => window.localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

describe('asking', () => {
  it('counts characters, offers examples and sends the request', async () => {
    const { user, api } = await renderAsk()
    const box = await screen.findByRole('textbox', { name: /Describe what you are looking for/ })
    expect(box).toHaveAttribute('maxLength', '500')
    expect(screen.getByText(/^0 of 500 characters/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'maida free biscuits' }))
    expect(box).toHaveValue('maida free biscuits')
    expect(screen.getByText(/^19 of 500 characters/)).toBeInTheDocument()

    await user.clear(box)
    await submit(user)
    expect(asks(api)).toEqual([{ path: '/ask', body: { query: REQUEST } }])
  })

  it('shows what it understood as chips by kind, and what it did not', async () => {
    const { user } = await renderAsk()
    await submit(user)
    const chips = understood()
    expect(within(chips).getByRole('heading', { name: 'Shelf' })).toBeInTheDocument()
    expect(within(chips).getByText('Muesli and granola')).toBeInTheDocument()
    expect(within(chips).getByRole('button', { name: 'Remove Oats from must contain' })).toBeInTheDocument()
    expect(within(chips).getByText('Protein ≥ 10 g')).toBeInTheDocument()
    expect(within(chips).getByText('Added sugars ≤ 5 g')).toBeInTheDocument()
    expect(within(chips).getByText('Fewer additives')).toBeInTheDocument()
    expect(within(chips).getByText(/Not understood:/).parentElement).toHaveTextContent('Not understood: cheap.')
  })

  it('lists the matching products with result cards', async () => {
    const { user } = await renderAsk()
    await submit(user)
    // Oats, muesli shelf, protein ≥ 10, added sugars ≤ 5, no artificial colours.
    expect(names()).toEqual(['Oat muesli'])
    expect(screen.getByText('1 product')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Oat muesli/ })).toHaveTextContent('No artificial colours listed')
  })

  it('notes when saved preferences were applied', async () => {
    const { user } = await renderAsk({ enabled: true, answer: { interpretation }, savedPreferencesApplied: true })
    await submit(user)
    expect(within(understood()).getByText(/Your saved diet and avoided ingredients also apply/)).toBeInTheDocument()
  })

  it('says when the request is too long', async () => {
    const { user } = await renderAsk()
    const box = await screen.findByRole('textbox', { name: /Describe what you are looking for/ })
    await user.click(box)
    await user.paste('x'.repeat(600))
    expect((box as HTMLTextAreaElement).value).toHaveLength(500)
    expect(screen.getByText(/^500 of 500 characters/)).toBeInTheDocument()
  })
})

describe('editing the interpretation', () => {
  it('removing a chip updates the results without asking the model again', async () => {
    const { user, api } = await renderAsk()
    await submit(user)
    expect(names()).toEqual(['Oat muesli'])

    await user.click(within(understood()).getByRole('button', { name: 'Remove Oats from must contain' }))
    await waitFor(() => expect(names()).toEqual(['Oat muesli', 'Plain muesli']))
    expect(within(understood()).queryByText('Oats')).not.toBeInTheDocument()

    await user.click(within(understood()).getByRole('button', { name: 'Remove Fewer additives' }))
    await waitFor(() => expect(names()).toEqual(['Colourful muesli', 'Oat muesli', 'Plain muesli']))

    expect(asks(api)).toHaveLength(1)
    const edits = api.posted.filter((p) => p.path === '/ask/results')
    expect(edits).toHaveLength(2)
    expect(edits[1].body).toMatchObject({ interpretation: { include: [], fewerAdditives: false }, offset: 0 })
  })

  it('opens the filters in Browse', async () => {
    const { user } = await renderAsk()
    await submit(user)
    const link = within(understood()).getByRole('link', { name: 'Open in Browse' })
    const params = new URLSearchParams(link.getAttribute('href')!.split('?')[1])
    expect(params.get('shelf')).toBe('muesli-granola')
    expect(params.get('in')).toBe('oats')
    expect(params.get('ex')).toBe('artificial-colours,artificial-sweeteners,preservative-additives,flavour-enhancer-additives')
    expect(params.get('protein_min')).toBe('10')
    expect(params.get('added_sugar_max')).toBe('5')
    expect(params.has('order')).toBe(false)

    await user.click(link)
    await waitFor(() => expect(screen.getByText(/^\d+ products?$/)).toHaveTextContent('1 product'))
    expect(names()).toEqual(['Oat muesli'])
  })

  it('says what Browse cannot carry over', async () => {
    const withPrefs = { ...interpretation, prefer: ['oats'], include: [], diet: 'vegan' as const }
    const { user } = await renderAsk({ enabled: true, answer: { interpretation: withPrefs } })
    await submit(user)
    expect(within(understood()).getByText(/Browse has no Prefer or the diet filter/)).toBeInTheDocument()
    expect(browseQuery({ ...withPrefs, shelf: 'muesli-granola', nutrients: {} } as never)).toContain('order=rec')
  })
})

describe('unavailable', () => {
  it('says AI search is off when the status says so, and links to Browse', async () => {
    const { user, api } = await renderAsk({ enabled: false })
    expect(await screen.findByText('AI search is off right now.')).toBeInTheDocument()
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument()
    await user.click(screen.getByRole('link', { name: 'Browse products' }))
    expect(window.location.hash).toBe('#/')
    expect(asks(api)).toHaveLength(0)
  })

  it('switches to the off state when a request gets a 503', async () => {
    const { user } = await renderAsk({ enabled: true, answer: 'unavailable' })
    await user.type(await screen.findByRole('textbox', { name: /Describe what you are looking for/ }), 'oats')
    await user.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText('AI search is off right now.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Browse products' })).toHaveAttribute('href', '#/')
  })
})
