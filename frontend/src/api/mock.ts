// Mock implementation of the streaming API, used when VITE_USE_MOCK=true.
// It follows the same event order as the real endpoint (meta → citations → token… → done),
// so the UI can be built and tested before the backend is ready.
// The answers below are demo text for UI work only; they are not quotes from the real policies.
//
// Scenarios, chosen by the question text:
//   greeting ("hi", "hello", "thanks"…)           → short friendly reply, no sources
//   theft / burglary / home                        → Home answer with 2 sources
//   motor / car / vehicle                          → Motor answer
//   accident / death / disable                     → Personal Accident answer
//   baggage / flight / travel                      → Domestic Air Travel answer
//   contains "#error"                              → LLM_UNAVAILABLE error
//   contains "#rate"                               → RATE_LIMITED error
//   anything else                                  → abstention (nothing relevant found)

import type { Citation, PolicySummary, QueryRequest, StreamHandlers } from './types'

const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    if (signal?.aborted) return reject(new DOMException('Aborted', 'AbortError'))
    const timer = setTimeout(resolve, ms)
    signal?.addEventListener('abort', () => {
      clearTimeout(timer)
      reject(new DOMException('Aborted', 'AbortError'))
    })
  })

const cite = (id: number, policy_name: string, page: number, section: string, snippet: string, score: number): Citation => ({
  id,
  document_id: policy_name.replace(/ /g, '-'),
  policy_name,
  page,
  section,
  snippet,
  score,
})

interface Scenario {
  match: RegExp
  answer: string
  citations: Citation[]
}

const SCENARIOS: Scenario[] = [
  {
    match: /\b(theft|burglar\w*|stolen|home|house)\b/,
    citations: [
      cite(1, 'Home Insurance', 12, 'Burglary and House Breaking Endorsement',
        'The property insured whilst contained in the premises described in the Schedule be lost by theft consequent upon actual forcible and violent entry upon the said premises.', 0.71),
      cite(2, 'Home Insurance', 12, 'Burglary and House Breaking Endorsement',
        'Loss or damage arising whilst the premises are left unoccupied for a period exceeding 30 consecutive days unless the written consent of the Company shall have previously been obtained.', 0.64),
    ],
    answer:
      'Yes. Theft is covered under the **Burglary and House Breaking Endorsement**, but only when it follows ' +
      'actual **forcible and violent entry** into or exit from the insured premises [1].\n\n' +
      '**Conditions that apply**\n\n' +
      '- Theft by members of the insured\'s family or household staff is not covered [1].\n' +
      '- Loss is excluded if the premises were left **unoccupied for more than 30 consecutive days** ' +
      'without the insurer\'s written consent [2].',
  },
  {
    match: /\b(motor|car|vehicle|accident damage|third party)\b/,
    citations: [
      cite(1, 'Motor Insurance', 1, 'Exclusions',
        'The Company shall not be liable for loss or damage caused whilst the vehicle is being driven by any person other than an authorised driver.', 0.69),
      cite(2, 'Motor Insurance', 1, 'Exclusions',
        'Wear and tear, depreciation, mechanical or electrical breakdown, failures or breakages.', 0.61),
      cite(3, 'Motor Insurance', 2, 'General Exceptions',
        'Any accident, loss or damage whilst the vehicle is being used otherwise than in accordance with the limitations as to use.', 0.58),
    ],
    answer:
      'The motor policy excludes several kinds of loss:\n\n' +
      '| Exclusion | Source |\n|---|---|\n' +
      '| Driving by anyone who is not an **authorised driver** | [1] |\n' +
      '| Wear and tear, depreciation, mechanical or electrical breakdown | [2] |\n' +
      '| Use outside the **limitations as to use** in the schedule | [3] |\n\n' +
      'Check your schedule for the authorised drivers and permitted use that apply to you.',
  },
  {
    match: /\b(accident\w*|death|disab\w*|injur\w*)\b/,
    citations: [
      cite(1, 'Personal Accident Insurance', 1, 'Benefits',
        'If the Insured Person sustains bodily injury which within twelve calendar months results solely in death, the Company will pay the Sum Insured.', 0.74),
      cite(2, 'Personal Accident Insurance', 1, 'Table of Benefits',
        'Permanent total disablement: 100% of the Sum Insured. Loss of one limb or one eye: 50% of the Sum Insured.', 0.66),
    ],
    answer:
      'Personal accident insurance pays when an accident causes:\n\n' +
      '1. **Accidental death** within 12 months of the accident: 100% of the sum insured [1].\n' +
      '2. **Permanent disablement**: a percentage of the sum insured set by the table of benefits, ' +
      'for example 50% for the loss of one limb or one eye [2].',
  },
  {
    match: /\b(baggage|luggage|flight|travel|trip)\b/,
    citations: [
      cite(1, 'Domestic Air Travel', 4, 'Baggage Delay',
        'If checked-in baggage is delayed for more than 12 hours after arrival, the Company will reimburse the cost of emergency purchases of essential items.', 0.68),
    ],
    answer:
      'If your **checked-in baggage is delayed by more than 12 hours** after you arrive, the policy reimburses ' +
      'emergency purchases of essential items such as toiletries and clothing [1]. Keep the receipts and the ' +
      'airline\'s delay report for your claim.',
  },
]

const GREETING = /^\s*(hi|hello|hey|salam|assalam\w*|thanks?|thank you|good (morning|evening|afternoon))\b/i
const GREETING_REPLY =
  'Hello! I can answer questions about the **Motor, Home, Personal Accident, Domestic Air Travel and ' +
  'International Travel** policy wordings. Ask about cover, exclusions, conditions or claims.'
const ABSTENTION = 'I cannot find sufficient information in the policy wording to answer your question.'

export async function mockStream(req: QueryRequest, handlers: StreamHandlers, signal?: AbortSignal) {
  const q = req.query.toLowerCase()
  handlers.onMeta?.({ request_id: crypto.randomUUID() })
  await sleep(900, signal) // retrieval + time to first token

  if (q.includes('#error')) {
    handlers.onError?.({ code: 'LLM_UNAVAILABLE', message: 'The answer service is temporarily unavailable. Please try again in a moment.' })
    return
  }
  if (q.includes('#rate')) {
    handlers.onError?.({ code: 'RATE_LIMITED', message: 'The assistant is getting a lot of questions right now. Please wait a few seconds and try again.' })
    return
  }

  const greeting = GREETING.test(q)
  const scenario = greeting ? undefined : SCENARIOS.find((s) => s.match.test(q))
  const abstained = !greeting && !scenario
  const answer = greeting ? GREETING_REPLY : (scenario?.answer ?? ABSTENTION)
  const citations = (scenario?.citations ?? []).filter(
    (c) => !req.policy_filter || c.policy_name === req.policy_filter,
  )
  if (scenario && citations.length === 0) {
    // The chosen policy filter excludes every source: behave like the real system and abstain
    handlers.onCitations?.([])
    await streamText(ABSTENTION, handlers, signal)
    handlers.onDone?.({ abstained: true, stage_latencies: latencies(), usage: usage(ABSTENTION) })
    return
  }

  handlers.onCitations?.(citations)
  await streamText(answer, handlers, signal)
  handlers.onDone?.({ abstained, stage_latencies: latencies(), usage: usage(answer) })
}

async function streamText(text: string, handlers: StreamHandlers, signal?: AbortSignal) {
  // Stream word by word, like the real Groq stream
  for (const piece of text.match(/\S+\s*/g) ?? []) {
    await sleep(18 + Math.random() * 35, signal)
    handlers.onToken?.(piece)
  }
}

const latencies = () => ({ embedding_ms: 14, retrieval_ms: 9, llm_ms: 1820, total_ms: 1851 })
const usage = (answer: string) => {
  const output = Math.round(answer.length / 4)
  return { input_tokens: 812, output_tokens: output, estimated_cost_usd: (812 * 0.075 + output * 0.3) / 1e6 }
}

export async function mockPolicies(): Promise<PolicySummary[]> {
  await sleep(200)
  return [
    { document_id: 'Motor-Insurance-Policy-Wording', policy_name: 'Motor Insurance', pages: 3, chunks: 9 },
    { document_id: 'Home-Insurance-Policy-Wording', policy_name: 'Home Insurance', pages: 14, chunks: 21 },
    { document_id: 'Personal-Accident-Insurance-Policy-Wording', policy_name: 'Personal Accident Insurance', pages: 3, chunks: 6 },
    { document_id: 'Domestic-Air-Travel-Policy-Wording', policy_name: 'Domestic Air Travel', pages: 19, chunks: 18 },
    { document_id: 'Policy-Wording-ScheduleEx.-Countries', policy_name: 'Policy Wording ScheduleEx. Countries', pages: 23, chunks: 24 },
  ]
}
