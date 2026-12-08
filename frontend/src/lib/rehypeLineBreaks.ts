// Rehype plugin: turn literal <br> tags into real line breaks.
// The model uses <br> inside Markdown table cells, where a newline would end the row.
// Raw HTML stays disabled for safety: only <br>, <br/> and <br /> are converted.
interface HastNode {
  type: string
  value?: string
  tagName?: string
  properties?: Record<string, unknown>
  children?: HastNode[]
}

const BR = /<br\s*\/?>/i
const BR_SPLIT = /<br\s*\/?>/gi
const lineBreak = (): HastNode => ({ type: 'element', tagName: 'br', properties: {}, children: [] })

function transform(node: HastNode) {
  if (!node.children) return
  const out: HastNode[] = []
  for (const child of node.children) {
    if ((child.type === 'raw' || child.type === 'text') && child.value && BR.test(child.value)) {
      child.value.split(BR_SPLIT).forEach((part, i) => {
        if (i > 0) out.push(lineBreak())
        // Anything else that was raw HTML is kept as plain text, never rendered as HTML
        if (part) out.push({ type: 'text', value: part })
      })
    } else {
      transform(child)
      out.push(child)
    }
  }
  node.children = out
}

export default function rehypeLineBreaks() {
  return (tree: HastNode) => transform(tree)
}
