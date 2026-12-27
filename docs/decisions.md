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

## 9. Small local model, chosen by testing (step 4)

- **Options:** `qwen2.5:1.5b`, `qwen3:1.7b`, `qwen3.5:2b`, `qwen3.5:4b`. All have an Apache 2.0 licence.
- **Choice, made by the user on 2026-12-27:** keep `qwen2.5:1.5b`.
- **Reason:** the quality differences are too small to trust, and it leaves the most free memory for the browser
  and a reranker.
- **Method:** the same 40 dev questions, retrieved text and prompt, thinking off, one model at a time, plain-code
  scoring only. The judge was not used, so "not decided" answers count as not correct.

| Model | Correct | 95% interval | Not decided | Tables | Wrong refusals | Median time | Model RAM | Lowest free RAM | Better / worse | p |
|---|---|---|---|---|---|---|---|---|---|---|
| `qwen2.5:1.5b` (4-bit) | 26/40 | 50% to 78% | 6 | 4/10 | 2/30 | 5.7 s | 1.09 GB | 1.13 GB | - | - |
| `qwen3:1.7b` (4-bit) | 28/40 | 55% to 82% | 4 | 7/10 | 1/30 | 8.3 s | 1.76 GB | 0.29 GB | 4 / 2 | 0.69 |
| `qwen3.5:2b` (8-bit) | 27/40 | 52% to 80% | 5 | 5/10 | 1/30 | 18.4 s | 2.21 GB | 0.0 GB | 4 / 3 | 1.00 |
| `qwen3.5:2b-q4_K_M` (4-bit) | not tested | | | | | | | | | |
| `qwen3.5:4b` | not tested | | | | | | | | | |

"Better / worse" counts the questions where the model did better or worse than `qwen2.5:1.5b`. A p below 0.05 would
be unlikely to be luck. Source: `results/small-models/`.

- **Skipped models:** the 4-bit `qwen3.5:2b` needs 2.3 GB of free memory and about 1.4 GB was free. `qwen3.5:4b`
  needs 3.6 GB and at most 3.0 GB was free. So nothing is known about their quality here.
- **Timing caveats:** the times are not fully comparable. `qwen3:1.7b` started with 1.84 GB free and `qwen3.5:2b`
  used up all free memory for a moment, so both may be slower here than they normally are. The
  `qwen2.5:1.5b` time comes from a run with 2.89 GB free. The other two could not be timed again, because
  Windows maintenance was using the memory.
- **Tables:** `qwen3:1.7b` did better on 3 table questions and worse on none. This is also not proof (p = 0.25), so
  both models are compared once more at the end of step 5, with the final search setup.
- **Step 8** uses larger models of the `qwen2.5` family.

## 10. Search setup (step 5)

Rules, fixed before the first run:
- Each setup changes one thing compared with the baseline. Same 40 dev questions, model and prompt, code scores only.
- **Keep a change** only if it gives at least 3 more correct answers than the baseline (better minus worse), does not
  lower recall@5, does not add wrong refusals, and adds at most 2 seconds to the median time.
- A difference with p of 0.05 or more is called too small to trust, even if the change is kept.
- If several changes pass, their combination is tested too. It must be at least as good as the best single change.
- The judge scores only the best two setups.
- Ten setups on 40 questions means that some will look better by luck. The test questions will show it in step 9.

Chunk sizes above 1,000 characters were left out, because no section is longer than 720: the chunks would be the
same. The larger option joins the sections of a document instead, which gives one chunk per document.

## 11. Recorded demo instead of a hosted app (steps 8 to 10)

- **Options:** a hosted app, or a recorded demo made on a free Kaggle GPU.
- **Choice, made by the user on 2026-12-27:** a recorded demo with a larger model on Kaggle, 14B or more.
  `qwen2.5:1.5b` stays the model for local development.
- **How:** the model is a setting, so the same code runs in both places. The demo setup is also part of the final
  test results, and a caption names the model, so nobody thinks the demo shows the laptop version.
- **Safety:** the temporary link needs the login, shows only fictional documents and is shut down after recording.
- **Restricted text:** on Kaggle the model runs inside the notebook, so it counts as the local model there.

Written before the judge scored the best two setups (`current-policies` and `current+tables`):
- The user asked for the simpler setup when results are close. "Close" means at most 1 question apart, without the 4
  "not permitted" questions, which can only be right by luck until step 6.
- So `current-policies` is chosen, unless `current+tables` is at least 2 questions better with the judge.
