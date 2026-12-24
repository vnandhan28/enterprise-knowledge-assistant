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
