# v3 Design — "Reachy", the animated agent companion

## What changed from v2
v2 was a correct but boring Linear-dark dashboard. v3 keeps the exact same
backend, pages, endpoints and Linear palette (`#08090A` bg, `#101113`
surface, `#5E6AD2` accent), and makes the frontend feel alive:
a companion character in the sidebar, page transitions, staggered cards,
pulsing buttons, skeletons, toasts and Kanban pops — all with hand-rolled
CSS keyframes, no animation library, no Tailwind.

## Inspiration (used as ideas only — no copied images, no downloads)
1. **Xzero UI — "AI mascot" component** (https://ui.xzero.co.uk/components/ai-mascot)
   — a soft SVG pebble character whose face shows what the AI is doing:
   idle breathing, thinking, writing, done-sparkle, error-shake, with
   420 ms blends between poses. Reachy copies that *idea* (one face,
   many states) with its own hand-drawn SVG blob.
2. **21st.dev — "AI Agent Mascot States"** (https://news.21st.dev/@carolinaraulino/components/ai-agent-mascot)
   — a mascot with explicit idle / thinking / working / done / error
   states plus a status badge. Reachy copies the *state list*, not the art.
3. **The user's own screenshot of Muse's profile** — round fluffy avatar
   at the top, name underneath, live status line underneath the name.
   Reachy's sidebar card copies that *layout*: avatar → "Reachy" →
   status text → tiny hint. The character itself is an original
   CSS/SVG cream blob (fur bumps, blush, smile), not Muse's image.

## Meet Reachy — states
| State | Look | Status line |
|---|---|---|
| Sleeping (default) | In a little bed, eyes closed, "Zzz" floating, slow breathing, dimmed | "Sleeping… wake me up with a task" |
| Waking up | Sits up, stretches, sleepy eyes | "Waking up… stretching…" |
| Searching | Magnifier sweeping + a tiny "Tavily…" search bar typing | "Collecting from the search engine…" |
| Writing | Pencil bobbing | "Writing your draft…" |
| Checking | Green ✓ badge popping | "Fact-checking & scoring…" |
| Delivering | Big smile, happy bounce, gold sparkles ✦ | "Done! Your draft is in the Draft section — go check it" |
| Awake | Gentle bob, blinking every ~4.5 s | "Awake — ready when you are" |
| Error | Worried brows, droopy mouth, slow sway | "Hmm, something failed — check the backend" |

## The 10-minute sleep timer
`frontend/src/lib/agent.tsx` — `AgentProvider` + `useAgent()`:
- Any click, keypress, tap or scroll (`pointerdown`, `keydown`, `wheel`,
  `touchstart` on `window`) wakes Reachy and restarts a 10-minute timer.
- Clicking Reachy also wakes him (sleeping → waking → awake in ~0.9 s).
- After 10 minutes with no activity, Reachy fades back to bed (sleeping).
- After a finished workflow he stays awake for 10 minutes, then sleeps
  if you do nothing else.

## How the states follow the REAL workflow
The backend workflow is one synchronous call (`POST /api/workflow`), so
the frontend cannot watch the server's steps live. The phases are honest
about that (see the comment at the top of `agent.tsx`):
- **Searching** is live — it is shown while the network request is in flight.
- **Writing / Checking** are then played back from the steps the backend
  actually returned (`research → write → fact-check → quality-eval → revise → ready`).
- **Delivering** is shown only on success, with a toast + "View draft →"
  button that goes to History. On failure Reachy shows **Error** instead.
- Trends and Draft pages both call `agent.runWorkflow(...)`; Comments
  uses the shorter `agent.runComments(...)` (waking → searching → writing → awake).

## Other fun, kept fast
- Page transition: `.content` fades + slides up 0.45 s on every navigation.
- Trend cards stagger in (90 ms apart), hover-lift, live green pulse dot,
  score bar grows to its width, skeleton shimmer while loading.
- Generate buttons pulse while working and shrink on press; success/error
  banners slide down; toasts slide in from the right.
- History Kanban cards pop when they appear; moving a card re-renders it
  with the pop animation.
- `prefers-reduced-motion: reduce` turns all of this off.

## Files
- `frontend/src/lib/agent.tsx` — AgentProvider, state machine, 10-min timer, toasts
- `frontend/src/components/AgentCompanion.tsx` — the SVG/CSS character
- `frontend/src/components/Sidebar.tsx` — companion lives here (every page)
- `frontend/src/app/globals.css` — all keyframes (bottom section, "v3")
- `frontend/src/app/trends|draft|comments|history/page.tsx` — hooked into `useAgent()`
