// Citation markers in answers: [1], [1, 2], [Source 3], [Source 1; Source 2]
const CITE_RE = /\[((?:source\s*)?\d+(?:\s*[,;]\s*(?:source\s*)?\d+)*)\](?!\()/gi

/** Rewrite citation markers into links "#cite-n" that the Markdown renderer turns into badges. */
export function linkCitations(text: string): string {
  return text.replace(CITE_RE, (_m, inner: string) =>
    (inner.match(/\d+/g) ?? []).map((n) => `[${n}](#cite-${n})`).join(''),
  )
}

/** Citation numbers mentioned in the answer text, in order of first appearance. */
export function citedIds(text: string): number[] {
  const ids: number[] = []
  for (const m of text.matchAll(CITE_RE)) {
    for (const n of m[1].match(/\d+/g) ?? []) {
      const id = Number(n)
      if (!ids.includes(id)) ids.push(id)
    }
  }
  return ids
}
