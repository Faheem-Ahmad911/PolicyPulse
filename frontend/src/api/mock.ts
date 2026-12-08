// Mock implementation of the streaming API, used when VITE_USE_MOCK=true.
// It follows the same event order as the real endpoint (meta → citations → token… → done),
// so the UI can be built and tested before the backend is ready.
//
// Scenarios, chosen by the question text:
//   contains "bitcoin", "weather", "football" or "spacecraft" → abstention
//   contains "error"                                         → LLM_UNAVAILABLE error
//   contains "rate"                                          → RATE_LIMITED error
//   anything else                                            → grounded answer with citations

import type { Citation, PolicySummary, QueryRequest, StreamHandlers } from './types'

const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    })
  })

const MOCK_CITATIONS: Citation[] = [
  {
    id: 1,
    document_id: 'Home-Insurance-Policy-Wording',
    policy_name: 'Home Insurance',
    page: 12,
    section: 'Burglary and House Breaking Endorsement',
    snippet:
      'The property insured or any part thereof described in the Schedule hereto whilst contained in the Premises ' +
      'described in the said Schedule be lost by theft consequent upon actual forcible and violent entry upon the said Premises.',
    score: 0.71,
  },
  {
    id: 2,
    document_id: 'Home-Insurance-Policy-Wording',
    policy_name: 'Home Insurance',
    page: 12,
    section: 'Burglary and House Breaking Endorsement',
    snippet:
      'Loss or damage arising whilst the Premises are left unoccupied for a period exceeding 30 consecutive days ' +
      'unless the written consent of the Company shall have previously been obtained.',
    score: 0.64,
  },
]

const MOCK_ANSWER =
  'Yes. Theft is covered under the **Burglary and House Breaking Endorsement**, but only when it follows ' +
  'actual forcible and violent entry into or exit from the insured premises [1].\n\n' +
  'Conditions that apply:\n' +
  '- Theft by the insured\'s family members or household staff is not covered [1].\n' +
  '- Loss is excluded if the premises were left unoccupied for more than 30 consecutive days ' +
  'without the insurer\'s written consent [2].'

const ABSTENTION = 'I cannot find sufficient information in the policy wording to answer your question.'

export async function mockStream(req: QueryRequest, handlers: StreamHandlers, signal?: AbortSignal) {
  const q = req.query.toLowerCase()
  handlers.onMeta?.({ request_id: crypto.randomUUID() })
  await sleep(700, signal) // retrieval + time to first token

  if (q.includes('error')) {
    handlers.onError?.({ code: 'LLM_UNAVAILABLE', message: 'The answer service is busy. Please try again in a moment.' })
    return
  }
  if (q.includes('rate')) {
    handlers.onError?.({ code: 'RATE_LIMITED', message: 'Too many requests right now. Please wait a few seconds and retry.' })
    return
  }

  const abstain = ['bitcoin', 'weather', 'football', 'spacecraft'].some((w) => q.includes(w))
  const answer = abstain ? ABSTENTION : MOCK_ANSWER
  handlers.onCitations?.(abstain ? [] : MOCK_CITATIONS)

  // Stream word by word, like the real Groq stream
  for (const piece of answer.match(/\S+\s*/g) ?? []) {
    await sleep(25 + Math.random() * 40, signal)
    handlers.onToken?.(piece)
  }

  handlers.onDone?.({
    abstained: abstain,
    stage_latencies: { embedding_ms: 14, retrieval_ms: 9, llm_ms: 1820, total_ms: 1851 },
    usage: { input_tokens: 812, output_tokens: 143, estimated_cost_usd: 0.00009 },
  })
}

export async function mockPolicies(): Promise<PolicySummary[]> {
  await sleep(200)
  return [
    { document_id: 'Motor-Insurance-Policy-Wording', policy_name: 'Motor Insurance', pages: 3, chunks: 9 },
    { document_id: 'Home-Insurance-Policy-Wording', policy_name: 'Home Insurance', pages: 14, chunks: 21 },
    { document_id: 'Personal-Accident-Insurance-Policy-Wording', policy_name: 'Personal Accident Insurance', pages: 3, chunks: 6 },
    { document_id: 'Domestic-Air-Travel-Policy-Wording', policy_name: 'Domestic Air Travel', pages: 19, chunks: 18 },
    { document_id: 'Policy-Wording-ScheduleEx.-Countries', policy_name: 'International Travel', pages: 23, chunks: 24 },
  ]
}
