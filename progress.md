# Progress (session handover)

**Current step:** 4, evals. The first baseline is kept as `results/version-1` (40 answers saved).
**Waiting for the user:** (1) scores for the 30 answers in the chat, (2) apps closed, to free memory.
**Next action:** finish the judge: `python -m evals.run_evals version-1 --judge`. Then test the small models one at
a time with `python -m evals.compare_models <model>`: qwen2.5:1.5b, qwen3:1.7b, qwen3.5:2b, qwen3.5:4b.
Recommend one, wait for the choice, rerun the full baseline as "version-2", and record it in decisions.md and
CLAUDE.md. Step 8 uses larger models of the same family. Step 7: keep gpt-oss-120b, no other Groq models.
Never show judge or code scores before the user has scored the 30 answers.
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
