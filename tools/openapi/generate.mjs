/**
 * Turn src/api/openapi.json (dumped from the backend) into src/api/schema.ts.
 * Used by `npm run api:types` and by the drift test (src/api/schema.test.ts).
 */
import { readFileSync, writeFileSync } from 'node:fs'
import openapiTS, { astToString } from 'openapi-typescript'

const HEADER = `/**
 * Generated from src/api/openapi.json by \`npm run api:types\`. Do not edit by hand.
 */

`

export async function generate(openapiJsonPath) {
  const ast = await openapiTS(JSON.parse(readFileSync(openapiJsonPath, 'utf8')), { alphabetize: false })
  return HEADER + astToString(ast)
}

if (process.argv[1] && import.meta.url === new URL(`file://${process.argv[1]}`).href) {
  const [input, output] = process.argv.slice(2)
  writeFileSync(output, await generate(input))
  console.log(`Wrote ${output}`)
}
