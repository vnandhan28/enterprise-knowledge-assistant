# Progress (session handover)

**Current step:** 4, evals. Version 1 is answered, judged (23 of 23) and hand-scored (30 answers).
**Hand scores:** `results/version-1/hand_scores.json`. The user's rule: a missing needed detail is wrong.
The judge agrees on 21 of 23. The code does not fully follow the rule, because some key facts are incomplete.
**Waiting for the user:** (1) decisions on the scoring rule and on scores 21, 29 and 30, (2) apps closed.
**Next action, in this order:**
1. Change no scoring before the user answers. Then fix the rule, rescore version 1 and rerun the judge.
2. Run `python -m evals.compare_models <model>` for each of the four small models, one at a time.
3. Recommend one, say why each version 1 answer was wrong (search or model), and wait for the choice.
4. Rerun the full baseline as `version-2`. Record it in decisions.md and CLAUDE.md. Step 8 uses that family.
**Rules:** decision 7 for Groq. Step 7 keeps gpt-oss-120b, with no other Groq models.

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

## Latest results
- Version 1 first scoring is in `results/version-1/summary.json`. It will change with the new rule.

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
