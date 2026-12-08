import type { NetQuantity, Offer, Product } from '../domain/types'

const inr = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 2, minimumFractionDigits: 0 })

export const formatInr = (n: number) => inr.format(n)

/** "Quantity not stated" when the source's quantity could not be read. */
export function formatQuantity(q: NetQuantity | undefined): string {
  if (!q) return 'Quantity not stated'
  if (q.unit === 'pieces') return `${q.value} ${q.value === 1 ? 'piece' : 'pieces'}`
  if (q.value >= 1000) return `${+(q.value / 1000).toFixed(2)} ${q.unit === 'g' ? 'kg' : 'L'}`
  return `${q.value} ${q.unit}`
}

/** Lowest price among offers not marked unavailable, or null. */
export function lowestPrice(offers: Offer[]): number | null {
  const prices = offers.filter((o) => o.available !== false).map((o) => o.priceInr)
  return prices.length ? Math.min(...prices) : null
}

export function priceLabel(p: Product): string {
  const price = lowestPrice(p.offers)
  return price === null ? 'Price unavailable' : formatInr(price)
}

export const productHref = (id: string, query: string) => `#/p/${encodeURIComponent(id)}${query ? `?${query}` : ''}`
export const resultsHref = (query: string) => `#/${query ? `?${query}` : ''}`
