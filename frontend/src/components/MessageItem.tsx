// One chat message: user bubble, or assistant answer with its state
// (searching, streaming, answered, not found in policies, error, stopped).
import { useState } from 'react'
import type { Message } from '../chat/useChat'
import { policyDot, policyLabel } from '../lib/policies'
import { AnswerMarkdown } from './AnswerMarkdown'
import { citedIds } from '../lib/citations'
import { AlertIcon, BookIcon, CheckIcon, ClockIcon, CopyIcon, InfoIcon, LogoIcon, RetryIcon } from './icons'

interface Props {
  message: Message
  canRetry: boolean
  onRetry: (id: string) => void
  onOpenSources: (messageId: string, citationId?: number) => void
}

export function MessageItem({ message, canRetry, onRetry, onOpenSources }: Props) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-teal-700 px-4 py-2.5 text-[15px] leading-relaxed text-white shadow-sm sm:max-w-[75%]">
          {message.content}
        </div>
      </div>
    )
  }
  return <AssistantMessage message={message} canRetry={canRetry} onRetry={onRetry} onOpenSources={onOpenSources} />
}

function AssistantMessage({ message, canRetry, onRetry, onOpenSources }: Props) {
  const { status, content, citations = [], done, error } = message
  const abstained = status === 'done' && done?.abstained
  const cited = citedIds(content)
  const citedSources = citations.filter((c) => cited.includes(c.id))
  const chips = citedSources.length > 0 ? citedSources : abstained ? [] : citations.slice(0, 3)

  return (
    <div className="flex gap-3">
      <div className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-teal-500 to-teal-700 text-white shadow-sm">
        <LogoIcon className="size-[18px]" />
      </div>

      <div className="min-w-0 flex-1 space-y-3">
        {status === 'waiting' && <Thinking filter={message.policyFilter} />}

        {status === 'error' && error && (
          <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4">
            <div className="flex items-start gap-3">
              <AlertIcon className="mt-0.5 size-5 shrink-0 text-red-600" />
              <div className="flex-1">
                <p className="font-medium text-red-900">
                  {error.code === 'RATE_LIMITED' ? 'Too many questions right now' : 'Could not get an answer'}
                </p>
                <p className="mt-1 text-sm text-red-800">{error.message}</p>
                {canRetry && (
                  <button
                    type="button"
                    onClick={() => onRetry(message.id)}
                    className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-white px-3 py-1.5 text-sm font-medium text-red-700 ring-1 ring-red-200 transition hover:bg-red-100"
                  >
                    <RetryIcon className="size-4" /> Try again
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {abstained ? (
          <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
            <div className="flex items-start gap-3">
              <InfoIcon className="mt-0.5 size-5 shrink-0 text-amber-600" />
              <div>
                <p className="font-medium text-amber-900">Not found in the policy documents</p>
                <p className="mt-1 text-sm text-amber-800">{content}</p>
                <p className="mt-2 text-sm text-amber-700">
                  Try rephrasing, use the wording of the policy, or pick a specific policy below.
                </p>
              </div>
            </div>
          </div>
        ) : (
          content && (
            <div className="text-[15px] leading-relaxed text-slate-800">
              <AnswerMarkdown
                text={content}
                citations={citations}
                onCite={(id) => onOpenSources(message.id, id)}
              />
              {status === 'streaming' && (
                <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse rounded-sm bg-teal-600" />
              )}
            </div>
          )
        )}

        {status === 'stopped' && (
          <div className="flex items-center gap-3 text-sm text-slate-500">
            <span>{content ? 'Answer stopped.' : 'Stopped before an answer arrived.'}</span>
            {canRetry && (
              <button
                type="button"
                onClick={() => onRetry(message.id)}
                className="inline-flex items-center gap-1 font-medium text-teal-700 hover:underline"
              >
                <RetryIcon className="size-4" /> Ask again
              </button>
            )}
          </div>
        )}

        {chips.length > 0 && status !== 'waiting' && (
          <div className="flex flex-wrap items-center gap-2">
            {chips.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => onOpenSources(message.id, c.id)}
                className="group inline-flex max-w-full items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-600 shadow-xs transition hover:border-teal-300 hover:bg-teal-50"
              >
                <span className="flex size-4 items-center justify-center rounded bg-slate-100 text-[10px] font-semibold text-slate-600 group-hover:bg-teal-600 group-hover:text-white">
                  {c.id}
                </span>
                <span className={`size-1.5 shrink-0 rounded-full ${policyDot(c.policy_name)}`} />
                <span className="truncate">
                  {policyLabel(c.policy_name)} · p.{c.page}
                </span>
              </button>
            ))}
            {citations.length > chips.length && (
              <button
                type="button"
                onClick={() => onOpenSources(message.id)}
                className="text-xs font-medium text-teal-700 hover:underline"
              >
                All {citations.length} sources
              </button>
            )}
          </div>
        )}

        {status === 'done' && !abstained && <AnswerActions message={message} />}
      </div>
    </div>
  )
}

function Thinking({ filter }: { filter?: string | null }) {
  return (
    <div className="space-y-3" aria-live="polite">
      <div className="flex items-center gap-2 text-sm text-slate-500">
        <span className="flex gap-1">
          {[0, 150, 300].map((d) => (
            <span key={d} className="size-1.5 animate-bounce rounded-full bg-teal-500" style={{ animationDelay: `${d}ms` }} />
          ))}
        </span>
        Searching {filter ? `the ${policyLabel(filter)} policy` : 'the policy documents'}…
      </div>
      <div className="space-y-2">
        <div className="h-3 w-11/12 animate-pulse rounded bg-slate-200/70" />
        <div className="h-3 w-4/5 animate-pulse rounded bg-slate-200/70" />
        <div className="h-3 w-3/5 animate-pulse rounded bg-slate-200/70" />
      </div>
    </div>
  )
}

function AnswerActions({ message }: { message: Message }) {
  const [copied, setCopied] = useState(false)
  const total = message.done?.stage_latencies?.total_ms
  const usage = message.done?.usage

  async function copy() {
    try {
      await navigator.clipboard.writeText(message.content)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* clipboard blocked */
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-400">
      <button
        type="button"
        onClick={copy}
        className="inline-flex items-center gap-1 rounded-md py-1 font-medium text-slate-500 transition hover:text-teal-700"
      >
        {copied ? <CheckIcon className="size-3.5 text-teal-600" /> : <CopyIcon className="size-3.5" />}
        {copied ? 'Copied' : 'Copy'}
      </button>
      {typeof total === 'number' && (
        <span className="inline-flex items-center gap-1">
          <ClockIcon className="size-3.5" />
          {total >= 1000 ? `${(total / 1000).toFixed(1)} s` : `${Math.round(total)} ms`}
        </span>
      )}
      {usage && <span>{(usage.input_tokens + usage.output_tokens).toLocaleString()} tokens</span>}
      {(message.citations?.length ?? 0) > 0 && (
        <span className="inline-flex items-center gap-1">
          <BookIcon className="size-3.5" />
          Grounded in policy wording
        </span>
      )}
    </div>
  )
}
