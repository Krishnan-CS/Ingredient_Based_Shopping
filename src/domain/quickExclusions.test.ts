import { describe, expect, it } from 'vitest'
import { FEWER_ADDITIVES, presetOn, QUICK_EXCLUSIONS, toggleExclusion, togglePreset } from './quickExclusions'
import vocabularyJson from '../data/vocabulary.json'

describe('quick exclusions', () => {
  it('every exclusion and the preset name a term in the vocabulary', () => {
    const ids = new Set([...vocabularyJson.ingredients, ...vocabularyJson.groups].map((t) => t.id))
    for (const q of QUICK_EXCLUSIONS) expect(ids, q.id).toContain(q.termId)
    for (const t of FEWER_ADDITIVES.termIds) expect(ids, t).toContain(t)
  })

  it('a toggle moves an included term to exclude', () => {
    expect(toggleExclusion({ include: ['added-sugars'], exclude: [] }, 'added-sugars')).toEqual({
      include: [],
      exclude: ['added-sugars'],
    })
  })

  it('the preset is on only when all four groups are excluded, and off removes all four', () => {
    const three = { include: [], exclude: FEWER_ADDITIVES.termIds.slice(0, 3) }
    expect(presetOn(three)).toBe(false)
    const on = togglePreset(three)
    expect(on.exclude).toEqual(FEWER_ADDITIVES.termIds)
    expect(togglePreset(on).exclude).toEqual([])
  })

  it('is never called "clean"', () => {
    expect(JSON.stringify(FEWER_ADDITIVES).toLowerCase()).not.toContain('clean')
  })
})
