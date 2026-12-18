import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { cleanText, mapOffProduct, mergeProduct, parseIngredients, parseQuantity, splitTopLevel, type OffProduct } from './off-map'

const fixture = (code: string): OffProduct =>
  JSON.parse(readFileSync(join(import.meta.dirname, 'fixtures', `off-${code}.json`), 'utf8'))

describe('cleanText', () => {
  it('decodes HTML entities, fixes "lodised", and drops footnote markers', () => {
    expect(cleanText('Edible fats &lt; 5%, lodised Salt, *Seasoning (~Spices)')).toBe('Edible fats < 5%, Iodised Salt, Seasoning (Spices)')
    expect(cleanText('Ingredients: Sugar')).toBe('Sugar')
    expect(cleanText('10DISED SALT, todised salt, odised salt, 1odised salt')).toBe('Iodised SALT, Iodised salt, Iodised salt, Iodised salt')
    expect(cleanText('Iodised salt, iodized salt')).toBe('Iodised salt, iodized salt')
  })
})

describe('splitTopLevel', () => {
  it('splits at commas, semicolons and ". " outside brackets, keeping decimals', () => {
    expect(splitTopLevel('Sugar, Milk Solids. Cocoa (4.5%), Chocolate (sugar, cocoa butter); Salt.')).toEqual([
      'Sugar',
      'Milk Solids',
      'Cocoa (4.5%)',
      'Chocolate (sugar, cocoa butter)',
      'Salt',
    ])
  })
})

describe('parseIngredients', () => {
  it('turns bracketed lists into sub-ingredients', () => {
    expect(parseIngredients('Chocolate (sugar, cocoa butter, milk solids)')).toEqual([
      { text: 'Chocolate (sugar, cocoa butter, milk solids)', contains: [{ text: 'sugar' }, { text: 'cocoa butter' }, { text: 'milk solids' }] },
    ])
  })

  it('keeps a single bracketed item as a sub-ingredient so palm oil is not hidden', () => {
    expect(parseIngredients('Edible Vegetable Oil (Palmolein)')).toEqual([
      { text: 'Edible Vegetable Oil (Palmolein)', contains: [{ text: 'Palmolein' }] },
    ])
  })

  it('ignores percentage-only brackets', () => {
    expect(parseIngredients('Potato (89%), Cereal Products (66%) (Rice Meal (43.5%), Corn Meal (23%))')).toEqual([
      { text: 'Potato (89%)' },
      { text: 'Cereal Products (66%) (Rice Meal (43.5%), Corn Meal (23%))', contains: [{ text: 'Rice Meal' }, { text: 'Corn Meal' }] },
    ])
  })

  it('collapses additive classes that list only codes, including codes split by commas', () => {
    expect(parseIngredients('Raising Agents [INS 503(ii), 500(ii)], stabilizers - E1422, E415, Emulsifier (Soya lecithin)')).toEqual([
      { text: 'Raising Agents [INS 503(ii), 500(ii)]', id: 'raising-agent' },
      { text: 'stabilizers - E1422, E415', id: 'stabiliser' },
      { text: 'Emulsifier (Soya lecithin)', id: 'emulsifier', contains: [{ text: 'Soya lecithin' }] },
    ])
  })

  it('reads "Section: a, b" as sub-ingredients and strips "one or more of the following"', () => {
    expect(parseIngredients('Edible Vegetable Oil (Contains one or more of the following: Palmolein, Rice Bran)')).toEqual([
      { text: 'Edible Vegetable Oil (Contains one or more of the following: Palmolein, Rice Bran)', contains: [{ text: 'Palmolein' }, { text: 'Rice Bran' }] },
    ])
  })

  it('title-cases all-caps labels', () => {
    expect(parseIngredients('REFINED WHEAT FLOUR (MAIDA), SUGAR')[1]).toEqual({ text: 'Sugar' })
  })

  it('drops trailing allergen advisories', () => {
    expect(parseIngredients('Wheat flour, Sugar. Allergen information: Contains wheat. May contain nuts').map((e) => e.text)).toEqual([
      'Wheat flour',
      'Sugar',
    ])
    expect(parseIngredients('Oats, Salt. Contains Wheat, Milk').map((e) => e.text)).toEqual(['Oats', 'Salt'])
  })
})

describe('parseIngredients: real label patterns', () => {
  it('turns "Section: …" sentences into entries with sub-ingredients', () => {
    const entries = parseIngredients('Noodles: maida, palm oil. Masala TASTEMAKER: mixed spices (onion powder, cumin powder), sugar.')
    expect(entries.map((e) => [e.text, e.contains?.map((c) => c.text)])).toEqual([
      ['Noodles', ['maida', 'palm oil']],
      ['Masala TASTEMAKER', ['mixed spices (onion powder, cumin powder)', 'sugar']],
    ])
  })

  it('splits a final "and" but keeps one-ingredient phrases', () => {
    expect(parseIngredients('Beans, Onion and Cabbage').map((e) => e.text)).toEqual(['Beans', 'Onion', 'Cabbage'])
    expect(parseIngredients('Sugar, Natural and Nature Identical Flavouring Substances').map((e) => e.text)).toEqual([
      'Sugar',
      'Natural and Nature Identical Flavouring Substances',
    ])
  })

  it('splits "and" after a closing bracket, even before a flavouring', () => {
    expect(parseIngredients('Thickeners (508 & 412) and Humectant (451(i)), Flour treatment agent (516) and Nature Identical flavouring substance')).toEqual([
      { text: 'Thickeners (508 & 412)', id: 'thickener' },
      { text: 'Humectant (451(i))', id: 'humectant' },
      { text: 'Flour treatment agent (516)', id: 'flour-treatment-agent' },
      { text: 'Nature Identical flavouring substance' },
    ])
  })

  it('drops storage and facility notes, and fixes "1odised"', () => {
    expect(parseIngredients('1odised Salt, Sugar. Made in a facility that processes wheat. Store in a cool place').map((e) => e.text)).toEqual([
      'Iodised Salt',
      'Sugar',
    ])
  })
})

describe('parseQuantity', () => {
  it.each([
    ['45gm', { value: 45, unit: 'g' }],
    ['weight: 1.2 kg', { value: 1200, unit: 'g' }],
    ['500 ml', { value: 500, unit: 'ml' }],
    ['1 L', { value: 1000, unit: 'ml' }],
  ])('parses %s', (quantity, expected) => {
    expect(parseQuantity({ code: '1', quantity })).toEqual(expected)
  })

  it('falls back to product_quantity', () => {
    expect(parseQuantity({ code: '1', quantity: '70', product_quantity: 70, product_quantity_unit: 'g' })).toEqual({ value: 70, unit: 'g' })
    expect(parseQuantity({ code: '1', quantity: '70' })).toBeUndefined()
  })
})

describe('mapOffProduct', () => {
  it('maps a real Open Food Facts record (Kurkure)', () => {
    const result = mapOffProduct(fixture('8901491100519'), 'Snacks', '2026-12-01')
    if (!result.ok) throw new Error(result.reason)
    const p = result.product
    expect(p).toMatchObject({
      id: 'off-8901491100519',
      gtin: '8901491100519',
      brand: 'Kurkure',
      category: 'Snacks',
      netQuantity: { value: 78, unit: 'g' },
      offers: [],
      provenance: { source: 'openfoodfacts', url: 'https://world.openfoodfacts.org/product/8901491100519', fetchedAt: '2026-12-01' },
    })
    // OFF stores sodium in grams per 100 g; we store mg.
    expect(p.nutrition.sodiumMg).toBe(796)
    expect(p.nutrition.basis).toBe('100g')
    expect(p.ingredients[1]).toEqual({ text: 'Edible Vegetable Oil (Palmolein)', contains: [{ text: 'Palmolein' }] })
  })

  it('uses a 100 ml basis for products sold by volume', () => {
    const off = { ...fixture('8906010500016'), quantity: '250 ml' }
    const result = mapOffProduct(off, 'Beverages', '2026-12-01')
    expect(result.ok && result.product.nutrition.basis).toBe('100ml')
  })

  it('skips records without an ingredient list or required nutrients, with a reason', () => {
    expect(mapOffProduct({ ...fixture('8906010500016'), ingredients_text_en: '', ingredients_text: '' }, 'X', 'd')).toEqual({
      ok: false,
      reason: 'no ingredient list',
    })
    const noSodium = fixture('8906010500016')
    delete noSodium.nutriments!['sodium_100g']
    delete noSodium.nutriments!['salt_100g']
    expect(mapOffProduct(noSodium, 'X', 'd')).toEqual({ ok: false, reason: 'missing nutrients: sodiumMg' })
  })

  it('leaves optional nutrients absent when OFF has none', () => {
    const off = fixture('8901262070454')
    const result = mapOffProduct(off, 'Chocolates', 'd')
    expect(result.ok && 'fibreG' in result.product.nutrition).toBe(false)
  })
})

describe('mergeProduct', () => {
  it('keeps curated fields and refreshes label facts', () => {
    const fresh = mapOffProduct(fixture('8906010500016'), 'Snacks', '2026-12-02')
    if (!fresh.ok) throw new Error()
    const curated = { ...fresh.product, name: 'Simply Salted Wafers', brand: 'Balaji', category: 'Chips', notes: 'checked', ingredients: [{ text: 'Potato', id: 'potato' }], provenance: { ...fresh.product.provenance, fetchedAt: '2026-01-01' } }
    const merged = mergeProduct(curated, fresh.product)
    expect(merged).toMatchObject({ name: 'Simply Salted Wafers', brand: 'Balaji', category: 'Chips', notes: 'checked', ingredients: [{ text: 'Potato', id: 'potato' }] })
    expect(merged.provenance.fetchedAt).toBe('2026-12-02')
    expect(mergeProduct(curated, fresh.product, true).ingredients).toEqual(fresh.product.ingredients)
  })
})

describe('mapOffProduct: name', () => {
  const base: OffProduct = { code: '1', brands: 'Brand', quantity: '100 g', ingredients_text: 'Sugar, salt', nutriments: {} }
  it('falls back to the generic name when the product has no name', () => {
    // Past the name check, it stops at the next missing field (nutrients), not at "no product name".
    const got = mapOffProduct({ ...base, generic_name: 'Roasted chana' }, 'Snacks', '2026-12-01')
    expect(got).toMatchObject({ ok: false, reason: expect.stringContaining('missing nutrients') })
  })
  it('skips a product with neither', () => {
    expect(mapOffProduct(base, 'Snacks', '2026-12-01')).toMatchObject({ ok: false, reason: 'no product name' })
  })
})
