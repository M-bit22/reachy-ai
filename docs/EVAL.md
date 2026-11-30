# Agent evaluation notes (Phase 6)

How the agent was evaluated, what actually happened, and what is still
unproven. No scores are claimed without the run that produced them.

## 1. The v1 live run that motivated the fallback (2026-11-30, user's machine)

- Command: `python -m agent.run_daily` (live mode, Tavily + Gemini keys set).
- Tavily worked: real trend "AI Agent Evaluation & Testing: A Production
  Guide for 2026 | GKAI Studio", `Sample data: False`.
- Gemini `gemini-3.8-flash` returned **503 UNAVAILABLE — "This model is
  currently experiencing high demand"**. The writer fell back to the
  offline template and still saved draft 3, Check passed: True.
- After the fix (writer tries 3.8-flash, then 3.5-flash-lite, then
  3.6-flash), the user re-ran it: 3.8-flash failed with 503 again, and
  the log said "gemini-3.8-flash was busy, used gemini-3.5-flash-lite
  instead." Draft 4 was saved, Check passed: True — a real Gemini draft.
- Lesson recorded: a 503 is a temporary Google-side overload, not a wrong
  model name. A missing model would return 404. Google retired
  `gemini-2.5-flash` / `gemini-2.5-pro` on 2026-12-01; 2.5-flash
  auto-routes to `gemini-3.5-flash-lite` and 2.5-pro to `gemini-3.8-flash`.
  The user's switch to 3.8-flash was correct (there is no 2.8 family).

## 2. v2 demo-mode evaluation (this machine, 2026-11-30)

- Command: `python -m agent.run_daily --demo` (backend/).
- Trend: "AI agents are moving from demos to production evals"
  (rank score 72, sample=True).
- Steps: research done, write done (offline template, 900 chars),
  fact-check passed, quality-eval **100/100 (good)**, revise skipped
  (score >= 70), ready done. Saved draft id `81cec81c`.
  Exit code 0.
- Note: the 100/100 is for the offline template on a sample trend. It
  proves the pipeline works end to end, not that every Gemini draft will
  score 100. Quality is computed from verifiable facts (sources present,
  length, real project mentioned, ends with a question, no fake claims),
  not from an LLM judge.

## 3. Automated tests (Phase 6)

- `pytest -q` in `backend/`: **14 passed**.
- Coverage of behaviour, not just code: checker passes a real draft,
  flags fake employment ("I work at Google"), flags an unsourced 99%,
  requires sources; quality scores a good draft >= 70 and a bad draft
  below 70; ranking puts a fresh, relevant trend above a stale or
  irrelevant one and preserves source URL + date; retrieval returns
  CryptoInsight for a RAG query and [] for an unrelated query; the store
  refuses a duplicate (trend, date); the workflow completes all 6 steps
  in demo mode and refuses a duplicate on the second run; the API
  returns 401 without a token and 200 with the dev token.

## 4. What is NOT evaluated yet

- Live Tavily + Gemini end to end on this machine: no API keys here,
  so it was not called. The user already proved it on his own machine
  (draft 4, above).
- Real LinkedIn outcomes: no post from this agent has been published
  yet, so reach/impressions cannot be measured. The stats page counts
  drafts, not LinkedIn performance — it does not pretend otherwise.
- Gemini embeddings for RAG: not used. Retrieval is keyword TF-IDF
  and is labelled as such. If the user wants real embeddings later,
  the retrieval module is the one place to change.
- Video demo: not recorded. The user records it on his own machine
  (screen + mic) once the app runs there.
