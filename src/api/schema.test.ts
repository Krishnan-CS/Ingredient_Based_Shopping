/** The committed API types match a fresh generation from the committed OpenAPI document. */
import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { generate } from '../../tools/openapi/generate.mjs'

const here = (p: string) => fileURLToPath(new URL(p, import.meta.url))

describe('generated API types', () => {
  it('src/api/schema.ts is up to date (run `npm run api:types` if this fails)', async () => {
    const fresh = await generate(here('./openapi.json'))
    expect(readFileSync(here('./schema.ts'), 'utf8')).toBe(fresh)
  })
})
