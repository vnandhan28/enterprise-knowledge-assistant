# Progress (session handover)

**Current step:** 4, evals. Questions approved, scoring rules done, Groq free tier approved.
**Waiting for the user:** to put the Groq key in `.env` as `BIG_MODEL_API_KEY`.
**Next action:** test the key with one small call (never print it), then write `run_evals.py`, dev only.
**Groq rules:** see decision 7. Same judge always, no card, and stop, save and notify at a daily limit.

## Done
- 0 Setup, 1 Documents (81 files), 2 Basic RAG, 3 API, demo login and web page
- 4 (part): 100 approved questions, 40 dev and 60 test (`python -m evals.questions`), and scoring rules

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Ask from the command line: `python -m rag.generate "question"`

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics. Roles: hr, it, support, finance. Old and new policy versions are separate files.
- `bge-small-en-v1.5` embeddings, chunks up to 1,000 characters, top 4 chunks
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results (informal, not for the README)
- 10 test questions: 7 right. Failures: old Express refund (v1), 2025 instead of 2026 salary table,
  wrong row in the purchase approval table.
- About 6-15 s per answer, 24 s for the first one

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- No GitHub remote. Ask before any push.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
