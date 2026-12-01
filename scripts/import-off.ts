/**
 * Offline importer: fetch products from Open Food Facts by barcode and merge
 * them into src/data/products.json. Runs at authoring time only; the app never
 * calls Open Food Facts.
 *
 *   npm run import:off                        # import every barcode in scripts/off-barcodes.txt
 *   npm run import:off -- --refresh-ingredients   # also overwrite curated ingredient lists
 *   npm run import:off -- --only=8901719134845    # one product
 *
 * Barcode file format, one product per line: `<barcode> <Category>  # optional comment`.
 * Data © Open Food Facts contributors, under the Open Database License (ODbL).
 */
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { mapOffProduct, mergeProduct, OFF_PRODUCT_FIELDS, type CatalogProductJson, type OffProduct } from './off-map.ts'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const BARCODES = join(ROOT, 'scripts/off-barcodes.txt')
const OUTPUT = join(ROOT, 'src/data/products.json')
const USER_AGENT = 'IngredientShoppingPrototype/0.1 (offline catalog import)'
const MIN_INTERVAL_MS = 1100

const args = process.argv.slice(2)
const refreshIngredients = args.includes('--refresh-ingredients')
const only = args.find((a) => a.startsWith('--only='))?.slice('--only='.length)

interface BarcodeLine {
  code: string
  category: string
}

function readBarcodes(): BarcodeLine[] {
  return readFileSync(BARCODES, 'utf8')
    .split('\n')
    .map((line) => line.replace(/#.*$/, '').trim())
    .filter(Boolean)
    .map((line) => {
      const [code, ...rest] = line.split(/\s+/)
      if (!/^\d{8,14}$/.test(code) || rest.length === 0) throw new Error(`Bad line in off-barcodes.txt: "${line}"`)
      return { code, category: rest.join(' ') }
    })
}

const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms))
let lastRequest = 0

async function fetchProduct(code: string): Promise<OffProduct | null> {
  const url = `https://world.openfoodfacts.org/api/v2/product/${code}.json?fields=${OFF_PRODUCT_FIELDS}`
  for (let attempt = 1; attempt <= 4; attempt++) {
    const wait = lastRequest + MIN_INTERVAL_MS - Date.now()
    if (wait > 0) await sleep(wait)
    lastRequest = Date.now()
    const res = await fetch(url, { headers: { 'User-Agent': USER_AGENT, Accept: 'application/json' } })
    if (res.status === 404) return null
    const type = res.headers.get('content-type') ?? ''
    if (res.ok && type.includes('json')) {
      const body = (await res.json()) as { status: number; product?: OffProduct }
      return body.status === 1 && body.product ? { ...body.product, code } : null
    }
    // 429/503 or an HTML "temporarily unavailable" page: back off and retry.
    await sleep(5000 * attempt)
  }
  throw new Error(`Open Food Facts kept refusing ${code}`)
}

async function main() {
  const lines = readBarcodes().filter((l) => !only || l.code === only)
  const existing: CatalogProductJson[] = existsSync(OUTPUT) ? JSON.parse(readFileSync(OUTPUT, 'utf8')) : []
  const byGtin = new Map(existing.map((p) => [p.gtin, p]))
  const fetchedAt = new Date().toISOString().slice(0, 10)

  const imported = new Map<string, CatalogProductJson>()
  const skipped: string[] = []
  for (const { code, category } of lines) {
    try {
      const off = await fetchProduct(code)
      if (!off) {
        skipped.push(`${code}: not found on Open Food Facts`)
        continue
      }
      const result = mapOffProduct(off, category, fetchedAt)
      if (!result.ok) {
        skipped.push(`${code}: ${result.reason}`)
        continue
      }
      imported.set(code, mergeProduct(byGtin.get(code), result.product, refreshIngredients))
      console.log(`✓ ${code} ${result.product.brand} — ${result.product.name}`)
    } catch (e) {
      skipped.push(`${code}: ${(e as Error).message}`)
    }
  }

  // Keep the barcode file's order. With --only, leave every other product as it was.
  const out = only
    ? existing.map((p) => imported.get(p.gtin) ?? p).concat([...imported.values()].filter((p) => !byGtin.has(p.gtin)))
    : lines.flatMap(({ code }) => imported.get(code) ?? byGtin.get(code) ?? [])
  writeFileSync(OUTPUT, `${JSON.stringify(out, null, 2)}\n`)

  console.log(`\nWrote ${out.length} products to src/data/products.json (${imported.size} fetched now).`)
  if (skipped.length) console.log(`Skipped ${skipped.length}:\n  ${skipped.join('\n  ')}`)
}

main().catch((e) => {
  console.error(e)
  process.exit(1)
})
