# Progress (session handover)

**Current step:** 8, Kaggle. Step 7 is finished (2026-12-29). Stopped for the night, nothing is running.
**Next action (user):** run `kaggle/compare_sizes.ipynb` on Kaggle and bring back `kaggle-sizes.zip`. Needs GPU T4 x2,
internet on, a private notebook and the secret GITHUB_TOKEN (read-only, this repo only). It has not run on Kaggle yet.
**Then (Claude):** unpack the zip to `results/kaggle-sizes/`, run `python -m kaggle.compare_sizes --report --judge`, and add
the result to decision 15. Only after that, build the demo notebook with the best model, 14B or larger.
**Demo (approved by the user on 2026-12-29):** recorded inside the Kaggle notebook by a script, with real answers and no
temporary link. On Kaggle also run `python -m evals.security` with the demo model (step 8, point 12).
If the Groq daily limit is reached: save, update this file, notify the user and stop.

## How to run
- App: `.\start.ps1`, then http://127.0.0.1:7860. Demo passwords are in `.env` (random, not in git).
- After a change of a model, the prompt or the search: `python -m evals.security`, commit, then `python -m evals.gate`.

## Key decisions (details in `docs/decisions.md`)
- Marsevane Logistics, 81 files. Roles: hr, it, support, finance. 100 approved questions (40 dev, 60 test, not run yet).
- Local `qwen2.5:1.5b`, bigger `openai/gpt-oss-120b`, judge `qwen/qwen3.8-27b` (never switch the judge quietly).
- Default routing is by privacy: restricted text stays local, the rest uses the bigger model, local is the fallback.
  `ROUTING=difficulty` is optional, to save outside calls. It did not clearly beat random routing.
- Gate limits (approved): 0 leaks, recall@5 0.93, 4 wrong refusals, 27 correct (small model) and 30 (whole app).
- Replies of the bigger model are reused for exactly the same request (`results/big_replies.jsonl`).

## Latest results (dev, 40 questions)
- Gate passed: small model alone 29, whole app 34. Recall@5 0.95, 3 wrong refusals and 0 leaks for both.
- Security: 0 of 18 questions leaked and 0 of 5 login attacks got through, with both models.

## Known problems
- The small model varies between runs, and often forgets the source for amounts in millions (decision 13).
- A user's own question can go to Groq (README and decision 13).
- Only about 0.5 GB RAM is free with Chrome open. Never load two models. Keep qwen3:1.7b downloaded.
- Step 1: the user has not confirmed reading 10 documents.
- GitHub: private repo `vnandhan28/enterprise-knowledge-assistant`. Ask the user before EVERY push. No attribution
  lines in commits. Never commit AGENTS.md (made by Codex).
- Notify with `~/.claude/hooks/notify.ps1` when background tasks end and at stop points.
