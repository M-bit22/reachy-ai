# Architecture — LinkedIn Reach Agent v2

## Stack

| Layer | Tech | Why |
|---|---|---|
| Frontend | Next.js 16 + React 19 + TypeScript | User choice: Mix A+B. TypeScript catches wrong data shapes (a trend missing a source, a draft missing a score) at build time instead of silently rendering twice, as Streamlit did in v1. |
| Backend | FastAPI (Python 3.12/3.13) + Uvicorn | Reuses the v1 Python agent code unchanged in spirit; adds a typed API, token auth, and logging. |
| Styling | Hand-rolled CSS, Linear palette | bg #08090A, surface #101113, border #1F2023, text #F7F8F8, muted #8A8F98, accent indigo #5E6AD2. No Tailwind dependency, so the frontend builds anywhere. |
| Data | `data/drafts.json`, `data/profile.json`, `data/sample_trends.json`, `data/jobs.json`, `data/sample_jobs.json` | JSON files, no database to install. Deduped by (trend, date) for drafts and by normalised URL for jobs. |
| Tests | pytest (backend), `next build` + `eslint` (frontend) | 19 backend tests (14 + 5 Job Radar), all demo-mode, no real API calls. |

## Request flow

```
Browser (localhost:3000)
  -> GET /api/trends?demo=true|false   (X-Reach-Token header)
  -> POST /api/workflow {trend_title, demo}
        -> researcher.get_today_trends()   Tavily or SAMPLE
        -> workflow.run_workflow()
             1. research: rank trend, retrieve_projects() (keyword TF-IDF)
             2. write: writer.generate_post() Gemini 3.8 -> 3.5-lite -> 3.6,
                or offline template when no key
             3. fact-check: checker.check_draft()
             4. quality-eval: quality.evaluate_draft() -> 0-100
             5. revise: only if score < 70, rewrite once, re-check
             6. ready: store.save_draft() (dedupe), status "draft"
  -> POST /api/drafts/{id}/approve     status -> "approved"
  -> POST /api/drafts/{id}/status      draft | approved | scheduled | posted
  -> POST /api/comments {topic, post_text}  analysis + 3 comment drafts
  -> GET /api/jobs?demo=true|false[&refresh=true]   saved jobs, or SAMPLE jobs in demo mode
  -> POST /api/jobs/refresh {demo}   Tavily job search now, merge + dedupe by URL
  -> POST /api/jobs/{id}/status {status}   new | saved | applied | closed
  -> POST /api/jobs/{id}/cover-letter   tailored cover-letter draft (Gemini or offline template)
  -> GET /api/stats, GET /api/projects, GET /health
```

## Phase map

| Phase | What was asked | Where it lives | Honest status |
|---|---|---|---|
| 1 Live AI intelligence | Tavily search; rank by relevance + freshness; keep source URLs + dates | `backend/agent/researcher.py` (`score_trend`, `rank_trends`), `GET /api/trends` | Done. Ranking is keyword relevance (0-60) + freshness (0-40, -2/day). Tavily `published_date` is preserved; sample trends use the date in `sample_trends.json`. |
| 2 Personal knowledge and RAG | GitHub integration; embeddings retrieval; Google Sheets via MCP; post history to avoid repetition | `backend/agent/retrieval.py`, `github_projects.py`, `sheets.py`, `store.py` | Done, with honest labels. Retrieval is **keyword TF-IDF**, not vector embeddings — it is labelled that way in code and UI copy. GitHub: public repos via api.github.com, falls back to `profile.json` offline. Sheets: no direct Sheets API (needs OAuth the user has not set up); supported routes are (a) the v1 MCP server tools `get_post_history` / `save_post_draft` reading the same `drafts.json`, and (b) a `SHEETS_CSV` export file read/appended by `sheets.py`. History dedup: `store.save_draft()` refuses (trend, date) duplicates. |
| 3 Agentic workflow | Research, topic selection, personalised writing, fact-checking, quality evaluation, conditional revision | `backend/agent/workflow.py`, `quality.py`, `POST /api/workflow` | Done. Steps are returned with status + timing and shown in the Draft page. Revision runs only when quality < 70. |
| 4 LinkedIn intelligence | Public recruiter posts, analyse, generate comments, human approval | `backend/agent/comments.py`, `POST /api/comments`, frontend `/comments` | Done. Rule-based analysis (intent/tone/topic) + 3 comment drafts. Never auto-comments. |
| 4b Job Radar | Live junior AI job search, match score, status tracking, tailored cover-letter draft, human applies himself | `backend/agent/jobs.py`, `GET /api/jobs`, `POST /api/jobs/refresh`, `POST /api/jobs/{id}/status`, `POST /api/jobs/{id}/cover-letter`, frontend `/jobs` | Done. Tavily search (5 queries), keyword match score 0-100 with senior/5+ years penalties, dedupe by normalised URL, jobs saved in `data/jobs.json`. Demo mode returns 3 SAMPLE jobs (Adaptive Teams live-checked 2026-11-30, Ad Astra closed 23 Nov 2026, Elite conflicting dates). Cover letter: Gemini 3.8 -> 3.5-lite -> 3.6, or offline template (~200 words, real projects only). Never applies for the user. |
| 5 Production-ready app | React dashboard, FastAPI backend, Docker, auth, logging/monitoring, ngrok or cloud hosting | `frontend/`, `backend/main.py`, `Dockerfile`s, `docker-compose.yml` | Done except cloud hosting: Docker + token auth + request logging to `backend/logs/app.log` are in. ngrok is a local-testing tool only — never put an ngrok link on a portfolio or LinkedIn. Proper hosting (Vercel for the frontend, a small VPS / Render for the backend) is a deployment step, not code. |
| 6 Engineering quality | Unit + integration tests, agent evaluation, failure handling, architecture docs, video demo | `backend/tests/` (19 tests), `docs/EVAL.md`, this file | Done except the video demo: tests pass, eval notes written, failure handling documented (503 fallback, offline template, Tavily failure -> sample trends). The video demo must be recorded by the user on his own machine (screen + mic) — an agent cannot record it for him. |

## Failure handling

| Failure | Behaviour |
|---|---|
| Gemini 3.8-flash returns 503 (high demand) | Writer tries `gemini-3.5-flash-lite`, then `gemini-3.6-flash`, 3s apart. Only if all fail does it use the offline template. A 503 is a temporary Google overload, not a wrong model name (a missing model would be 404). |
| No Gemini key | Offline template, clearly labelled; draft still passes the checker. |
| Tavily fails / no key | Sample trends, labelled SAMPLE, never presented as live news. |
| GitHub API fails | Falls back to `profile.json` projects. |
| Same trend drafted twice in a day | `POST /api/workflow` returns the existing draft; the CLI path reports "duplicate refused". |
| Draft fails the checker | Not saved as approved; the UI shows the issues and blocks Approve. |
| Backend down | Frontend shows "Backend not reachable" with the exact command to start it. |

## Auth

One shared token: `REACH_AGENT_TOKEN` in the backend `.env`
(default `dev-token-change-me`). The frontend sends it as
`X-Reach-Token`. `/health` is public. This is a single-user portfolio
project, not multi-user auth — do not use the dev token on a public host.

## v1 bugs fixed

1. Draft shown twice (textarea + code block) -> one editable textarea only.
2. Demo checkbox stuck on in live mode -> top-bar toggle that actually
   switches the `demo` query param, with a SAMPLE / LIVE badge.
3. Duplicate History entries -> server-side dedupe by (trend, date).
