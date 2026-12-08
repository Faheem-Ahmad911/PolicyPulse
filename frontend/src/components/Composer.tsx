// Question box: auto-growing textarea, policy filter, send/stop. Enter sends, Shift+Enter adds a line.
import { forwardRef, useImperativeHandle, useLayoutEffect, useRef, useState } from 'react'
import type { PolicySummary } from '../api/types'
import { policyLabel } from '../lib/policies'
import { ChevronIcon, FilterIcon, SendIcon, StopIcon } from './icons'

export interface ComposerHandle {
  focus: () => void
  setText: (text: string) => void
}

interface Props {
  busy: boolean
  policies: PolicySummary[]
  policyFilter: string | null
  onPolicyFilter: (value: string | null) => void
  onSend: (text: string) => void
  onStop: () => void
}

const MAX_CHARS = 1000

export const Composer = forwardRef<ComposerHandle, Props>(function Composer(
  { busy, policies, policyFilter, onPolicyFilter, onSend, onStop },
  ref,
) {
  const [text, setText] = useState('')
  const areaRef = useRef<HTMLTextAreaElement>(null)

  useImperativeHandle(ref, () => ({
    focus: () => areaRef.current?.focus(),
    setText: (t) => {
      setText(t)
      areaRef.current?.focus()
    },
  }))

  // Grow with the content up to ~8 lines
  useLayoutEffect(() => {
    const el = areaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`
  }, [text])

  const canSend = text.trim().length >= 2 && !busy

  function submit() {
    if (!canSend) return
    onSend(text)
    setText('')
  }

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        submit()
      }}
      className="rounded-2xl border border-slate-200 bg-white shadow-lg shadow-slate-200/50 transition focus-within:border-teal-400 focus-within:ring-4 focus-within:ring-teal-100"
    >
      <label htmlFor="question" className="sr-only">
        Your question
      </label>
      <textarea
        id="question"
        ref={areaRef}
        rows={1}
        value={text}
        maxLength={MAX_CHARS}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            submit()
          }
        }}
        placeholder="Ask about cover, exclusions, conditions or claims…"
        className="block max-h-[200px] w-full resize-none bg-transparent px-4 pt-3.5 pb-1 text-[15px] text-slate-900 placeholder:text-slate-400 focus:outline-none"
      />
      <div className="flex items-center justify-between gap-2 px-2.5 pb-2.5">
        <div className="relative">
          <FilterIcon className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-slate-500" />
          <select
            aria-label="Search in policy"
            value={policyFilter ?? ''}
            onChange={(e) => onPolicyFilter(e.target.value || null)}
            className={`appearance-none rounded-lg border py-1.5 pr-7 pl-7 text-xs font-medium transition focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-300 ${
              policyFilter
                ? 'border-teal-200 bg-teal-50 text-teal-800'
                : 'border-slate-200 bg-slate-50 text-slate-600 hover:bg-slate-100'
            }`}
          >
            <option value="">All policies</option>
            {policies.map((p) => (
              <option key={p.policy_name} value={p.policy_name}>
                {policyLabel(p.policy_name)}
              </option>
            ))}
          </select>
          <ChevronIcon className="pointer-events-none absolute top-1/2 right-2 size-3.5 -translate-y-1/2 text-slate-500" />
        </div>

        <div className="flex items-center gap-2">
          {text.length > MAX_CHARS * 0.8 && (
            <span className="text-xs text-slate-400">
              {text.length}/{MAX_CHARS}
            </span>
          )}
          {busy ? (
            <button
              key="stop"
              type="button"
              onClick={onStop}
              aria-label="Stop answering"
              className="flex size-9 items-center justify-center rounded-xl bg-slate-900 text-white transition hover:bg-slate-700"
            >
              <StopIcon className="size-4" />
            </button>
          ) : (
            <button
              key="send"
              type="submit"
              disabled={!canSend}
              aria-label="Send question"
              className="flex size-9 items-center justify-center rounded-xl bg-teal-600 text-white transition hover:bg-teal-700 disabled:bg-slate-200 disabled:text-slate-400 disabled:hover:bg-slate-200"
            >
              <SendIcon className="size-[18px]" />
            </button>
          )}
        </div>
      </div>
    </form>
  )
})
