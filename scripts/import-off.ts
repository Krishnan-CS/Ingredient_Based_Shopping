/**
 * Offline importer: fetch products from Open Food Facts by barcode and merge
 * them into src/data/products.json. Runs at authoring time only; the app never
 * calls Open Food Facts.
 *
 *   npm run import:off                        # import every barcode in scripts/off-barcodes.txt
 *   npm run import:off -- --refresh-ingredients   # also overwrite curated ingredient lists
 *   npm run import:off -- --only=8901719134845    # one product
 *   npm run import:off -- --snapshot-only         # only save raw snapshots; products.json untouched
 *
 * Every response is saved unmodified to data/raw/openfoodfacts/<fetch-date>/<barcode>.json
 * before it is mapped, so the catalog can be rebuilt without calling Open Food Facts again.
 *
 * Barcode file format, one product per line: `<barcode> <Category>  # optional comment`.
 * Data © Open Food Facts contributors, under the Open Database License (ODbL).
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { mapOffProduct, mergeProduct, OFF_PRODUCT_FIELDS, type CatalogProductJson, type OffProduct } from './off-map.ts'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
const BARCODES = join(ROOT, 'scripts/off-barcodes.txt')
const OUTPUT = join(ROOT, 'src/data/products.json')
const RAW_DIR = join(ROOT, 'data/raw/openfoodfacts')
const USER_AGENT = 'IngredientShoppingPrototype/0.1 (offline catalog import)'
const MIN_INTERVAL_MS = 1100

const args = process.argv.slice(2)
const refreshIngredients = args.includes('--refresh-ingredients')
const only = args.find((a) => a.startsWith('--only='))?.slice('--only='.length)
const snapshotOnly = args.includes('--snapshot-only')
const fetchedAt = new Date().toISOString().slice(0, 10)

/** Save the response body exactly as received, plus a note on where it came from (once per directory). */
function saveSnapshot(code: string, url: string, body: string): void {
  const dir = join(RAW_DIR, fetchedAt)
  mkdirSync(dir, { recursive: true })
  writeFileSync(join(dir, `${code}.json`), body)
  const source = join(dir, '_source.json')
  if (!existsSync(source)) {
    const meta = {
      source: 'openfoodfacts',
      endpoint: url.replace(code, '{barcode}'),
      fetchedAt,
      licence: 'Open Database License (ODbL) 1.0, © Open Food Facts contributors',
    }
    writeFileSync(source, `${JSON.stringify(meta, null, 2)}\n`)
  }
}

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
      const raw = await res.text()
      saveSnapshot(code, url, raw)
      const body = JSON.parse(raw) as { status: number; product?: OffProduct }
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

  const imported = new Map<string, CatalogProductJson>()
  const skipped: string[] = []
  for (const { code, category } of lines) {
    try {
      const off = await fetchProduct(code)
      if (!off) {
        skipped.push(`${code}: not found on Open Food Facts`)
        continue
      }
      if (snapshotOnly) {
        console.log(`✓ ${code} snapshot saved`)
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

  if (snapshotOnly) {
    console.log(`\nSaved snapshots to data/raw/openfoodfacts/${fetchedAt}/; products.json not changed.`)
    if (skipped.length) console.log(`Skipped ${skipped.length}:\n  ${skipped.join('\n  ')}`)
    return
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
