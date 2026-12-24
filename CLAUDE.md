# Enterprise Knowledge Assistant

An internal assistant for a fictional company. Employees ask questions in plain English and get answers
from company documents, with sources, limited to the documents their role may read.

It is a portfolio project for AI Engineer / GenAI Engineer roles. It must show four things:
RAG, evaluation, access control, and cost-aware model routing.

## How to work with me

- Use brief, simple language. Explain a technical term the first time you use it.
- Build one step at a time. I paste the steps from `PROMPTS.md`. Do not start the next step early.
- Before coding a step: say what you will build and which files change, in a few lines. Then build it.
- After each step, tell me:
  1. what now works
  2. the exact PowerShell commands to check it myself
  3. what is weak or unfinished
  4. three interview questions this step could raise, with short answers
- I must be able to explain every file. Prefer simple, readable code over clever code.
- If a choice costs money, weakens security or changes this plan, ask me first.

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
| Local model | Ollama, `qwen2.5:1.5b` to start |
| Bigger model | A free API tier, chosen in step 7 |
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
docs/         decisions.md, interview-notes.md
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

- [ ] 0 Setup
- [ ] 1 Documents
- [ ] 2 Basic RAG
- [ ] 3 API and UI
- [ ] 4 Evals
- [ ] 5 Better search
- [ ] 6 Access control
- [ ] 7 Gateway and routing
- [ ] 8 Kaggle comparison
- [ ] 9 Final results and README
- [ ] 10 Release and resume
