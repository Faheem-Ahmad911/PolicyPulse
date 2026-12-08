// PolicyPulse API client. Uses the mock when VITE_USE_MOCK=true, otherwise the real backend.
//
// Streaming: POST /api/v1/query/stream (SSE, PROJECT_PLAN.md §5). Until Member A ships that
// endpoint (task A4) the server answers 404, and we fall back to the existing blocking
// POST /api/v1/query, replaying its JSON as the same events. The UI never knows the difference.
import { mockPolicies, mockStream } from './mock'
import { FALLBACK_POLICIES } from '../lib/policies'
import type { ApiError, Citation, DoneEvent, PolicySummary, QueryRequest, StreamHandlers } from './types'

export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') // '' = same origin

const networkError = (message: string): ApiError => ({ code: 'NETWORK', message })

/** Remembered after the first 404 so we stop trying the stream endpoint. */
let streamSupported = true

/** Stream an answer. Resolves when the stream ends; never throws except on abort. */
export async function streamQuery(req: QueryRequest, handlers: StreamHandlers, signal?: AbortSignal) {
  if (USE_MOCK) return mockStream(req, handlers, signal)
  if (!streamSupported) return blockingQuery(req, handlers, signal)

  let response: Response
  try {
    response = await fetch(`${API_BASE}/api/v1/query/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify(req),
      signal,
    })
  } catch (err) {
    if ((err as Error).name === 'AbortError') throw err
    handlers.onError?.(networkError('Cannot reach the server. Check your connection and try again.'))
    return
  }

  if (response.status === 404 || response.status === 405) {
    streamSupported = false
    return blockingQuery(req, handlers, signal)
  }
  if (!response.ok || !response.body) {
    handlers.onError?.(await errorFromResponse(response))
    return
  }

  // Parse Server-Sent Events: blocks separated by a blank line, each with "event:" and "data:" lines
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  let finished = false
  while (!finished) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += value.replace(/\r\n/g, '\n')
    let sep: number
    while ((sep = buffer.indexOf('\n\n')) !== -1) {
      const block = buffer.slice(0, sep)
      buffer = buffer.slice(sep + 2)
      finished = dispatch(block, handlers) || finished
    }
  }
  if (!finished) handlers.onError?.(networkError('The answer was interrupted. Please try again.'))
}

/** Fallback: call the blocking endpoint and replay the result as stream events. */
async function blockingQuery(req: QueryRequest, h: StreamHandlers, signal?: AbortSignal) {
  let response: Response
  try {
    response = await fetch(`${API_BASE}/api/v1/query`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: req.query, policy_filter: req.policy_filter ?? null, top_k: req.top_k ?? 5 }),
      signal,
    })
  } catch (err) {
    if ((err as Error).name === 'AbortError') throw err
    h.onError?.(networkError('Cannot reach the server. Check your connection and try again.'))
    return
  }
  if (!response.ok) {
    h.onError?.(await errorFromResponse(response))
    return
  }
  const body = await response.json()
  h.onMeta?.({ request_id: body.request_id })
  h.onCitations?.(normalizeCitations(body.citations))
  h.onToken?.(body.answer ?? '')
  h.onDone?.({ abstained: Boolean(body.abstained), stage_latencies: body.stage_latencies, usage: body.usage })
}

/** The blocking endpoint returns citations without ids; number them 1..n like the answer text. */
function normalizeCitations(raw: unknown): Citation[] {
  if (!Array.isArray(raw)) return []
  return raw.map((c, i) => ({ ...c, id: typeof c.id === 'number' ? c.id : i + 1, section: c.section ?? null }))
}

/** Handle one SSE block. Returns true when the stream is complete (done or error). */
function dispatch(block: string, h: StreamHandlers): boolean {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart())
  }
  if (dataLines.length === 0) return false
  let data: unknown
  try {
    data = JSON.parse(dataLines.join('\n'))
  } catch {
    return false
  }
  switch (event) {
    case 'meta':
      h.onMeta?.(data as { request_id: string })
      return false
    case 'citations':
      h.onCitations?.(normalizeCitations(data))
      return false
    case 'token':
      h.onToken?.((data as { text: string }).text)
      return false
    case 'done':
      h.onDone?.(data as DoneEvent)
      return true
    case 'error':
      h.onError?.(data as ApiError)
      return true
    default:
      return false
  }
}

/** Turn any failed response into a friendly ApiError. Raw server text is never shown to users. */
async function errorFromResponse(response: Response): Promise<ApiError> {
  let detail = ''
  try {
    const body = await response.json()
    if (body?.code && body?.message) return body as ApiError
    detail = typeof body?.detail === 'string' ? body.detail : ''
  } catch {
    /* not JSON (e.g. an NGINX error page) */
  }
  if (response.status === 429 || detail.includes('429'))
    return { code: 'RATE_LIMITED', message: 'The assistant is getting a lot of questions right now. Please wait a few seconds and try again.' }
  if (response.status === 422) return { code: 'INVALID_REQUEST', message: 'That question could not be processed. Try rephrasing it.' }
  if (response.status >= 502 && response.status <= 504)
    return { code: 'LLM_UNAVAILABLE', message: 'The answer service is temporarily unavailable. Please try again in a moment.' }
  return { code: 'INTERNAL', message: 'Something went wrong on our side. Please try again.' }
}

/** Indexed policies. Falls back to the known list until GET /api/v1/policies exists (task A5). */
export async function getPolicies(): Promise<PolicySummary[]> {
  if (USE_MOCK) return mockPolicies()
  try {
    const response = await fetch(`${API_BASE}/api/v1/policies`)
    if (!response.ok) return FALLBACK_POLICIES
    return await response.json()
  } catch {
    return FALLBACK_POLICIES
  }
}
