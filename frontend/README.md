# PolicyPulse frontend

React 19 + TypeScript + Vite + Tailwind CSS v4. Owner: Member B (see `PROJECT_PLAN.md` §7).

## Run locally

```bash
cd frontend
npm ci
cp .env.example .env.local   # first time only
npm run dev                  # http://localhost:5173
```

## Mock mode vs real API

| `.env.local` | Behaviour |
|---|---|
| `VITE_USE_MOCK=true` | Built-in mock streams answers; no backend needed |
| `VITE_USE_MOCK=false` | Calls `/api/...`; the dev server proxies it to `VITE_PROXY_TARGET` (default `http://localhost:8000`) |

Mock answers depend on the question: a greeting gets a short reply; questions about theft/home,
motor, accidents or baggage/travel get a cited demo answer; anything else gets an abstention.
Type **#error** for `LLM_UNAVAILABLE` and **#rate** for `RATE_LIMITED`.

With the real API, the client uses `POST /api/v1/query/stream` and falls back to the blocking
`POST /api/v1/query` while the stream endpoint returns 404 (until task A4 ships). The policy list
falls back to a built-in list while `GET /api/v1/policies` returns 404 (task A5).

To try the UI against the live server: set `VITE_USE_MOCK=false` and
`VITE_PROXY_TARGET=https://policypulse-ai.duckdns.org` in `.env.local`, then `npm run dev`.

## Structure

```
src/
├── api/
│   ├── types.ts        # API contract types (PROJECT_PLAN.md §5); keep in sync with shared/schemas.py
│   ├── client.ts       # real client: SSE parsing, fallback to blocking endpoint, friendly errors
│   └── mock.ts         # mock with the same event order: meta → citations → token… → done | error
├── chat/useChat.ts     # conversations, streaming, stop/retry, localStorage history
├── components/
│   ├── Sidebar.tsx         # conversation history (drawer on mobile)
│   ├── EmptyState.tsx      # welcome screen with example questions
│   ├── MessageItem.tsx     # user/assistant messages: thinking, streaming, abstention, error, stopped
│   ├── AnswerMarkdown.tsx  # Markdown + tables, [n] / [Source n] → clickable citation badges
│   ├── SourcesPanel.tsx    # sources side panel (bottom sheet on mobile)
│   ├── Composer.tsx        # question box, policy filter, send/stop
│   └── icons.tsx
├── lib/                # policy labels/colours, citation parsing
└── App.tsx             # layout
```

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload |
| `npm run build` | Type-check and build to `dist/` |
| `npm run lint` | oxlint |
| `npm run preview` | Serve the built `dist/` |
