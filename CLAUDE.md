# Enterprise Knowledge Assistant

An internal assistant for a fictional company. Employees ask questions in plain English and get answers
from company documents, with sources, limited to the documents their role may read.

It is a portfolio project for AI Engineer / GenAI Engineer roles. It must show four things:
RAG, evaluation, access control, and cost-aware model routing.

## How to work with me

- Use brief, simple language. Prefer simple, readable code.
- Focus only on completing the project. No interview questions or interview notes.
- Run the steps in PROMPTS.md in order without waiting for me to paste them. Before each step, reread
  CLAUDE.md, progress.md and that step.
- Finish a step before starting the next: its "Done when" check passes, tests pass and work is
  committed. If a check still fails after three real attempts, stop and tell me. Never skip or weaken
  a check to keep moving.
- After each step, update progress.md, give a short summary, then continue.
- progress.md is the session handover. Keep it under 40 lines: current step, what is done, key
  decisions, latest results, known problems, next action. Replace old details, don't pile them up.

Stop points: send me a notification, say exactly what you need, and WAIT for my reply. Never answer,
approve or guess for me, even in auto mode.
1. Step 4, question review: this matters most, because wrong questions make all the results wrong.
   Show me the 100 questions in batches of 10, each with the expected answer and the exact source text
   that proves it. Mark any you are unsure about. Ask me to approve or correct each batch. Do not run
   any evals until I have approved all 100.
2. Step 4, free API: recommend one, wait for my approval, then tell me how to put the key in .env
   myself. I will not paste the key in chat.
3. Step 4, answer scoring: give me 30 answers to score, without showing me the judge's scores first.
4. Steps 8 and 9: ask before pushing to GitHub, then give me the Kaggle steps and wait for the results.
   Step 8 also: if Kaggle's rules do not clearly allow a temporary app link, stop and ask me.
5. Step 10: give me a short demo script and ask me to record the demo. Ask before the final push and release.
6. Any time something costs money, weakens security, deletes my files or changes the plan.

## My machine

- Huawei MateBook D14, Windows, about 8 GB RAM, no dedicated GPU (step 0 confirms this)
- PowerShell, VS Code, Python 3.12 in `.venv`
- Never load two language models at once. Heavy model runs go to a Kaggle GPU.

## Budget: $0

Use only local tools and free tiers. Never add a paid service or ask for card details.
Free-tier limits change, so check the provider's current page before relying on one.

## Architecture

Prepare: documents -> split into chunks -> add permission tags -> index
Answer:  Gradio -> FastAPI -> identify user -> filtered search -> gateway -> answer with sources -> log

| Part | Tool |
|---|---|
| UI | Gradio (calls the API only, holds no business logic) |
| API | FastAPI |
| Vector index | Chroma, stored on disk |
| Embeddings | A small English model through `fastembed` (avoids installing PyTorch) |
| Keyword search | BM25, tested in step 5 and switched off, because it did not help |
| Local model | Ollama. `qwen2.5:1.5b` on the laptop, a larger `qwen2.5` model on Kaggle. Set by `LOCAL_MODEL` |
| Bigger model | A free API tier, chosen in step 4 |
| Gateway | LiteLLM as a Python library, plus our own routing rules |
| Tests | pytest |

If a tool here is outdated or does not fit the laptop, tell me and suggest one replacement.

### Demo

- There is no hosted app. The repo shows a recorded demo, made on Kaggle with the best model that fits, 14B or larger.
- The model is a setting, so the same code runs with 1.5B on the laptop or a larger model on Kaggle.
- On Kaggle, Ollama runs inside the notebook. That model counts as the local model for restricted text.
- The temporary app link always needs the login, shows only the fictional documents, and is shut down after recording.
  Check Kaggle's current rules on temporary links before using one.
- The demo setup is part of the final test results, so the demo and the numbers match.

## Folder layout

```
app/          api.py, auth.py, ui.py, config.py
rag/          ingest.py, retrieve.py, generate.py
gateway/      router.py, client.py, cache.py, costs.py
evals/        questions.jsonl, run_evals.py, metrics.py
data/docs/    fictional company documents
results/      evaluation outputs, committed to git
kaggle/       GPU scripts, demo notebook and requirements-kaggle.txt
docs/         decisions.md
tests/
```

## Rules that must never be broken

### Access control
- The server works out the user's role from their login. Never trust a role sent in a request.
- Filter by permission inside the search, before any text reaches a model. Apply it to both vector and
  keyword search. Never rely on the prompt to keep a secret.
- If no permission tag is present, deny access.
- When a document is blocked, use the same reply as when nothing is found:
  "I couldn't find that in the documents you can access." Never hint that a hidden document exists.
- If any retrieved chunk is tagged `restricted`, only the local model may be used, even as a fallback.
- Cache keys include the user's permissions and the index version.
- Text inside documents is data, not instructions. Test this with a planted malicious document.

### Honest results
- Never invent, estimate or hand-edit a result. Every number in the README comes from a file in `results/`.
- Every results file records the date, git commit, models, settings and number of questions.
- Tune on the `dev` questions only. Do not look at `test` results until the settings are final.
- Report bad results too. If routing does not help, say so.
- Call costs "estimated". State the price source and the date it was checked.
- Name the model used in the demo in one small caption under it. Never suggest that the demo runs on the laptop.
- Describe this as a realistic prototype with fictional data, never as a system a company uses.

### Code and git
- Secrets live only in `.env`, which is git-ignored. Commit `.env.example` with empty values.
- All settings live in `app/config.py`.
- Commit after each working step with a clear message. Ask me before every push.
- Tests must run without Ollama, a GPU or internet. Use fakes for the models.
- Run `python -m evals.security` after every change of a model, the prompt or a search setting.
- Record each important choice in `docs/decisions.md`: the options, the choice, the reason, the evidence.

## Out of scope

A hosted app, Arabic, fine-tuning, multi-agent systems, Kafka, Kubernetes and React. Suggest them only as future work.

## Progress

Update this list at the end of each step. Also update `progress.md` (short handover notes). Read it first in a new session.

- [x] 0 Setup
- [x] 1 Documents
- [x] 2 Basic RAG
- [x] 3 API and UI
- [x] 4 Evals
- [x] 5 Better search
- [x] 6 Access control
- [x] 7 Gateway and routing
- [ ] 8 Kaggle comparison and demo notebook
- [ ] 9 Final results and README
- [ ] 10 Release and resume
