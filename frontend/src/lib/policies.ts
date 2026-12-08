// Display names and colours for the indexed policies.
// Keys are the exact `policy_name` values stored in Qdrant (derived from the PDF file names).
import type { PolicySummary } from '../api/types'

interface PolicyMeta {
  label: string
  dot: string // Tailwind background class
}

export const POLICY_META: Record<string, PolicyMeta> = {
  'Motor Insurance': { label: 'Motor', dot: 'bg-sky-500' },
  'Home Insurance': { label: 'Home', dot: 'bg-amber-500' },
  'Personal Accident Insurance': { label: 'Personal Accident', dot: 'bg-rose-500' },
  'Domestic Air Travel': { label: 'Domestic Air Travel', dot: 'bg-violet-500' },
  'Policy Wording ScheduleEx. Countries': { label: 'International Travel', dot: 'bg-emerald-500' },
}

export const policyLabel = (name: string) => POLICY_META[name]?.label ?? name
export const policyDot = (name: string) => POLICY_META[name]?.dot ?? 'bg-slate-400'

export const FALLBACK_POLICIES: PolicySummary[] = Object.keys(POLICY_META).map((name) => ({
  document_id: name,
  policy_name: name,
  pages: 0,
  chunks: 0,
}))

export const EXAMPLE_QUESTIONS = [
  { policy: 'Personal Accident Insurance', text: 'What does personal accident insurance cover?' },
  { policy: 'Home Insurance', text: 'Is theft covered under home insurance, and what conditions apply?' },
  { policy: 'Motor Insurance', text: 'What is excluded under motor insurance?' },
  { policy: 'Domestic Air Travel', text: 'What does domestic air travel insurance pay if my baggage is delayed?' },
]
