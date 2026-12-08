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

Mock scenarios, chosen by the question text: mention **bitcoin**, **weather**, **football** or **spacecraft**
for an abstention, **error** for `LLM_UNAVAILABLE`, **rate** for `RATE_LIMITED`.
Any other question gets a cited answer.

## Structure

```
src/
├── api/
│   ├── types.ts    # API contract types (PROJECT_PLAN.md §5); keep in sync with shared/schemas.py
│   ├── client.ts   # real client: SSE parsing for /api/v1/query/stream, error mapping
│   └── mock.ts     # mock with the same event order: meta → citations → token… → done | error
├── App.tsx         # B2 scaffold page; replaced by the chat UI in B3
└── main.tsx
```

## Scripts

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload |
| `npm run build` | Type-check and build to `dist/` |
| `npm run lint` | oxlint |
| `npm run preview` | Serve the built `dist/` |
