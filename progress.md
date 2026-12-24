# Progress (session handover)

**Now:** step 0 done. **Next:** step 1, company documents (prompt in `PROMPTS.md`).

## Machine
- Windows 11, i5-1240P, 7.7 GB RAM, no dedicated GPU. Only 0.4-0.8 GB RAM free with Chrome and VS Code open.
- Python 3.12.10 in `.venv`, Git 2.53, Ollama 0.40.25 in `D:\Ollama` (models in `D:\Ollama\models`)

## Local model check (2026-12-24, one run each, informal, not for the README)
- `qwen2.5:1.5b`, CPU only, about 1.1-1.4 GB RAM
- Short question: 27 tokens/s, 4.1 s including load
- 1,541-token prompt: 13.1 s, of which 11.7 s was reading. **Answer was wrong** (mixed up two similar rules).

## Watch out
- Long prompts are slow: send few, short chunks.
- Close Chrome before model runs. Never load two models.
- Only direct packages are pinned.
- No GitHub remote yet. Ask before any push.

## Log
- Step 0: folders, config, 4 tests, pinned packages, Ollama and model working
