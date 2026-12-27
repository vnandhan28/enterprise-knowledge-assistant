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
5. Step 10: ask before the final push and release, then ask me to record the demo.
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
| Keyword search | BM25 |
| Local model | Ollama, `qwen2.5:1.5b`, chosen by testing in step 4. Step 8 uses larger `qwen2.5` models |
| Bigger model | A free API tier, chosen in step 4 |
| Gateway | LiteLLM as a Python library, plus our own routing rules |
| Tests | pytest |

If a tool here is outdated or does not fit the laptop, tell me and suggest one replacement.

## Folder layout

```
app/          api.py, auth.py, ui.py, config.py
rag/          ingest.py, retrieve.py, generate.py
gateway/      router.py, client.py, cache.py, costs.py
evals/        questions.jsonl, run_evals.py, metrics.py
data/docs/    fictional company documents
results/      evaluation outputs, committed to git
kaggle/       GPU scripts and requirements-kaggle.txt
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
- Describe this as a realistic prototype with fictional data, never as a system a company uses.

### Code and git
- Secrets live only in `.env`, which is git-ignored. Commit `.env.example` with empty values.
- All settings live in `app/config.py`.
- Commit after each working step with a clear message. Ask me before every push.
- Tests must run without Ollama, a GPU or internet. Use fakes for the models.
- Record each important choice in `docs/decisions.md`: the options, the choice, the reason, the evidence.

## Out of scope

Arabic, fine-tuning, multi-agent systems, Kafka, Kubernetes and React. Suggest them only as future work.

## Progress

Update this list at the end of each step. Also update `progress.md` (short handover notes). Read it first in a new session.

- [x] 0 Setup
- [x] 1 Documents
- [x] 2 Basic RAG
- [x] 3 API and UI
- [x] 4 Evals
- [ ] 5 Better search
- [ ] 6 Access control
- [ ] 7 Gateway and routing
- [ ] 8 Kaggle comparison
- [ ] 9 Final results and README
- [ ] 10 Release and resume
