# Progress (session handover)

**Current step:** 7. Part 1 (gateway, routing, security) is finished on 2026-12-29. Now part 2.
**Part 2 (before step 8; dev questions only; plain code where possible to save Groq calls):**
1. [ ] Context precision in the search metrics.
2. [ ] Quality gate, one command: fails on leaks or if accuracy, recall@5 or wrong refusals get worse than limits.
   SUGGEST the limits and WAIT for approval.
3. [ ] Consistency: 10 dev questions 3 times each, how often do answers agree?
4. [ ] Thumbs up/down in Gradio, saved locally without restricted text, never reported as real user data.
5. [ ] `docs/evaluation.md`, one page: what, why, how the judge was checked, limits.
If the Groq daily limit is reached: save, update this file, notify the user and stop.
**Next:** step 8 (Kaggle). Decision 11: recorded demo with a 14B or larger qwen2.5, set by `LOCAL_MODEL`. A model
in the private Kaggle notebook counts as local (agreed by the user). Run `python -m evals.security` there too.

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Security tests: `python -m evals.security`. Routing: `python -m evals.compare_routing prompt-untrusted --judge`

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics, 81 files. Roles: hr, it, support, finance. 100 approved questions (40 dev, 60 test).
- Local `qwen2.5:1.5b`, bigger `openai/gpt-oss-120b`, judge `qwen/qwen3.8-27b` (never switch the judge quietly).
- `bge-small-en-v1.5`, chunks up to 1,000 characters, top 4, vector search, current policies only.
- One checkpoint for every outside call. Scoring: code first, judge only if unclear, restricted is code only.

## Latest results (dev, 40 questions)
- Small 29, router 33, always big 34, random 32.0. The router does not clearly beat random (31% of draws as good).
- Security: 0 of 18 questions leaked and 0 of 5 login attacks got through, with both models.
- Version 1 was 26 of 40. The judge agreed with the user on 21 of 23.

## Known problems
- Only about 0.5 GB RAM is free with Chrome open. Never load two models. Keep qwen3:1.7b downloaded.
- The small model is not perfectly repeatable, so one question of difference can be chance.
- Step 1: the user has not confirmed reading 10 documents.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Step 7 commits are not pushed. No attribution lines in commits. Never commit AGENTS.md (made by Codex).
- Notify with `~/.claude/hooks/notify.ps1` when background tasks end and at stop points.
