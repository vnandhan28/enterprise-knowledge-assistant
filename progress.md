# Progress (session handover)

**Current step:** 5, better search. Step 4 is complete: `results/version-1/report.md` is the baseline.
**Next action:** build the search setups, test one change at a time on dev, make one table.
**Extra work the user asked for in step 5:**
1. Also test turning each table row into a sentence with its column names. Report table questions separately.
2. At the end, compare qwen2.5:1.5b and qwen3:1.7b once more on dev, with the final search setup.
**Rules:** decisions 7 to 9. Step 5 uses code scores only, the judge only for the best two setups. Step 7 keeps
gpt-oss-120b. Step 8 uses larger qwen2.5 models. Never commit AGENTS.md (made by Codex).

## Done
- 0 Setup, 1 Documents (81 files), 2 Basic RAG, 3 API, demo login and web page
- 4 Evals: 100 approved questions (40 dev, 60 test), scoring, judge, version 1, small model choice

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Ask from the command line: `python -m rag.generate "question"`

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics. Roles: hr, it, support, finance. Old and new policy versions are separate files.
- Local model `qwen2.5:1.5b`. `bge-small-en-v1.5`, chunks up to 1,000 characters, top 4 chunks
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results (dev questions)
- Version 1: 26 of 40 correct, 95% interval 50% to 78%. Judge agreed with the user on 21 of 23.

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Keep qwen3:1.7b. Ask the user before deleting the three qwen3.5 downloads (7.4 GB).
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
