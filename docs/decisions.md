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
