# CareerReach AI 🤖

Meet Reachy — your CareerReach AI agent.

Reachy finds today's trending AI topics with Tavily, ranks them by relevance and freshness, then writes a LinkedIn post draft in your voice, from your real projects only, with Gemini. Every draft is fact-checked, scored 0-100, and revised if it's weak — and it remembers what you already posted, so you never repeat a topic.

It also drafts comments for recruiters' posts, so you get seen by their network too.

**Job Radar** (new page, left sidebar) searches live job listings for
junior AI roles, scores each one against your real skills and projects,
and drafts a cover letter for the job you pick. It never applies for you.

Built with Next.js + TypeScript, FastAPI, Tavily, Gemini, and MCP. Reachy sleeps when you're idle, wakes up when you click Generate, and smiles when your draft is delivered.

Drafts only. Human approval only. It never posts, likes, or comments for you.

---

A full redesign of v1 (Streamlit) as **Next.js 16 + TypeScript** (Linear dark
minimal shell + Taplio LinkedIn creator layout) with a **FastAPI** backend.

v3 is a FUN redesign of v2 — same backend, same pages, same endpoints.
The new part is **Reachy**, an animated agent companion in the sidebar
(see "Meet Reachy" below), plus page transitions, staggered cards,
pulsing buttons, skeletons and toasts. Full design notes: `DESIGN.md`.

**IMPORTANT: this app NEVER posts or comments on LinkedIn.**
It only writes drafts. You read it, edit it, approve it, and post it yourself.
No auto-posting, no mass auto-liking, no mass auto-commenting.
That keeps your LinkedIn account safe.

## Who it is for

Muhammad Ali Waqas, AI Engineer, Lahore, Pakistan.
B.S. Computer Science, University of the Punjab, 2022–2026.
HCCDA-AI (Huawei), expected December 2026.
Seeking an AI Engineer internship or junior role.

LinkedIn: https://www.linkedin.com/in/muhammad-ali-1ba826348/
GitHub: https://github.com/M-bit22
Portfolio: https://muhammad-ali-ai.vercel.app/

It only uses his real projects. It never invents a company or a job.
Real projects: CryptoInsight, University Policy Q&A, FinWise AI,
TruthLens (98.7% on 7,765 articles), Gemini Travel Advisor,
Job Application Tracker, SupportPearlz. Instructor: Sir Iqbal Gill.

## What changed from v1 (bugs fixed)

- **One draft box only.** v1 showed the draft twice (editable box + plain box below).
- **Demo mode is a real toggle.** In v1 the checkbox stayed ticked in live mode.
  Here the top-bar toggle actually switches the data source, and every trend
  is labelled SAMPLE in demo mode.
- **No duplicate history.** v1 showed the same trend twice in History.
  The backend now dedupes by (trend, date) and refuses a second save.

## Meet Reachy — your agent companion (v3, simple English)

Reachy is the small fluffy cream character at the top of the left sidebar.
He is on every page. His name is under his picture, and what he is doing
right now is written under his name.

- **Sleeping** — He is in a little bed, eyes closed, "Zzz" floating up.
  This is normal when you have done nothing for a while.
- **Waking up** — You clicked something. He sits up and stretches.
- **Collecting from the search engine** — He is searching Tavily for live trends.
- **Writing your draft** — He is writing with Gemini, from your real projects.
- **Fact-checking & scoring** — He checks sources and gives a quality score.
- **Done!** — He smiles, sparkles appear, and a message pops up at the
  bottom-right: "Draft delivered — View draft →". Click it to see your draft.
- **Awake** — He is awake and ready. He blinks and looks around.
- **Something failed** — He looks worried. Check that the backend is running.

**The 10-minute sleep timer:** if you do nothing for 10 minutes — no click,
no key, no scroll — Reachy goes back to sleep in his bed. Click him, or
click any button, and he wakes up again. After a draft is finished, he
stays awake for 10 minutes, then sleeps again if you do nothing.

**How to wake him up:** click on Reachy, or click "Generate draft" on the
Trends page or the Draft Post page, or click "Generate comments".

## ⚠️ NEVER run the copy commands again after setup

These two lines are **first-time setup only**. Running them again deletes
your keys and your token:

```powershell
copy ..\.env.example .env        # in backend — NEVER run again, it wipes your keys
copy .env.example .env.local      # in frontend — NEVER run again, it resets your token
```

After setup, you only ever run these two lines (two PowerShell windows):

```powershell
python -m uvicorn main:app --port 8000   # backend
npm run dev                              # frontend
```

If the app shows SAMPLE trends in live mode, first check `backend/.env`
still has your real `TAVILY_API_KEY` and `GEMINI_API_KEY` — someone (often
you, by accident) probably ran the copy command again.

## Architecture (short)

```
Next.js frontend (localhost:3000, TypeScript)
        |  fetch + X-Reach-Token header
FastAPI backend (localhost:8000, Python)
        |  agent/researcher.py  Tavily live search, ranked
        |  agent/retrieval.py   RAG-lite keyword retrieval over real projects
        |  agent/writer.py      Gemini (3.8 -> 3.5-lite -> 3.6 fallback)
        |  agent/checker.py     fact-check: sources, fake jobs, unsourced stats
        |  agent/quality.py     quality score 0-100
        |  agent/workflow.py    Research -> Write -> Check -> Quality -> Revise? -> Ready
        |  agent/store.py       drafts.json, deduped by (trend, date)
        |  agent/jobs.py        Job Radar: Tavily job search, match score, cover letters
        |  agent/sheets.py      Google Sheets history via MCP or CSV export
data/drafts.json, data/profile.json, data/sample_trends.json, data/jobs.json, data/sample_jobs.json
```

Full detail: see `ARCHITECTURE.md`. Agent evaluation notes: see `docs/EVAL.md`.

## Setup (Windows PowerShell, no virtual environment)

The user does not want a venv. Install into global Python instead.

### 1. Backend

```powershell
cd linkedin-reach-agent-v3\backend
pip install -r requirements.txt
copy ..\ .env.example .env
```

Open `.env` in Notepad and add your free keys (live mode only — demo works without them):
- `TAVILY_API_KEY` — free key from https://tavily.com
- `GEMINI_API_KEY` — free key from Google AI Studio https://aistudio.google.com
- `REACH_AGENT_TOKEN` — change `dev-token-change-me` to your own secret word.
  Put the same value in `frontend/.env.local` as `NEXT_PUBLIC_REACH_TOKEN`.

If Windows says you do not have permission, use:
```powershell
pip install --user -r requirements.txt
```

Optional — set the keys as global Windows variables instead of `.env`
(close and reopen PowerShell after this):
```powershell
setx TAVILY_API_KEY "paste-your-tavily-key-here"
setx GEMINI_API_KEY "paste-your-gemini-key-here"
```

### 2. Frontend

```powershell
cd ..\frontend
npm install
copy .env.example .env.local
```

### 3. Run it (two PowerShell windows)

Window 1 — backend:
```powershell
cd linkedin-reach-agent-v3\backend
python -m uvicorn main:app --port 8000
```

Window 2 — frontend:
```powershell
cd linkedin-reach-agent-v3\frontend
npm run dev
```

Open http://localhost:3000. Pages: Dashboard, Trends, Draft Post,
Job Radar, Comment Drafts, History / Calendar (Kanban), Settings.

## Job Radar — how to use it (simple English)

1. Open the **Job Radar** page (left sidebar).
2. Turn **Demo mode Off** for live jobs. In demo mode you see 3 SAMPLE jobs only.
3. Click **Refresh jobs**. Reachy searches Tavily for junior AI roles
   (Pakistan / remote / Lahore) and shows the best match first, with a
   score out of 100 and small tags saying why it matches (for example
   "Mentions Python", "Junior role", "Remote").
4. Click **View job** to open the listing on the job site.
5. Click **Save**, **Applied**, or **Closed** to track that job.
6. Click **Cover letter** on a job you like. Reachy writes a draft
   (~200 words) with your real projects only. Edit it, copy it, then
   **apply yourself on the job site**. Reachy never applies for you.

Warning: a job listing can close without warning. The sample jobs show
this on purpose — Ad Astra closed on 23 Nov 2026, and Elite IT Team has
conflicting dates. Always check the Apply button on the job site itself
before trusting a listing.

**Categories:** Job Radar is not only AI any more. Pick a category
(All, AI & ML, Software, Hardware & Embedded, Data, Web & Mobile,
DevOps & Cloud, Cybersecurity) — the search and the match score change
with it. "All" searches AI + Software + Hardware. Trends has the same
idea: All, AI, Software, Hardware.

**Cover letters are fast now:** if Gemini is slow (more than ~45
seconds), Reachy answers with the offline template instead of hanging.
Saved jobs and resumes live on the cloud server and can disappear when
it restarts — click Refresh jobs to find jobs again, and keep your
original resume on your own computer too.

## My Resumes — how to use it (simple English)

1. Open the **My Resumes** page (left sidebar).
2. Upload your resume: PDF, Word (.doc / .docx) or .txt, max 5 MB.
3. The first resume you upload becomes your **Primary** resume. You can
   change it with "Set as primary", download it, or delete it.
4. "Copy my profile summary" gives you a short text (name, education,
   skills, projects) to paste into a job form.

### 4. Demo run (no keys, no browser)

```powershell
cd linkedin-reach-agent-v3\backend
python -m agent.run_daily --demo
```

This runs the full workflow for the first SAMPLE trend and saves a draft
to `data/drafts.json`. Exit code 0 means it worked.

### 5. Tests

```powershell
cd linkedin-reach-agent-v3\backend
python -m pytest -q
```

27 tests: checker, quality eval, ranking, retrieval, store dedup,
workflow, Job Radar scoring/dedup/status/cover letter/categories/timeout,
My Resumes metadata, and API integration
— all in demo mode, no real API calls.

## Docker

```powershell
cd linkedin-reach-agent-v3
docker compose up --build
```

Backend on http://localhost:8000, frontend on http://localhost:3000.
Copy `.env.example` to `.env` first and fill in your keys and token.

## LinkedIn posting cadence

Post 1 post, wait 2–3 days, then post the next one. Do not post 3 in 1 day.
Comment on 2–3 recruiter posts per day, in your own words, using the
Comment Drafts page only as a starting point.

## Files

- `frontend/` — Next.js 16 + React 19 + TypeScript, Linear dark shell
- `backend/main.py` — FastAPI app, token auth, request logging
- `backend/agent/` — researcher, writer, checker, quality, retrieval, workflow, store, sheets, github_projects
- `backend/tests/` — pytest tests (14 + 5 Job Radar = 19)
- `data/` — profile.json, sample_trends.json, drafts.json
- `docs/EVAL.md` — agent evaluation notes
- `ARCHITECTURE.md` — full architecture + phase map
