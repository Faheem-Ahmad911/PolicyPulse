// Renders an answer as Markdown (GFM tables, lists, bold) and turns citation markers
// such as [1], [1, 2], [Source 3] or (Source 1) into clickable badges.
// Literal <br> tags (used by the model inside table cells) become line breaks.
import { memo } from 'react'
import Markdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Citation } from '../api/types'
import { linkCitations } from '../lib/citations'
import { policyLabel } from '../lib/policies'
import rehypeLineBreaks from '../lib/rehypeLineBreaks'

interface Props {
  text: string
  citations: Citation[]
  onCite: (id: number) => void
}

function AnswerMarkdownImpl({ text, citations, onCite }: Props) {
  const components: Components = {
    a({ href, children }) {
      const m = href?.match(/^#cite-(\d+)$/)
      if (m) {
        const id = Number(m[1])
        const c = citations.find((x) => x.id === id)
        return (
          <button
            type="button"
            onClick={() => onCite(id)}
            title={c ? `${policyLabel(c.policy_name)} · page ${c.page}` : `Source ${id}`}
            aria-label={c ? `Source ${id}: ${policyLabel(c.policy_name)}, page ${c.page}` : `Source ${id}`}
            className="mx-0.5 inline-flex h-[1.35em] min-w-[1.35em] -translate-y-px items-center justify-center rounded-md bg-teal-50 px-1 align-middle text-[0.72em] font-semibold text-teal-700 ring-1 ring-teal-200 transition hover:bg-teal-600 hover:text-white hover:ring-teal-600"
          >
            {id}
          </button>
        )
      }
      return (
        <a href={href} target="_blank" rel="noopener noreferrer">
          {children}
        </a>
      )
    },
    table({ children }) {
      return (
        <div className="md-table">
          <table>{children}</table>
        </div>
      )
    },
  }

  return (
    <div className="md">
      <Markdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeLineBreaks]} components={components}>
        {linkCitations(text)}
      </Markdown>
    </div>
  )
}

export const AnswerMarkdown = memo(AnswerMarkdownImpl)
