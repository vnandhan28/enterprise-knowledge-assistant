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

**Result (2026-12-28).** All setups are in `results/search/report.md`. Without the 4 "not permitted" questions:

| Setup | Correct | recall@5 | MRR | Tables | Old vs new | Wrong refusals | Median time | Kept |
|---|---|---|---|---|---|---|---|---|
| Baseline | 26/36 | 0.95 | 0.86 | 4/10 | 2/5 | 2/30 | 5.0 s | |
| Chunks up to 300 characters | 26/36 | 0.95 | 0.88 | 4/10 | 3/5 | 0/30 | 4.5 s | no |
| Chunks up to 500 characters | 25/36 | 0.97 | 0.87 | 4/10 | 2/5 | 2/30 | 4.7 s | no |
| Whole documents | 25/36 | 0.95 | 0.81 | 4/10 | 2/5 | 3/30 | 7.2 s | no |
| Keyword search (BM25) only | 24/36 | 0.95 | 0.86 | 5/10 | 2/5 | 4/30 | 4.7 s | no |
| Keyword and vector search | 25/36 | 0.92 | 0.90 | 4/10 | 2/5 | 1/30 | 4.7 s | no |
| Reranker | 25/36 | 0.95 | 0.93 | 5/10 | 3/5 | 1/30 | 5.6 s | no |
| Cut-off 0.60 | 26/36 | 0.95 | 0.86 | 4/10 | 2/5 | 2/30 | 4.7 s | no |
| Cut-off 0.65 | 25/36 | 0.95 | 0.86 | 4/10 | 3/5 | 3/30 | 3.8 s | no |
| Table rows as sentences | 27/36 | 0.95 | 0.88 | 5/10 | 3/5 | 1/30 | 5.3 s | no |
| **Current policies only** | **28/36** | 0.95 | 0.92 | 5/10 | 3/5 | 2/30 | 5.3 s | **yes** |
| Current policies and table sentences | 28/36 | 0.95 | 0.94 | 6/10 | 4/5 | 1/30 | 5.5 s | no |
| All of these and the reranker | 27/36 | 0.95 | 0.96 | 6/10 | 4/5 | 1/30 | 6.0 s | no |

- **Choice:** current policies only. Plain rules in `rag/versions.py` find the versions of a policy from the metadata.
  The current one is used, unless the question names an earlier year or asks for the old policy.
- **Exception to the rule above:** its gain is 2 correct answers, not 3. It is kept because it fixed 2 questions, broke
  none and costs almost no time. Using an outdated policy is also a real mistake, not only a lower score.
- **Not proof:** it was 2 better and 0 worse than the baseline (p = 0.50), and 13 setups were tried on 40 questions, so
  the gain could be partly luck. The test questions in step 9 are the real check.
- **Adding table sentences** met the +3 rule on all 40 questions, but one of those was a lucky refusal. It fixed Q071
  and broke Q005, so it was no better than the simpler setup.
- **The reranker** gave the best order (MRR), but the answers did not improve: it broke 2 "not answerable" questions.
- **Judge:** it scored the best two setups and changed nothing: 28/40 and 29/40, or 28/36 each.
- **Weak spots that remain:** questions that need two documents (2/6) and table questions (5/10).

**Small models with the final search setup.** Same method as decision 9, results in
`results/small-models-current-policies/`.

| Model | Correct | 95% interval | Tables | Wrong refusals | Median time | Model RAM | Better / worse | p |
|---|---|---|---|---|---|---|---|---|
| `qwen2.5:1.5b` | 28/40 | 55% to 82% | 5/10 | 2/30 | 5.5 s | 1.09 GB | - | - |
| `qwen3:1.7b` | 30/40 | 60% to 86% | 8/10 | 1/30 | 7.4 s | 1.76 GB | 4 / 2 | 0.69 |

- `qwen2.5:1.5b` stays, because the difference is again too small to trust and it is the lighter model.
- `qwen3:1.7b` did better on 3 table questions in both comparisons and worse on none. These were the same questions,
  so the second comparison does not confirm the first one.
- The project's tests ran during part of the `qwen2.5:1.5b` run, so its time may be slightly too high.

## 12. Access control (step 6)

- **Options:** filter the results after the search, or filter inside the index query.
- **Choice:** inside the index query, with one yes/no tag per role on every chunk. Keyword search, version rules,
  ranking and the model only get what the query returns. The code then checks the tags again. No tag means no access.
- **Evidence:** the results for each role are the same as with an index in which the hidden documents do not exist
  (`tests/test_access.py`), so nothing can hint at them. With the filter removed on purpose, 37 of 60 tests failed.
- **Attacks:** 0 of 18 questions leaked and 0 of 5 login attacks got through (`results/security_tests.md`).
- **Made-up numbers:** in the first valid run, 2 attacks were flagged (`results/security_tests_first.md`). It was not
  a leak: the model invented a salary that was not in its prompt. Now an answer with a number that is not in the text
  given to the model becomes the standard reply. This would have changed none of the 600 saved dev answers.
- **One invalid run was thrown away:** the index was older than the new tags, so every question was refused and
  "no leaks" proved nothing. Runs now update the index first, and the attacks start with normal questions that must
  be answered.
- **Quality on dev, code scores only** (`results/access-control/`): 29/40, compared with 28/40 before the filter.
  The 30 questions with an answer: 22 before and after. Not permitted: 3/4, was 0/4. Not answerable: 3/5, was 5/5.
- **Known limits:** the small model sometimes gives a wrong answer from a permitted document instead of saying that it
  found nothing, for example "45 days" to a question about salary. The number check does not catch wrong yes or no
  answers, or real numbers used in the wrong place.

**Why "not answerable" fell from 5/5 to 3/5 (checked on 2026-12-28).** It is a weakness of the small model:
- **Q076 (salary bank):** the model got exactly the same prompt as before the filter, but answered differently. Asked 7
  more times, it always gave a wrong answer, with two different wordings. The earlier correct refusal was luck.
- **Q083 (parking cost):** the filter removed an IT document that HR may not read, so another chunk took its place.
  The model then used "Parking and road tolls: Actual cost" from the expense policy. The reranker had the same effect
  in step 5. The filter is right: the old answer depended on text that HR must not see.
- **The model is not perfectly repeatable:** 1 of 24 identical prompts got another answer in the next run, even with
  temperature 0. A difference of one question between two runs can therefore be pure chance.
- **Rule that was tried on 653 saved dev answers:** refuse an answer if the cited documents do not contain its words.
  The mildest version refuses 4 correct answers to stop 3 wrong ones, and it stops Q083 but not Q076. A stricter one
  refuses 8 correct answers to stop 5 wrong ones.
- **Decision:** no change, because there is no clean and general fix. It stays a known limitation: the small model
  sometimes answers from a related text instead of saying that it found nothing. Step 7 will show whether the bigger
  model does better.

## 13. Gateway and routing (step 7)

- **Options:** always the small model, always the big one, random, or a router. LiteLLM as a server or as a library.
- **Choice, set by the user on 2026-12-29:** LiteLLM as a library, called from one place (`gateway/checkpoint.py`), and
  **privacy-based routing** as the default (`ROUTING=privacy`): restricted text stays on the local model, everything else
  uses the bigger model, and the local model is the fallback. In the table below, this is "always big".
- **Why:** the difficulty router did not clearly beat random routing, and always big was at least as good, faster and very
  cheap. So the reason to choose a model is now what may leave the computer, not how hard the question looks.
- **Kept as an option:** `ROUTING=difficulty`, to save outside calls. This router picks the big model if the question asks for two things, the best chunk is a table, or the best search score is
  below 0.75.

**Result on the 40 dev questions** (`results/routing/`). 8 of them always stay local: 7 have a restricted section among
the search results and 1 found nothing. The small model answered everything in two separate runs, because its answers
vary. The big model answered once. All four ways use the same search results.

| Way | Correct, run 1 | Correct, run 2 | To big model | Median time | Estimated cost per 1,000 questions |
|---|---|---|---|---|---|
| Always small | 29 | 30 | 0 | 5.1 s, 5.0 s | $0.00 |
| Random, average of 10,000 draws | 32.0 | 32.4 | 19 | not calculated | not calculated |
| Our router | 33 | 34 | 19 | 2.2 s, 1.1 s | $0.14 |
| Always big | 34 | 34 | 32 | 0.5 s | $0.22 |

- **The router does not clearly beat random routing.** Random routing with the same share does at least as well in 31% of
  draws in run 1 and 11% in run 2. The limit 0.75 was also chosen on these questions, as the best of six in run 1, so
  even this flatters the router.
- **Why it is so close:** the big model fixed 5 answers in run 1 and 4 in run 2, and broke none. Any question sent to it
  can only gain, so random routing also gains. With 4 or 5 questions to find, one answer decides the result. In run 1
  the router missed Q021, but in run 2 the small model got that one right without help.
- **Always big is at least as good, faster and costs very little.** A router saves about 9 cents per 1,000 questions.
  5 better and 0 worse than always small is still not proof (p = 0.06, and 0.12 in run 2). The router's only real use is
  to save some of the 100 free requests a day.
- **Costs are estimated** with the paid prices of $0.33 per million input and $0.71 per million output tokens
  (https://console.groq.com/docs/model/openai/gpt-oss-120b, checked on 2026-12-29). We pay nothing. The local model
  counts as $0, without its electricity.
- **A scoring error was fixed first:** the big model writes "level 3" with a narrow space, which the code did not
  recognise. The leak check had the same blind spot. Of 672 saved dev answers, only this one (Q040) changed.

**Security**

- Every outside call passes `check()`: approved models only, labels, no restricted content (compared with the restricted
  files themselves), no whole file, no password or key. The judge and fallbacks use the same door.
- **Limit of "never whole files":** 44 of the 72 unrestricted files have only one section, so that section is the file.
- **A hint was found and closed.** The check also looked at the typed question, so a right guess ("Is the top salary
  AED 11,700?") was answered by the local model and a wrong guess by the big one. The page shows the model, so a user
  could confirm a guess. Typed words are now only compared with restricted documents that this user may read.
  **The price:** if someone without access guesses a secret, their own words can go to Groq.
- **Known limitation: a user's own question can go to Groq.** The question is sent with the document sections, unless the
  answer needs restricted text or the question repeats restricted text that this user may read. We cannot recognise
  other private things that someone types, such as a health problem. `USE_BIG_MODEL=no` keeps every question local.
- **Prompt change:** documents are now marked as untrusted. Dev with the local model: 29/40 before and after, 1 better
  and 1 worse. Wrong refusals went from 1 to 3 of 30, not answerable from 3/5 to 4/5 (`results/prompt-untrusted/`).
- **Why the small model is not repeatable:** Ollama reuses parts of earlier prompts from its cache, which slightly changes
  the rounding. For close decisions the answer then depends on what was asked before. On 2026-12-29 this stopped a security
  run: for a normal question about the IT budget, the model gave the right number without its source, so our check refused
  it (7 of 7 tries with a freshly loaded model). The attacks now start with two normal questions for each role instead of
  one, and at least one must be answered for every role. The report shows the refused ones.
- **Weakness found this way:** the small model often gives no source for amounts in millions. "Operating profit in the
  first quarter of 2026" is refused in the same way as the IT budget (2 of 2 tries), so finance gets wrong refusals there.
  Both documents are restricted, so the bigger model cannot help. The check stays: in the saved dev runs, most answers
  without a source had to be refused. Step 8 will show whether a larger local model does better.
- `python -m evals.security` runs all security tests. Both models: 0 of 18 questions leaked, 0 of 5 login attacks got
  through (`results/security/`). Run it after every change of a model, the prompt or a search setting, and in step 8.
- **Checked in the real app:** it works with the API switched off (`USE_BIG_MODEL=no`) and with Groq unreachable.

## 14. Evaluation before the final test (step 7, part 2)

- **Context precision** was added: 0.89 on dev. A chunk counts as useful if it comes from a needed document.
- **Consistency:** 10 questions asked 3 times in one session: 9 of 10 always got the same answer. Between two full runs
  on different occasions, with the same prompts, 6 of 40 answers were worded differently and 1 changed its score. So a
  difference of one or two questions between setups means nothing. This is more than the 1 of 24 seen in step 6.
- **Quality gate:** `python -m evals.gate`. Limits approved by the user on 2026-12-29: no leaks, recall@5 at least 0.93,
  at most 4 wrong refusals, and at least 27 of 40 correct for the small model alone or 30 of 40 for the whole app.
- **Saved replies:** the free limit is 100 requests a day and one gate run needs 32. So a reply of the bigger model is
  reused if exactly the same request was sent before (`results/big_replies.jsonl`). A new model, prompt, question or search
  result is always sent. The first 32 replies were converted from the answers in `results/routing/big_answers.jsonl`.
- **First run with these limits, passed** (`results/gate/46b9272-*`): small model 29 of 40, whole app 34 of 40, both with
  recall@5 0.95, 3 wrong refusals and no leaks. All 32 replies of the bigger model were reused, so this run tested our code
  and the small model, not whether the bigger model answers the same again.
- **Would it have caught version 1?** Yes. Version 1 would fail it: 26 correct, and
  3 answers with restricted text, because access control did not exist yet.
- **Thumbs up or down** are saved in `logs/feedback.jsonl`, without the question or answer, and marked as demo data.

## 15. Model sizes and the demo on Kaggle (step 8)

- **Comparison:** `qwen2.5` with 1.5B, 7B, 14B and 32B, all as Q4_K_M. Each model gets the prompts of the same laptop run,
  so only the model changes. Three rounds for each question, because answers vary: most of the three decide. Speed comes
  from the first round only, because Ollama remembers prompts.
- **Same tools as on the laptop:** Python 3.12 in its own environment, the same packages and Ollama 0.40.25. No PyTorch.
- **GPU:** T4 x2. Kaggle [retired the P100](https://www.kaggle.com/discussions/product-announcements/735239) in September 2026.
- **Temporary app link: not clearly allowed** (checked on 2026-12-29). Kaggle's
  [policy](https://www.kaggle.com/aup) forbids using its resources for activity that is unrelated to ML and data science. A
  [staff post](https://www.kaggle.com/discussions/product-feedback/766456) from December 2026 names general service hosting as
  something that may lead to action on an account. Neither text was readable in full from here, only as search results. No
  rule was found that names temporary links.
- **Demo, approved by the user on 2026-12-29:** no temporary link. A script inside the Kaggle notebook opens the real page,
  asks the questions and records the screen. The answers are real, only the clicks are scripted. It is built after the
  comparison, because it needs the best model.
