# Enterprise Knowledge Assistant

A prototype assistant that answers employees' questions from company documents, shows its sources, and
only uses documents the employee's role may read. The company and all its documents are fictional.

**Status:** in progress. You can log in and ask questions. Each role only gets answers from documents it may read
([security tests](results/security)).

It is being built to show four things: RAG (finding relevant documents and answering from them),
evaluation, access control, and cost-aware model routing.

## Setup (Windows PowerShell)

Needs Python 3.12, Git and [Ollama](https://ollama.com).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env      # then open .env and choose a password for each demo user
ollama pull qwen2.5:1.5b
```

## Run

```powershell
.\start.ps1
```

Open http://127.0.0.1:7860 and log in as `hr`, `it`, `support` or `finance`. The first question is slow
because the models have to load.

**The login is a demo, not production security.** Passwords are plain text in `.env`, sessions are kept in
memory, and there is no limit on wrong attempts. The server does decide the role from the login.

**Your question can leave the computer.** Answers that need restricted documents always come from the local model. For
everything else, your question and the matching document sections go to Groq, which runs the bigger model. Do not type
private things. To keep every question on this computer, set `USE_BIG_MODEL=no` in `.env`.

Other commands:

```powershell
.\.venv\Scripts\python.exe -m rag.generate hr "How many days of annual leave do I get?"   # ask without the page
.\.venv\Scripts\python.exe -m rag.documents   # check the documents
.\.venv\Scripts\python.exe -m pytest          # run the tests
```

## License

MIT
