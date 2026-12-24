# Progress (session handover)

**Current step:** 4, evals. Paused by the user on 2026-12-24. Nothing is running.
**Judge:** 11 of 23 verdicts saved, last one Q032, next Q034. All 40 version 1 answers are saved.
**Downloads:** qwen2.5:1.5b, qwen3:1.7b and qwen3.5:2b are finished. qwen3.5:4b is partly downloaded.
**Waiting for the user:** (1) scores for the 30 answers in `results/version-1/hand_scoring_sheet.md`,
(2) Chrome, ChatGPT and Steam closed before the model test. Show no judge or code scores before (1).
**Next action, in this order:**
1. Ask for both. Meanwhile run `python -m evals.run_evals version-1 --judge` and `ollama pull qwen3.5:4b`.
2. With both finished, run `python -m evals.compare_models <model>` for each model, one at a time.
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
- `bge-small-en-v1.5` embeddings, chunks up to 1,000 characters, top 4 chunks
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results
- None to report yet: version 1 is not fully scored.

## Known problems
- No permission filter until step 6. The page says "Not yet secured".
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Step 1 also asks the user to read 10 documents. Not confirmed yet.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
