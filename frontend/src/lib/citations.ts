// Citation markers in answers: [1], [1, 2], [Source 3], [Source 1; Source 2],
// [Sources 1, 2], and the parenthesised form the model sometimes uses: (Source 1), (Sources 1, 2)
const SQUARE = String.raw`\[((?:sources?\s*)?\d+(?:\s*[,;]\s*(?:sources?\s*)?\d+)*)\](?!\()`
const PAREN = String.raw`\((sources?\s*\d+(?:\s*[,;]\s*(?:sources?\s*)?\d+)*)\)`
const CITE_RE = new RegExp(`${SQUARE}|${PAREN}`, 'gi')

const numbersIn = (inner: string) => inner.match(/\d+/g) ?? []

/** Rewrite citation markers into links "#cite-n" that the Markdown renderer turns into badges. */
export function linkCitations(text: string): string {
  return text.replace(CITE_RE, (_m, square?: string, paren?: string) =>
    numbersIn(square ?? paren ?? '').map((n) => `[${n}](#cite-${n})`).join(''),
  )
}

/** Citation numbers mentioned in the answer text, in order of first appearance. */
export function citedIds(text: string): number[] {
  const ids: number[] = []
  for (const m of text.matchAll(CITE_RE)) {
    for (const n of numbersIn(m[1] ?? m[2] ?? '')) {
      const id = Number(n)
      if (!ids.includes(id)) ids.push(id)
    }
  }
  return ids
}
