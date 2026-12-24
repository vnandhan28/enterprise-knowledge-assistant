# Enterprise Knowledge Assistant

A prototype assistant that answers employees' questions from company documents, shows its sources, and
only uses documents the employee's role may read. The company and all its documents are fictional.

**Status:** setup only. No search or answers yet.

It is being built to show four things: RAG (finding relevant documents and answering from them),
evaluation, access control, and cost-aware model routing.

## Setup (Windows PowerShell)

Needs Python 3.12, Git and [Ollama](https://ollama.com).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen2.5:1.5b
.\.venv\Scripts\python.exe -m pytest
```

## License

MIT
