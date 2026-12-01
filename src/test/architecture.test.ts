import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'

function filesUnder(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = join(dir, name)
    return statSync(full).isDirectory() ? filesUnder(full) : [full]
  })
}

describe('src/domain', () => {
  it('has no React or UI imports, so it can run on a server later', () => {
    const offenders = filesUnder(join(process.cwd(), 'src/domain'))
      .filter((f) => /\.(ts|tsx)$/.test(f))
      .filter((f) => /from\s+['"](react|react-dom|.*\/ui\/)/.test(readFileSync(f, 'utf8')))
    expect(offenders).toEqual([])
  })
})
