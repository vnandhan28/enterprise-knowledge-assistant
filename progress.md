# Progress (session handover)

**Current step:** 7, gateway and routing. Started on 2026-12-29.
**Part 1 (now):** gateway with fakes first, then real calls. Security checks, each with a test: (1) one checkpoint for
every outside call, also fallbacks and the judge, (2) send only the needed sections, (3) mark document text as
untrusted, (4) no restricted text or prompts in logs, cache or errors, (5) one command for the security tests, run now
with the bigger model and again in step 8. Then: always small, always big, random, our router.
If the Groq daily limit is reached: save, update this file, notify the user and stop.
**Part 2 (only after part 1 is finished, tested and committed, and before step 8; dev questions only):**
1. Context precision in the search metrics. 2. Quality gate, one command: fails on leaks or if accuracy, recall@5 or
wrong refusals get worse than limits. SUGGEST the limits and WAIT for approval. 3. 10 dev questions 3 times each: how
often do answers agree? 4. Thumbs up/down in Gradio, saved locally without restricted text, never reported as real
user data. 5. `docs/evaluation.md`, one page: what, why, how the judge was checked, limits. Plain code where possible.
**Demo plan (decision 11):** no hosted app. Recorded demo on Kaggle with a 14B or larger qwen2.5 model. The model is
the setting `LOCAL_MODEL`. A model inside the private Kaggle notebook counts as local (agreed by the user).
**Rules:** decisions 7 to 12. Step 7 keeps gpt-oss-120b. Never commit AGENTS.md (made by Codex).

## Done
- 0 Setup, 1 Documents (81 files), 2 Basic RAG, 3 API, demo login and web page. 4 Evals: 100 approved questions (40 dev, 60 test), scoring, judge, version 1, small model choice
- 5 Better search: 13 setups compared in `results/search/report.md`. 6 Access control: filter inside the search, attacks in `results/security_tests.md`

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- Ask from the command line: `python -m rag.generate hr "question"` (role first)

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics. Roles: hr, it, support, finance. Old and new policy versions are separate files.
- Local model `qwen2.5:1.5b`. `bge-small-en-v1.5`, chunks up to 1,000 characters, top 4 chunks, vector search
- Old policy versions are left out unless the question asks for them (`rag/versions.py`, plain rules).
- The model replies as JSON. Code checks sources. No separate "found" flag, because it was unreliable.
- Scoring: code first, judge only if unclear. Restricted questions are code only (at least 9 dev, 12 test).

## Latest results (dev questions)
- Version 1: 26 of 40 correct, 95% interval 50% to 78%. Judge agreed with the user on 21 of 23.
- Step 5: 28 of 40 with current policies only. Not proof (p = 0.50). qwen3:1.7b got 30 of 40, also not proof.
- Step 6: 29 of 40 with the permission filter, no leaks. Not answerable fell from 5/5 to 3/5: a small model
  weakness without a clean fix, see decision 12. One question of difference between runs can be chance.

## Known problems
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Keep qwen3:1.7b downloaded. Step 1: the user has not confirmed reading 10 documents.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push.
  Commit IDs changed on 2026-12-24, see `docs/commit_map.md`. No attribution lines in commits.

- Notify with `~/.claude/hooks/notify.ps1` when background tasks end and at stop points.
