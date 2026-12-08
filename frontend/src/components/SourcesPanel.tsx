// Side panel (desktop) / bottom sheet (mobile) listing the sources behind one answer.
import { useEffect, useRef } from 'react'
import type { Citation } from '../api/types'
import { policyDot, policyLabel } from '../lib/policies'
import { BookIcon, CloseIcon } from './icons'

interface Props {
  citations: Citation[]
  cited: number[]
  focusId?: number
  onClose: () => void
}

export function SourcesPanel({ citations, cited, focusId, onClose }: Props) {
  const listRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (focusId == null) return
    listRef.current?.querySelector(`[data-cite="${focusId}"]`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }, [focusId])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  // Cited sources first, then the rest of what retrieval returned
  const ordered = [
    ...citations.filter((c) => cited.includes(c.id)),
    ...citations.filter((c) => !cited.includes(c.id)),
  ]
  const firstUncited = ordered.findIndex((c) => !cited.includes(c.id))

  return (
    <>
      {/* Mobile backdrop */}
      <button type="button" aria-label="Close sources" onClick={onClose} className="fixed inset-0 z-30 bg-slate-900/40 lg:hidden" />
      <aside
        aria-label="Sources"
        className="fixed inset-x-0 bottom-0 z-40 flex max-h-[80vh] flex-col rounded-t-2xl bg-white shadow-2xl lg:static lg:inset-auto lg:z-auto lg:max-h-none lg:w-[380px] lg:shrink-0 lg:rounded-none lg:border-l lg:border-slate-200 lg:shadow-none"
      >
        <div className="mx-auto mt-2 h-1 w-10 rounded-full bg-slate-300 lg:hidden" />
        <header className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
          <div className="flex items-center gap-2">
            <BookIcon className="size-5 text-teal-700" />
            <h2 className="font-semibold text-slate-900">Sources</h2>
            <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">{citations.length}</span>
          </div>
          <button type="button" onClick={onClose} aria-label="Close sources" className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100">
            <CloseIcon className="size-5" />
          </button>
        </header>

        <div ref={listRef} className="flex-1 space-y-3 overflow-y-auto p-4">
          {ordered.map((c, i) => {
            const isCited = cited.includes(c.id)
            const focused = c.id === focusId
            return (
              <div key={c.id}>
                {i === firstUncited && cited.length > 0 && (
                  <p className="mb-3 mt-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Also retrieved</p>
                )}
                <article
                  data-cite={c.id}
                  className={`rounded-xl border p-4 transition ${
                    focused ? 'border-teal-400 bg-teal-50/60 ring-2 ring-teal-200' : 'border-slate-200 bg-white'
                  } ${!isCited && cited.length > 0 ? 'opacity-75' : ''}`}
                >
                  <div className="flex items-start gap-3">
                    <span
                      className={`flex size-6 shrink-0 items-center justify-center rounded-md text-xs font-semibold ${
                        focused ? 'bg-teal-600 text-white' : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {c.id}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5 text-sm font-medium text-slate-900">
                        <span className={`size-2 rounded-full ${policyDot(c.policy_name)}`} />
                        {policyLabel(c.policy_name)}
                      </div>
                      <div className="mt-0.5 text-xs text-slate-500">
                        Page {c.page}
                        {c.section && c.section !== 'General' ? ` · ${c.section}` : ''}
                      </div>
                    </div>
                    <Relevance score={c.score} />
                  </div>
                  <blockquote className="mt-3 border-l-2 border-slate-200 pl-3 text-sm leading-relaxed text-slate-600">
                    {c.snippet}
                  </blockquote>
                </article>
              </div>
            )
          })}
        </div>
      </aside>
    </>
  )
}

function Relevance({ score }: { score: number }) {
  const pct = Math.round(Math.max(0, Math.min(1, score)) * 100)
  return (
    <div className="flex shrink-0 flex-col items-end gap-1" title={`Similarity score ${score.toFixed(3)}`}>
      <span className="text-[11px] font-medium text-slate-500">{pct}% match</span>
      <span className="h-1 w-12 overflow-hidden rounded-full bg-slate-100">
        <span className="block h-full rounded-full bg-teal-500" style={{ width: `${pct}%` }} />
      </span>
    </div>
  )
}
