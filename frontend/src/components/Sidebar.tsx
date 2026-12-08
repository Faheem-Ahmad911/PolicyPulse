// Conversation list. Static column on desktop, slide-in drawer on mobile.
import type { Conversation } from '../chat/useChat'
import { USE_MOCK } from '../api/client'
import { ChatIcon, CloseIcon, LogoIcon, PlusIcon, TrashIcon } from './icons'

interface Props {
  open: boolean
  onClose: () => void
  conversations: Conversation[]
  activeId: string | null
  onNew: () => void
  onSelect: (id: string) => void
  onDelete: (id: string) => void
  onClearAll: () => void
}

function groupLabel(ts: number) {
  const days = Math.floor((Date.now() - ts) / 86_400_000)
  if (days < 1) return 'Today'
  if (days < 2) return 'Yesterday'
  if (days < 7) return 'Previous 7 days'
  return 'Older'
}

export function Sidebar({ open, onClose, conversations, activeId, onNew, onSelect, onDelete, onClearAll }: Props) {
  const groups: [string, Conversation[]][] = []
  for (const c of conversations) {
    const label = groupLabel(c.updatedAt)
    const g = groups.find(([l]) => l === label)
    if (g) g[1].push(c)
    else groups.push([label, [c]])
  }

  return (
    <>
      {open && (
        <button type="button" aria-label="Close menu" onClick={onClose} className="fixed inset-0 z-30 bg-slate-900/40 md:hidden" />
      )}
      <nav
        aria-label="Conversations"
        className={`fixed inset-y-0 left-0 z-40 flex w-72 flex-col bg-slate-900 text-slate-300 transition-transform duration-200 md:static md:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex items-center justify-between px-4 pt-5 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex size-9 items-center justify-center rounded-xl bg-gradient-to-br from-teal-400 to-teal-600 text-white shadow-lg shadow-teal-900/40">
              <LogoIcon className="size-5" />
            </div>
            <div>
              <div className="font-semibold tracking-tight text-white">PolicyPulse</div>
              <div className="text-[11px] text-slate-400">Insurance policy assistant</div>
            </div>
          </div>
          <button type="button" onClick={onClose} aria-label="Close menu" className="rounded-lg p-1.5 hover:bg-white/10 md:hidden">
            <CloseIcon className="size-5" />
          </button>
        </div>

        <div className="px-3">
          <button
            type="button"
            onClick={onNew}
            className="flex w-full items-center gap-2 rounded-xl border border-white/10 bg-white/5 px-3 py-2.5 text-sm font-medium text-white transition hover:bg-white/10"
          >
            <PlusIcon className="size-4" /> New chat
          </button>
        </div>

        <div className="mt-4 flex-1 overflow-y-auto px-3 pb-4">
          {conversations.length === 0 ? (
            <p className="px-2 py-6 text-center text-sm text-slate-500">Your questions will appear here.</p>
          ) : (
            groups.map(([label, items]) => (
              <section key={label} className="mb-4">
                <h3 className="px-2 pb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">{label}</h3>
                <ul className="space-y-0.5">
                  {items.map((c) => (
                    <li key={c.id} className="group relative">
                      <button
                        type="button"
                        onClick={() => onSelect(c.id)}
                        aria-current={c.id === activeId ? 'page' : undefined}
                        className={`flex w-full items-center gap-2 rounded-lg py-2 pr-8 pl-2 text-left text-sm transition ${
                          c.id === activeId ? 'bg-white/10 text-white' : 'hover:bg-white/5'
                        }`}
                      >
                        <ChatIcon className="size-4 shrink-0 opacity-60" />
                        <span className="truncate">{c.title}</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => onDelete(c.id)}
                        aria-label={`Delete conversation: ${c.title}`}
                        className="absolute top-1/2 right-1 -translate-y-1/2 rounded-md p-1.5 text-slate-500 opacity-0 transition group-hover:opacity-100 hover:bg-white/10 hover:text-red-300 focus:opacity-100"
                      >
                        <TrashIcon className="size-3.5" />
                      </button>
                    </li>
                  ))}
                </ul>
              </section>
            ))
          )}
        </div>

        <div className="space-y-2 border-t border-white/10 px-4 py-3 text-xs">
          {conversations.length > 0 && (
            <button type="button" onClick={onClearAll} className="text-slate-400 transition hover:text-red-300">
              Clear all conversations
            </button>
          )}
          <div className="flex items-center gap-2 text-slate-400">
            <span className={`size-2 rounded-full ${USE_MOCK ? 'bg-amber-400' : 'bg-emerald-400'}`} />
            {USE_MOCK ? 'Demo mode · mock answers' : 'Connected to live policies'}
          </div>
        </div>
      </nav>
    </>
  )
}
