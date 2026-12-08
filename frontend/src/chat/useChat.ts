// Chat state: conversations, streaming, stop/retry and localStorage persistence.
import { useCallback, useEffect, useRef, useState } from 'react'
import { streamQuery } from '../api/client'
import type { ApiError, ChatTurn, Citation, DoneEvent } from '../api/types'

export type MessageStatus = 'waiting' | 'streaming' | 'done' | 'error' | 'stopped'

export interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  status?: MessageStatus
  citations?: Citation[]
  error?: ApiError
  done?: DoneEvent
  policyFilter?: string | null
}

export interface Conversation {
  id: string
  title: string
  messages: Message[]
  updatedAt: number
}

const STORAGE_KEY = 'policypulse.chats.v1'
const MAX_CONVERSATIONS = 30
const HISTORY_TURNS = 6

const uid = () => crypto.randomUUID()

function load(): Conversation[] {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]') as Conversation[]
    // A reload interrupts any answer that was still in flight
    return parsed.map((c) => ({
      ...c,
      messages: c.messages.map((m) =>
        m.status === 'waiting' || m.status === 'streaming' ? { ...m, status: 'stopped' } : m,
      ),
    }))
  } catch {
    return []
  }
}

export function useChat() {
  const [conversations, setConversations] = useState<Conversation[]>(load)
  const [activeId, setActiveId] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const abortRef = useRef<AbortController | null>(null)

  // Persist, debounced so token-by-token updates don't hammer localStorage
  useEffect(() => {
    const t = setTimeout(() => {
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations.slice(0, MAX_CONVERSATIONS)))
      } catch {
        /* storage full or disabled: chat still works, just not saved */
      }
    }, 400)
    return () => clearTimeout(t)
  }, [conversations])

  const active = conversations.find((c) => c.id === activeId) ?? null

  const patchMessage = useCallback((convId: string, msgId: string, fn: (m: Message) => Partial<Message>) => {
    setConversations((prev) =>
      prev.map((c) =>
        c.id !== convId
          ? c
          : { ...c, updatedAt: Date.now(), messages: c.messages.map((m) => (m.id === msgId ? { ...m, ...fn(m) } : m)) },
      ),
    )
  }, [])

  /** Run one question into an (already inserted) assistant message. */
  const run = useCallback(
    async (convId: string, msgId: string, query: string, history: ChatTurn[], policyFilter: string | null) => {
      const controller = new AbortController()
      abortRef.current = controller
      setBusy(true)
      try {
        await streamQuery(
          { query, policy_filter: policyFilter, top_k: 5, history },
          {
            onCitations: (citations) => patchMessage(convId, msgId, () => ({ citations })),
            onToken: (t) => patchMessage(convId, msgId, (m) => ({ status: 'streaming', content: m.content + t })),
            onDone: (done) => patchMessage(convId, msgId, () => ({ status: 'done', done })),
            onError: (error) => patchMessage(convId, msgId, () => ({ status: 'error', error })),
          },
          controller.signal,
        )
      } catch {
        patchMessage(convId, msgId, () => ({ status: 'stopped' }))
      } finally {
        if (abortRef.current === controller) abortRef.current = null
        setBusy(false)
      }
    },
    [patchMessage],
  )

  const send = useCallback(
    (text: string, policyFilter: string | null) => {
      const query = text.trim()
      if (!query || busy) return
      const user: Message = { id: uid(), role: 'user', content: query }
      const assistant: Message = { id: uid(), role: 'assistant', content: '', status: 'waiting', policyFilter }

      let convId = activeId
      const history: ChatTurn[] = (active?.messages ?? [])
        .filter((m) => m.role === 'user' || m.status === 'done')
        .slice(-HISTORY_TURNS)
        .map((m) => ({ role: m.role, content: m.content }))

      if (!convId || !active) {
        convId = uid()
        const conv: Conversation = {
          id: convId,
          title: query.length > 60 ? `${query.slice(0, 57)}…` : query,
          messages: [user, assistant],
          updatedAt: Date.now(),
        }
        setConversations((prev) => [conv, ...prev])
        setActiveId(convId)
      } else {
        const id = convId
        setConversations((prev) => {
          const conv = prev.find((c) => c.id === id)!
          const updated = { ...conv, messages: [...conv.messages, user, assistant], updatedAt: Date.now() }
          return [updated, ...prev.filter((c) => c.id !== id)]
        })
      }
      void run(convId, assistant.id, query, history, policyFilter)
    },
    [active, activeId, busy, run],
  )

  const stop = useCallback(() => abortRef.current?.abort(), [])

  /** Re-ask the question that produced a failed or stopped answer. */
  const retry = useCallback(
    (msgId: string) => {
      if (!active || busy) return
      const idx = active.messages.findIndex((m) => m.id === msgId)
      const question = active.messages[idx - 1]
      if (idx < 1 || question?.role !== 'user') return
      const target = active.messages[idx]
      patchMessage(active.id, msgId, () => ({
        content: '', status: 'waiting', error: undefined, citations: undefined, done: undefined,
      }))
      const history = active.messages
        .slice(0, idx - 1)
        .filter((m) => m.role === 'user' || m.status === 'done')
        .slice(-HISTORY_TURNS)
        .map((m) => ({ role: m.role, content: m.content }))
      void run(active.id, msgId, question.content, history, target.policyFilter ?? null)
    },
    [active, busy, patchMessage, run],
  )

  const newChat = useCallback(() => {
    stop()
    setActiveId(null)
  }, [stop])

  const selectChat = useCallback(
    (id: string) => {
      if (busy) stop()
      setActiveId(id)
    },
    [busy, stop],
  )

  const deleteChat = useCallback(
    (id: string) => {
      if (id === activeId) newChat()
      setConversations((prev) => prev.filter((c) => c.id !== id))
    },
    [activeId, newChat],
  )

  const clearAll = useCallback(() => {
    newChat()
    setConversations([])
  }, [newChat])

  return { conversations, active, busy, send, stop, retry, newChat, selectChat, deleteChat, clearAll }
}
