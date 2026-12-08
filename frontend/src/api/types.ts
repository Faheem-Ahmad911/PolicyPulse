// Types for the PolicyPulse API contract (PROJECT_PLAN.md §5).
// Keep in sync with shared/schemas.py; change only after agreeing with Member A.

export interface Citation {
  id: number
  document_id: string
  policy_name: string
  page: number
  section: string | null
  snippet: string
  score: number
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface QueryRequest {
  query: string
  policy_filter?: string | null
  top_k?: number
  history?: ChatTurn[]
}

export interface StageLatencies {
  embedding_ms: number
  retrieval_ms: number
  llm_ms: number
  total_ms: number
}

export interface Usage {
  input_tokens: number
  output_tokens: number
  estimated_cost_usd: number
}

export interface DoneEvent {
  abstained: boolean
  stage_latencies: StageLatencies
  usage?: Usage
}

export type ErrorCode =
  | 'LLM_UNAVAILABLE'
  | 'RATE_LIMITED'
  | 'RETRIEVAL_FAILED'
  | 'INVALID_REQUEST'
  | 'INTERNAL'
  | 'NETWORK'

export interface ApiError {
  code: ErrorCode
  message: string
}

/** Callbacks for one streamed answer, in the order events arrive. */
export interface StreamHandlers {
  onMeta?: (meta: { request_id: string }) => void
  onCitations?: (citations: Citation[]) => void
  onToken?: (text: string) => void
  onDone?: (done: DoneEvent) => void
  onError?: (error: ApiError) => void
}

export interface PolicySummary {
  document_id: string
  policy_name: string
  pages: number
  chunks: number
}
