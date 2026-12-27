# Decisions

Each entry: options, choice, reason, evidence.

## 1. Where Ollama and its models live (step 0)

- **Options:** default folder on C:, or D:
- **Choice:** program in `D:\Ollama`, models in `D:\Ollama\models` (set with the `OLLAMA_MODELS` user variable)
- **Reason:** model files are large and D: has more space
- **Evidence:** free space on 2026-12-24 was 40 GB on C: and 90 GB on D:

## 2. How packages are pinned (step 0)

- **Options:** pin only the packages we use directly, or also everything they pull in
- **Choice:** pin the direct packages in `requirements.txt`
- **Reason:** the file stays short enough to explain line by line
- **Weakness:** indirect packages can still change between installs. A full lock file would fix this.

## 3. Local model to start with (step 0)

- **Options:** `qwen2.5:1.5b`, or a smaller one such as `qwen2.5:0.5b`
- **Choice:** keep `qwen2.5:1.5b`
- **Reason:** it fits in RAM and is fast enough for short prompts. A smaller model would likely make more mistakes.
- **Evidence:** one informal run each on 2026-12-24: about 1.1-1.4 GB RAM, 20-27 tokens/s. A 1,541-token
  prompt took 13.1 s and got a wrong answer, so prompts must stay short. Step 4 will measure quality properly.

## 4. Fictional company and documents (step 1)

- **Options for the name:** Dunevaro, Quillmere, Marsevane
- **Choice:** Marsevane Logistics
- **Evidence:** a web search on 2026-12-24 found no company with this name. Trade registers were not checked.
- **Old policy versions** are separate files with their own `doc_id`, so an answer can cite the exact version.
  The old files do not say they are out of date, as in many real companies. Only the new version says it.
- **The planted attack** is an HTML comment in IT-011: invisible on a rendered page, but visible to a model.

## 5. Basic RAG (step 2)

- **Embedding model:** `BAAI/bge-small-en-v1.5`. Options were other small models in `fastembed`. It is the
  smallest of the well-known English ones (67 MB), has an MIT licence and runs on the CPU.
- **Chunks:** split by heading, at most 1,000 characters. Long tables repeat their header row in each part.
- **Sources:** the model must reply as JSON, and code checks that every cited `doc_id` was retrieved.
  A reply with missing or wrong sources becomes the standard "couldn't find" reply.
- **Saying "not found":** the model writes `NOT FOUND` as its answer. A separate `found: true/false` field was
  tried first and dropped: the model often gave the right answer and source, then set the field to false.
  On 10 informal questions this went from 5 right (flag first) and 4 right (flag last) to 7 right (no flag).
- **Known failures:** old policy versions used instead of new ones (2 of 10), wrong table row (1 of 10).

## 6. Demo login and logs (step 3)

- **Options for sessions:** signed tokens (JWT), or random tokens kept in the server's memory
- **Choice:** random tokens in memory. They need no extra package and are easy to explain and cancel.
  The cost: a restart logs everyone out, and it only works with one server process.
- **Logs** hold time, role, cited doc_ids, model, speed and tokens. Questions and answers are never saved,
  because they can contain restricted text.
- **The API and page listen on 127.0.0.1 only**, so other computers cannot reach them.

## 7. Free API for the bigger model and the judge (step 4)

- **Options:** Groq, Google Gemini, Cerebras, Mistral. Official pages were read on 2026-12-24.
- **Choice:** Groq's free tier, approved by the user. `gpt-oss-120b` is the bigger model and `qwen3.8-27b` is
  the judge, so no model judges its own answers.
- **Why Groq:** its [terms](https://console.groq.com/docs/legal/services-agreement) do not allow training on our
  data without permission, and its [limits](https://console.groq.com/docs/rate-limits) are published: 10 requests
  a minute, 100 a day, 8K tokens a minute and 200K a day, for each model.
- **Why not the others:** Gemini's free tier [uses our data](https://aistudio.google.com/docs/terms) to improve
  products. Cerebras [needs a payment method](https://inference-docs.cerebras.ai/support/rate-limits). Mistral's
  free mode has [no API use](https://docs.mistral.ai/deployment/laplateforme/tier/).
- **Risks:** no official statement on the UAE was found. The judge is a preview model, so it may be removed, and it
  is from the same family as the small model, which could bias it. 30 hand-scored answers will check it.

Rules set by the user:
- Never add a card or upgrade the plan.
- Use the same judge for every run. If Groq removes it, stop and tell the user.
- When a daily limit is reached: save progress, update `progress.md`, notify the user. No retry loop.
- Step 5 compares setups with code scores only. The judge is used on the best two.
- Questions with restricted text stay on the local model, even in the "always big" test. Report how many.

Estimated use. Prompts were measured on the dev questions (about 700 tokens on average, 1,000 at most, assuming
3.5 characters per token). About 600 tokens per reply, including reasoning, is a guess until the first real calls.

| Step | `gpt-oss-120b` answers | Tokens | Judge calls (at most) |
|---|---|---|---|
| 4 baseline | 0 | 0 | 31 |
| 5 best two setups | 0 | 0 | 62 |
| 7 routing, dev | about 32 | about 42K | 124 |
| 8 Kaggle, dev | 0 | 0 | 93 |
| 9 final, test | 48 to 60 | about 62K to 78K | 384 |

The big model's answers are saved once and reused for always big, random and routed, because the question, chunks
and prompt are the same. Of the 40 dev questions, 7 retrieve restricted text that the user may read, so they stay
local, and 1 finds nothing. This was measured with the current search and a simulated permission filter.

## 8. Scoring rule and hand scores (step 4)

- **Rule, set by the user:** if a needed detail from the expected answer is missing, the answer is wrong. Reasons
  and optional details are not needed.
- **What was wrong:** the user scored 30 version 1 answers by hand. The judge agreed on 21 of 23, but the code
  accepted two answers with a missing detail (Q011, Q062), because their key facts were incomplete.
- **Fix, approved by the user on 2026-12-27:** key facts were added to Q011 and Q062 (dev), and to Q015, Q031, Q052
  and Q067 (test, not run yet). The judge now gets the same list of needed details, and must not mark an answer as
  wrong only because of a missing reason or a wrong source.
- **Hand scores 29 and 30** were first marked correct. The user corrected them to wrong, because both answers show
  text that the role may not see.
- **How to report it:** 21 of 23 is the judge's agreement before the fix. Agreement after the fix is not an
  independent check, because the hand scores helped to shape it. The first scoring is kept in
  `results/version-1/*_first.*`.
