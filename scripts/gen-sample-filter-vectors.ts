/**
 * Regenerate shared/test-vectors/sample-filters.json: include/exclude lists and the product ids the
 * in-browser engine returns for them over the bundled sample catalog. The API must return the same ids
 * (backend/tests/test_parity.py). Run after changing the sample catalog or vocabulary:
 *
 *   npx tsx scripts/gen-sample-filter-vectors.ts
 */
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { validateCatalog } from '../src/domain/catalog.ts'
import { filterProducts, indexProducts } from '../src/domain/match.ts'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const read = (p: string) => JSON.parse(readFileSync(join(ROOT, p), 'utf8'))
const catalog = validateCatalog({ vocabulary: read('src/data/vocabulary.json'), products: read('src/data/products.json') })
if (catalog.errors.length) throw new Error(catalog.errors.map((e) => e.message).join('\n'))
const indexed = indexProducts(catalog.products, catalog.vocabulary)

const lists: [string[], string[]][] = [
  [[], []],
  [[], ['palm-oil']],
  [[], ['palm-oil', 'refined-wheat-flour']],
  [[], ['added-sugars']],
  [[], ['milk-and-dairy']],
  [['millets'], []],
  [['millets'], ['added-sugars']],
  [['oats'], ['palm-oil']],
  [['refined-wheat-flour'], ['palm-oil']],
  [['whole-wheat-flour'], []],
  [['sugar', 'salt'], ['palm-oil']],
  [['added-sugars'], ['milk-and-dairy', 'palm-oil']],
]
const cases = lists.map(([include, exclude]) => ({
  include,
  exclude,
  expected: filterProducts(indexed, { include, exclude })
    .map((p) => p.id)
    .sort(),
}))
writeFileSync(join(ROOT, 'shared/test-vectors/sample-filters.json'), `${JSON.stringify(cases, null, 2)}\n`)
console.log(cases.map((c) => `in=${c.include} ex=${c.exclude} → ${c.expected.length}`).join('\n'))
