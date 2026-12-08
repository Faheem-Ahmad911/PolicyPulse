// B2 scaffold: proves the API client and streaming work end to end.
// The full chat UI (message list, citation panel, all states) is task B3.
import { useRef, useState } from 'react'
import { USE_MOCK, streamQuery } from './api/client'
import type { ApiError, Citation, DoneEvent } from './api/types'

type Status = 'idle' | 'waiting' | 'streaming' | 'done' | 'error'

export default function App() {
  const [question, setQuestion] = useState('Does home insurance cover theft? What conditions apply?')
  const [answer, setAnswer] = useState('')
  const [citations, setCitations] = useState<Citation[]>([])
  const [done, setDone] = useState<DoneEvent | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [status, setStatus] = useState<Status>('idle')
  const abortRef = useRef<AbortController | null>(null)

  async function ask() {
    if (!question.trim() || status === 'waiting' || status === 'streaming') return
    abortRef.current = new AbortController()
    setAnswer('')
    setCitations([])
    setDone(null)
    setError(null)
    setStatus('waiting')
    try {
      await streamQuery(
        { query: question.trim(), top_k: 5 },
        {
          onCitations: setCitations,
          onToken: (t) => {
            setStatus('streaming')
            setAnswer((a) => a + t)
          },
          onDone: (d) => {
            setDone(d)
            setStatus('done')
          },
          onError: (e) => {
            setError(e)
            setStatus('error')
          },
        },
        abortRef.current.signal,
      )
    } catch {
      setStatus('idle') // aborted by the user
    }
  }

  const busy = status === 'waiting' || status === 'streaming'

  return (
    <main className="mx-auto flex min-h-full max-w-3xl flex-col gap-6 p-6 text-slate-800">
      <header className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">PolicyPulse</h1>
        <span
          className={`rounded-full px-3 py-1 text-xs font-medium ${
            USE_MOCK ? 'bg-amber-100 text-amber-800' : 'bg-emerald-100 text-emerald-800'
          }`}
        >
          {USE_MOCK ? 'Mock API' : 'Live API'}
        </span>
      </header>

      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          void ask()
        }}
      >
        <input
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 focus:outline-2 focus:outline-sky-500"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about coverage, exclusions or claims…"
          aria-label="Question"
        />
        {busy ? (
          <button type="button" onClick={() => abortRef.current?.abort()} className="rounded-lg bg-slate-200 px-4 py-2">
            Stop
          </button>
        ) : (
          <button type="submit" className="rounded-lg bg-sky-600 px-4 py-2 font-medium text-white hover:bg-sky-700">
            Ask
          </button>
        )}
      </form>

      {status === 'waiting' && <p className="text-slate-500">Searching the policy documents…</p>}

      {error && (
        <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-4 text-red-800">
          <strong>{error.code}</strong>: {error.message}
        </div>
      )}

      {answer && (
        <section
          className={`whitespace-pre-wrap rounded-lg border p-4 ${
            done?.abstained ? 'border-amber-200 bg-amber-50' : 'border-slate-200 bg-white'
          }`}
        >
          {answer}
          {status === 'streaming' && <span className="ml-0.5 animate-pulse">▍</span>}
        </section>
      )}

      {citations.length > 0 && (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">Sources</h2>
          {citations.map((c) => (
            <article key={c.id} className="rounded-lg border border-slate-200 p-3 text-sm">
              <div className="font-medium">
                [{c.id}] {c.policy_name} · page {c.page}
                {c.section ? ` · ${c.section}` : ''}
              </div>
              <p className="mt-1 text-slate-600">{c.snippet}</p>
            </article>
          ))}
        </section>
      )}

      {done && (
        <footer className="text-xs text-slate-500">
          {Math.round(done.stage_latencies.total_ms)} ms
          {done.usage && ` · ${done.usage.input_tokens + done.usage.output_tokens} tokens`}
        </footer>
      )}

      <p className="mt-auto text-xs text-slate-400">
        Mock scenarios: mention “bitcoin” for an abstention, “error” for a service error, “rate” for rate limiting.
      </p>
    </main>
  )
}
