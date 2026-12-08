// PolicyPulse API client. Uses the mock when VITE_USE_MOCK=true, otherwise the real backend.
import { mockPolicies, mockStream } from './mock'
import type { ApiError, Citation, DoneEvent, PolicySummary, QueryRequest, StreamHandlers } from './types'

export const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const API_BASE = (import.meta.env.VITE_API_BASE ?? '').replace(/\/$/, '') // '' = same origin

const networkError = (message: string): ApiError => ({ code: 'NETWORK', message })

/** Stream an answer. Resolves when the stream ends; never throws except on abort. */
export async function streamQuery(req: QueryRequest, handlers: StreamHandlers, signal?: AbortSignal) {
  if (USE_MOCK) return mockStream(req, handlers, signal)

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
      h.onCitations?.(data as Citation[])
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

async function errorFromResponse(response: Response): Promise<ApiError> {
  try {
    const body = await response.json()
    if (body?.code && body?.message) return body as ApiError
  } catch {
    /* not JSON */
  }
  if (response.status === 429) return { code: 'RATE_LIMITED', message: 'Too many requests. Please wait a moment.' }
  if (response.status === 422) return { code: 'INVALID_REQUEST', message: 'That question could not be processed.' }
  return { code: 'INTERNAL', message: 'Something went wrong on our side. Please try again.' }
}

export async function getPolicies(): Promise<PolicySummary[]> {
  if (USE_MOCK) return mockPolicies()
  const response = await fetch(`${API_BASE}/api/v1/policies`)
  if (!response.ok) throw new Error(`Failed to load policies (${response.status})`)
  return response.json()
}
