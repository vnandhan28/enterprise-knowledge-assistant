# Progress (session handover)

**Current step:** 4, evals. Version 1 is final: `results/version-1/summary.json`. Small models are compared.
**Waiting for the user:** choice of the small model (recommended: qwen3:1.7b). See `results/small-models/report.md`.
**Next action after the choice:**
1. Set `LOCAL_MODEL` in `app/config.py` (and `.env` if it is there). Record it in decisions.md and CLAUDE.md.
2. Rerun the full baseline: `python -m evals.run_evals version-2 --judge`. Then finish step 4, go to step 5.
3. Step 8 uses larger models of the same family.
**Not tested, not enough memory:** qwen3.5:4b, and the 4-bit qwen3.5:2b (downloaded, needs 2.3 GB free).
**Rules:** decisions 7 and 8. Step 7 keeps gpt-oss-120b. Never commit AGENTS.md (made by Codex).

## Done
- 0 Setup, 1 Documents (81 files), 2 Basic RAG, 3 API, demo login and web page
- 4 (part): 100 approved questions, 40 dev and 60 test (`python -m evals.questions`), and scoring rules

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Ask from the command line: `python -m rag.generate "question"`

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics. Roles: hr, it, support, finance. Old and new policy versions are separate files.
- `bge-small-en-v1.5`, chunks up to 1,000 characters, top 4 chunks
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results (dev questions)
- Version 1 (qwen2.5:1.5b): 26 of 40 correct, 95% interval 50% to 78%. Judge agreed with the user on 21 of 23
  before the scoring fix. Causes of the 14 wrong answers: 3 search, 7 model, 4 no permission filter yet.

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
