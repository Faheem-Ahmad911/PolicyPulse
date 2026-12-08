// PolicyPulse chat UI (task B3): sidebar with history, message list, sources panel, composer.
import { useCallback, useEffect, useRef, useState } from 'react'
import { USE_MOCK, getPolicies } from './api/client'
import type { PolicySummary } from './api/types'
import { citedIds } from './lib/citations'
import { Composer, type ComposerHandle } from './components/Composer'
import { EmptyState } from './components/EmptyState'
import { MenuIcon, PlusIcon } from './components/icons'
import { MessageItem } from './components/MessageItem'
import { Sidebar } from './components/Sidebar'
import { SourcesPanel } from './components/SourcesPanel'
import { useChat } from './chat/useChat'
import { FALLBACK_POLICIES } from './lib/policies'

export default function App() {
  const chat = useChat()
  const { active, busy } = chat
  const [policies, setPolicies] = useState<PolicySummary[]>(FALLBACK_POLICIES)
  const [policyFilter, setPolicyFilter] = useState<string | null>(null)
  const [menuOpen, setMenuOpen] = useState(false)
  const [sources, setSources] = useState<{ messageId: string; focusId?: number } | null>(null)
  const composerRef = useRef<ComposerHandle>(null)
  const scrollRef = useRef<HTMLDivElement>(null)
  const stickToBottom = useRef(true)

  useEffect(() => {
    getPolicies().then(setPolicies).catch(() => {})
  }, [])

  // Follow the answer as it streams, unless the user scrolled up to read
  const last = active?.messages.at(-1)
  const messageCount = active?.messages.length ?? 0
  useEffect(() => {
    const el = scrollRef.current
    if (el && active && stickToBottom.current) el.scrollTo({ top: el.scrollHeight })
  }, [last?.content, last?.status, last?.citations, messageCount, active])

  const send = useCallback(
    (text: string) => {
      stickToBottom.current = true
      chat.send(text, policyFilter)
    },
    [chat, policyFilter],
  )

  const newChat = () => {
    chat.newChat()
    setSources(null)
    setMenuOpen(false)
    composerRef.current?.focus()
  }

  const openSources = useCallback((messageId: string, focusId?: number) => setSources({ messageId, focusId }), [])
  const closeSources = useCallback(() => setSources(null), [])
  const sourceMessage = sources ? active?.messages.find((m) => m.id === sources.messageId) : undefined

  return (
    <div className="flex h-full bg-slate-50 text-slate-900">
      <Sidebar
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        conversations={chat.conversations}
        activeId={active?.id ?? null}
        onNew={newChat}
        onSelect={(id) => {
          chat.selectChat(id)
          setSources(null)
          setMenuOpen(false)
          stickToBottom.current = true
        }}
        onDelete={(id) => {
          if (id === active?.id) setSources(null)
          chat.deleteChat(id)
        }}
        onClearAll={() => {
          if (window.confirm('Delete all conversations on this device?')) {
            chat.clearAll()
            setSources(null)
          }
        }}
      />

      <div className="flex min-w-0 flex-1">
        <main className="flex min-w-0 flex-1 flex-col">
          <header className="flex h-14 shrink-0 items-center gap-3 border-b border-slate-200 bg-white/80 px-4 backdrop-blur">
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              aria-label="Open menu"
              className="-ml-1 rounded-lg p-1.5 text-slate-600 hover:bg-slate-100 md:hidden"
            >
              <MenuIcon className="size-5" />
            </button>
            <h2 className="min-w-0 flex-1 truncate text-sm font-medium text-slate-700">{active?.title ?? 'New conversation'}</h2>
            {USE_MOCK && (
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-medium text-amber-800">Demo data</span>
            )}
            {active && (
              <button
                type="button"
                onClick={newChat}
                className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-600 hover:bg-slate-100"
              >
                <PlusIcon className="size-4" /> <span className="hidden sm:inline">New chat</span>
              </button>
            )}
          </header>

          <div
            ref={scrollRef}
            onScroll={(e) => {
              const el = e.currentTarget
              stickToBottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80
            }}
            className="flex flex-1 flex-col overflow-y-auto"
          >
            {!active ? (
              <EmptyState policies={policies} onPick={send} />
            ) : (
              <div role="log" aria-busy={busy} className="mx-auto w-full max-w-3xl space-y-8 px-4 py-8">
                {active.messages.map((m, i) => (
                  <MessageItem
                    key={m.id}
                    message={m}
                    canRetry={!busy && i === active.messages.length - 1}
                    onRetry={chat.retry}
                    onOpenSources={openSources}
                  />
                ))}
              </div>
            )}
          </div>

          <div className="shrink-0 px-4 pb-4">
            <div className="mx-auto w-full max-w-3xl">
              <Composer
                ref={composerRef}
                busy={busy}
                policies={policies}
                policyFilter={policyFilter}
                onPolicyFilter={setPolicyFilter}
                onSend={send}
                onStop={chat.stop}
              />
              <p className="mt-2 text-center text-[11px] text-slate-400">
                Answers are drawn only from the policy wording and may be incomplete. Check the cited page before relying on it.
              </p>
            </div>
          </div>
        </main>

        {sourceMessage?.citations && sourceMessage.citations.length > 0 && (
          <SourcesPanel
            citations={sourceMessage.citations}
            cited={citedIds(sourceMessage.content)}
            focusId={sources?.focusId}
            onClose={closeSources}
          />
        )}
      </div>
    </div>
  )
}
