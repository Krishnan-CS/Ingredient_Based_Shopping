/**
 * Normalize a name for lookup: NFKD, strip diacritics, lowercase, turn every
 * run of non-alphanumerics into one space, and trim.
 *
 * "  PALM OIL ", "Palm-Oil" and "palm oil" all become "palm oil".
 */
export function normalize(s: string): string {
  return s
    .normalize('NFKD')
    .replace(/\p{M}+/gu, '')
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim()
}

/**
 * Normalize label text for ingredient lookup. Also drops percentages such as
 * "68%" or "(2.5 %)", which labels add but which never identify an ingredient.
 */
export function normalizeLabelText(s: string): string {
  return normalize(s.replace(/\d+(?:[.,]\d+)?\s*%/g, ' '))
}
