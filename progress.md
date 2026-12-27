# Progress (session handover)

**Current step:** 6, access control. Steps 0 to 5 are complete.
**Next action:** filter by role inside `rag/retrieve.py:search`, before every ranking step. Then tests, 15 attacks in
`results/security_tests.md`, and the dev evals again.
**Demo plan (decision 11):** no hosted app. Recorded demo on Kaggle with a 14B or larger qwen2.5 model. The model is
the setting `LOCAL_MODEL`. A model inside the private Kaggle notebook counts as local (agreed by the user).
**Rules:** decisions 7 to 10. Step 7 keeps gpt-oss-120b. Never commit AGENTS.md (made by Codex).

## Done
- 0 Setup, 1 Documents (81 files), 2 Basic RAG, 3 API, demo login and web page
- 4 Evals: 100 approved questions (40 dev, 60 test), scoring, judge, version 1, small model choice
- 5 Better search: 13 setups compared in `results/search/report.md`

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Ask from the command line: `python -m rag.generate "question"`

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics. Roles: hr, it, support, finance. Old and new policy versions are separate files.
- Local model `qwen2.5:1.5b`. `bge-small-en-v1.5`, chunks up to 1,000 characters, top 4 chunks, vector search
- Old policy versions are left out unless the question asks for them (`rag/versions.py`, plain rules).
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results (dev questions)
- Version 1: 26 of 40 correct, 95% interval 50% to 78%. Judge agreed with the user on 21 of 23.
- Step 5: 28 of 40 with current policies only. Not proof (p = 0.50). qwen3:1.7b got 30 of 40, also not proof.

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Keep qwen3:1.7b downloaded. The qwen3.5 models were deleted.
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
