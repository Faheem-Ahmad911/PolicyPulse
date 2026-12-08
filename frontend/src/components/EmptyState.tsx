// Welcome screen shown before the first question of a conversation.
import type { PolicySummary } from '../api/types'
import { USE_MOCK } from '../api/client'
import { EXAMPLE_QUESTIONS, policyDot, policyLabel } from '../lib/policies'
import { LogoIcon } from './icons'

interface Props {
  policies: PolicySummary[]
  onPick: (question: string) => void
}

export function EmptyState({ policies, onPick }: Props) {
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-1 flex-col justify-center-safe px-4 py-10">
      <div className="flex flex-col items-center text-center">
        <div className="flex size-14 items-center justify-center rounded-2xl bg-gradient-to-br from-teal-400 to-teal-700 text-white shadow-xl shadow-teal-200">
          <LogoIcon className="size-8" />
        </div>
        <h1 className="mt-5 text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
          Understand your insurance policy
        </h1>
        <p className="mt-2 max-w-lg text-slate-500">
          Ask in plain language. Every answer comes from the official policy wording, with the page it came from.
        </p>
      </div>

      <div className="mt-8 grid gap-3 sm:grid-cols-2">
        {EXAMPLE_QUESTIONS.map((q) => (
          <button
            key={q.text}
            type="button"
            onClick={() => onPick(q.text)}
            className="group rounded-xl border border-slate-200 bg-white p-4 text-left shadow-xs transition hover:-translate-y-0.5 hover:border-teal-300 hover:shadow-md"
          >
            <span className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
              <span className={`size-2 rounded-full ${policyDot(q.policy)}`} />
              {policyLabel(q.policy)}
            </span>
            <span className="mt-1.5 block text-sm font-medium text-slate-800 group-hover:text-teal-800">{q.text}</span>
          </button>
        ))}
      </div>

      {policies.length > 0 && (
        <div className="mt-8 text-center">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Policies covered</p>
          <div className="mt-3 flex flex-wrap justify-center gap-2">
            {policies.map((p) => (
              <span
                key={p.policy_name}
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs text-slate-600"
              >
                <span className={`size-1.5 rounded-full ${policyDot(p.policy_name)}`} />
                {policyLabel(p.policy_name)}
                {p.pages > 0 && <span className="text-slate-400">· {p.pages} pages</span>}
              </span>
            ))}
          </div>
        </div>
      )}

      {USE_MOCK && (
        <p className="mt-8 text-center text-xs text-slate-400">
          Demo mode. Type <code className="rounded bg-slate-100 px-1">#error</code> or{' '}
          <code className="rounded bg-slate-100 px-1">#rate</code> to preview error states.
        </p>
      )}
    </div>
  )
}
