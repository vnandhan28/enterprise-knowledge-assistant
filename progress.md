# Progress (session handover)

**Current step:** 2, basic RAG. **Next action:** build `rag/ingest.py`, `retrieve.py`, `generate.py`.

## Done
- 0 Setup: folders, config, pinned packages, Ollama in `D:\Ollama`, `qwen2.5:1.5b`
- 1 Documents: 81 files in `data/docs/`, checker `python -m rag.documents`, tests

## Key decisions (details in `docs/decisions.md`)
- Company name: Marsevane Logistics. Roles: hr, it, support, finance.
- Old and new policy versions are separate files with their own doc_id.
- Attack text is hidden in IT-011 as an HTML comment.

## Latest results
- Informal model check: 20-27 tokens/s, 13 s for a 1,541-token prompt (answer was wrong)

## Known problems
- Only about 0.5 GB RAM is free with Chrome open. Never load two models.
- Step 1 "Done when" also asks the user to read 10 documents. Not confirmed yet.
- No GitHub remote. Ask before any push.

## Session habits
- End background tasks with `~/.claude/hooks/notify.ps1`, and notify at stop points.
