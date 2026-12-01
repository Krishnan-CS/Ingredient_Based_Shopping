/**
 * Report catalog problems, grouping unresolved ingredient text by how often it
 * appears so synonyms can be added to vocabulary.json in bulk.
 *
 *   npm run catalog:check
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { validateCatalog } from '../src/domain/catalog.ts'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const read = (p: string) => JSON.parse(readFileSync(join(ROOT, p), 'utf8'))

const { products, errors } = validateCatalog({ vocabulary: read('src/data/vocabulary.json'), products: read('src/data/products.json') })

const unresolved = new Map<string, string[]>()
const other: string[] = []
for (const e of errors) {
  const m = /unresolved ingredient "(.*)"$/.exec(e.message)
  if (m) unresolved.set(m[1], [...(unresolved.get(m[1]) ?? []), e.productId ?? '?'])
  else other.push(e.message)
}

console.log(`${products.length} valid products, ${errors.length} errors.`)
if (other.length) console.log(`\nOther errors:\n  ${other.join('\n  ')}`)
if (unresolved.size) {
  console.log(`\nUnresolved ingredient text (${unresolved.size}):`)
  for (const [text, ids] of [...unresolved].sort((a, b) => b[1].length - a[1].length)) {
    console.log(`  ${String(ids.length).padStart(3)}  ${text}   [${ids.slice(0, 3).join(', ')}${ids.length > 3 ? ', …' : ''}]`)
  }
}
process.exit(errors.length ? 1 : 0)
