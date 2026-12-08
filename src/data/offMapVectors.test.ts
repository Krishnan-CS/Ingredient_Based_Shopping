// The TypeScript sample importer and the Python bulk importer map OFF records the same way:
// both run shared/test-vectors/off-map/api-records.json (backend/tests/test_off_map.py).
import { describe, expect, it } from 'vitest'
import { mapOffProduct, type OffProduct } from '../../scripts/off-map'
import cases from '../../shared/test-vectors/off-map/api-records.json'

describe('shared vectors: OFF record mapping', () => {
  it.each(cases)('$name', ({ product, expected }) => {
    const result = mapOffProduct(product as OffProduct, 'Other', '2026-12-01')
    if (!result.ok) throw new Error(result.reason)
    const { name, brand, netQuantity, nutrition } = result.product
    expect({ name, brand, netQuantity, nutrition }).toEqual(expected)
  })
})
