"""Compares search setups on the dev questions. Each one changes one thing compared with the baseline,
except the last ones, which combine the best changes.

Run every setup:          python -m evals.compare_search
Run some of them:         python -m evals.compare_search keyword hybrid
Only rebuild the table:   python -m evals.compare_search --report
Ask the judge (best two): python -m evals.run_evals search/<name> --rescore --judge

The saved step 5 runs were made before the permission filter existed (commit bcbaeb2 or earlier). A new
run uses the filter, so do not mix the two. Scoring is plain code only. If two setups give the model exactly the same prompt, its saved reply and
time are used again. This saves time and keeps chance differences out of the table. The model is not perfectly
repeatable: its reply can depend a little on what it was asked before, even with temperature 0.
"""

import json
import sys
import time
from datetime import datetime

from app import config
from evals.compare_models import MemoryWatch, exact_p, unload_all
from evals.questions import load_docs, load_questions
from evals.run_evals import (
    SEARCH_DEPTH, current_settings, git, keep_awake, needs_table, read_rows, score_row, share, short_hash,
    summarise, write_json,
)  # fmt: skip
from rag import generate
from rag.ingest import get_embedder, open_index, update_index
from rag.retrieve import get_reranker, search

FOLDER = config.RESULTS_DIR / "search"
BASELINE = "baseline"
# The settings of version 1. Written out here, so the baseline stays the same if config changes later.
DEFAULTS = {
    "CHUNK_SIZE": 1000,
    "JOIN_SECTIONS": False,
    "TABLE_SENTENCES": False,
    "SEARCH_MODE": "vector",
    "RERANK": False,
    "CURRENT_ONLY": False,
    "MIN_SCORE": 0.55,
}
SETUPS = {
    BASELINE: {},
    "chunks-300": {"CHUNK_SIZE": 300},
    "chunks-500": {"CHUNK_SIZE": 500},
    "whole-documents": {"JOIN_SECTIONS": True},
    "keyword": {"SEARCH_MODE": "keyword"},
    "hybrid": {"SEARCH_MODE": "hybrid"},
    "reranker": {"RERANK": True},
    "cut-off-0.60": {"MIN_SCORE": 0.60},
    "cut-off-0.65": {"MIN_SCORE": 0.65},
    "table-sentences": {"TABLE_SENTENCES": True},
    "current-policies": {"CURRENT_ONLY": True},
    # The best changes together, because gains may not add up.
    "current+tables": {"CURRENT_ONLY": True, "TABLE_SENTENCES": True},
    "current+tables+reranker": {"CURRENT_ONLY": True, "TABLE_SENTENCES": True, "RERANK": True},
}
NOTE = """# Search setups on the 40 dev questions

- Scored with plain code only. "Not decided" answers count as not correct here.
- The 4 "not permitted" questions can only be answered correctly by luck until step 6 adds the permission filter, so
  one column leaves them out.
- "Better / worse" counts the questions that changed compared with the baseline. A p of 0.05 or more means that the
  difference is too small to trust.
- **The best setup could be partly luck.** {setups} setups were tried on only 40 questions, so one of them is likely
  to look good by chance. Close results are not a reason to choose the more complicated setup."""


def use_setup(name: str) -> None:
    """Set the search settings for one setup. Everything it does not mention is as in version 1."""
    for setting, value in (DEFAULTS | SETUPS[name]).items():
        setattr(config, setting, value)


class SavedReplies:
    """Calls the model once for each different prompt, and remembers the reply and its time."""

    def __init__(self, file, call=generate.call_ollama):
        self.file, self.call = file, call
        self.saved = {row["prompt"]: row for row in read_rows(file)}
        self.seconds_saved = 0.0  # what the last call would have taken, if its reply was reused

    def __call__(self, messages: list[dict], schema: dict) -> generate.ModelReply:
        key = short_hash(json.dumps([config.LOCAL_MODEL, config.MAX_ANSWER_TOKENS, messages, schema]))
        self.seconds_saved = 0.0
        if key in self.saved:
            row = self.saved[key]
            self.seconds_saved = row["seconds"]
            return generate.ModelReply(**row["reply"])
        start = time.perf_counter()
        reply = self.call(messages, schema)
        row = {"prompt": key, "seconds": round(time.perf_counter() - start, 2), "reply": vars(reply)}
        self.saved[key] = row
        with self.file.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        return reply


def answer_one(question: dict, index, embedder, model: SavedReplies) -> dict:
    start = time.perf_counter()
    chunks = search(question["question"], index, embedder, question["role"], SEARCH_DEPTH)
    search_seconds = time.perf_counter() - start
    model.seconds_saved = 0.0
    answer = generate.answer_question(question["question"], chunks[: config.TOP_K], model)
    return {
        "id": question["id"],
        "answer": answer.text,
        "sources": answer.sources,
        "note": answer.note,
        "seconds": round(time.perf_counter() - start + model.seconds_saved, 2),
        "search_seconds": round(search_seconds, 3),
        "reply_reused": model.seconds_saved > 0,
        "tokens_in": answer.tokens_in,
        "tokens_out": answer.tokens_out,
        "chunks": [vars(chunk) for chunk in chunks],
    }


def run_setup(name: str, questions: list[dict], docs: dict, embedder, model: SavedReplies) -> None:
    use_setup(name)
    splitting = f"{config.CHUNK_SIZE}-{config.JOIN_SECTIONS}-{config.TABLE_SENTENCES}"
    index = open_index(config.STORAGE_DIR / "search-tests" / splitting)
    update_index(index, embedder)
    search("Hello", index, embedder, "hr")  # load everything before timing
    if config.RERANK:
        get_reranker()

    watch = MemoryWatch()
    watch.start()
    free_before, rows = watch.lowest, []
    for question in questions:
        rows.append(answer_one(question, index, embedder, model))
        if watch.too_low():
            sys.exit(f"STOPPED in {name}: free memory was too low.")
    watch.stopped = True

    folder = FOLDER / name
    folder.mkdir(parents=True, exist_ok=True)
    run = {
        "date": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "HEAD"),
        "questions": len(questions),
        "settings": current_settings("dev", index.count()),
        "free_before_gb": round(free_before, 2),
        "lowest_free_gb": round(watch.lowest, 2),
    }
    scores = [score_row(question, row, docs, None) for question, row in zip(questions, rows)]
    write_json(folder / "run.json", run)
    for file, lines in (("answers.jsonl", rows), ("scores.jsonl", scores)):
        text = "".join(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
        (folder / file).write_text(text, encoding="utf-8", newline="\n")
    results = summarise(scores)
    write_json(folder / "summary.json", run | {"judge_model": None, "results": results})
    print(f"{name}: {results['correct']['yes']}/40, median {results['seconds_median']} s", flush=True)


def report() -> str:
    """One table for all setups. Scores are worked out again here, with code only."""
    questions, docs = load_questions("dev"), load_docs()
    tables = {q["id"] for q in questions if needs_table(q)}

    def load(name):
        rows = {row["id"]: row for row in read_rows(FOLDER / name / "answers.jsonl")}
        return [score_row(q, rows[q["id"]], docs, None) for q in questions], rows

    by_type = []
    base = [s["result"] == "correct" for s in load(BASELINE)[0]]
    lines = [
        "| Setup | recall@5 | MRR | Correct | 95% interval | Without 'not permitted' | Not decided | Table questions | Old vs new | Wrong refusals "
        "| Correct refusals | Median time | p95 | Median search time | Better / worse | p |",
        "|" + "---|" * 16,
    ]
    for name in SETUPS:
        if not (FOLDER / name / "answers.jsonl").exists():
            continue
        scores, rows = load(name)
        s = summarise(scores)
        right = [score["result"] == "correct" for score in scores]
        better = sum(new and not old for new, old in zip(right, base))
        worse = sum(old and not new for new, old in zip(right, base))
        table = share([r for r, score in zip(right, scores) if score["id"] in tables])
        versions = s["correct_by_type"]["versions"]
        by_type.append(
            f"| {name} | " + " | ".join(f"{t['yes']}/{t['of']}" for t in s["correct_by_type"].values()) + " |"
        )
        search_times = sorted(row["search_seconds"] for row in rows.values())
        lines.append(
            f"| {name} | {s['recall_at_5']['mean']:.2f} | {s['mrr']['mean']:.2f} "
            f"| {s['correct']['yes']}/{s['correct']['of']} | {s['correct']['low']:.0%} to {s['correct']['high']:.0%} "
            f"| {sum(r for r, score in zip(right, scores) if score['type'] != 'not_permitted')}/36 "
            f"| {s['unclear']} | {table['yes']}/{table['of']} "
            f"| {versions['yes']}/{versions['of']} "
            f"| {s['wrong_refusals']['yes']}/{s['wrong_refusals']['of']} "
            f"| {s['correct_refusals']['yes']}/{s['correct_refusals']['of']} "
            f"| {s['seconds_median']} s | {s['seconds_p95']} s | {search_times[len(search_times) // 2]:.2f} s "
            f"| {better} / {worse} | {exact_p(better, worse):.2f} |"
        )
    kinds = list(dict.fromkeys(question["type"].replace("_", " ") for question in questions))
    header = ["", "Correct by question type:", "", f"| Setup | {' | '.join(kinds)} |", "|" + "---|" * (len(kinds) + 1)]
    return "\n".join([NOTE.format(setups=len(by_type)), "", *lines, *header, *by_type]) + "\n"


def main() -> None:
    names = [name for name in sys.argv[1:] if name != "--report"]
    if unknown := set(names) - set(SETUPS):
        sys.exit(f"Unknown setup: {', '.join(unknown)}. Choose from: {', '.join(SETUPS)}")
    if "--report" not in sys.argv:
        if git("status", "--porcelain", "--untracked-files=no"):
            sys.exit("Commit your changes first, so the run can be traced to a commit.")
        keep_awake()
        FOLDER.mkdir(parents=True, exist_ok=True)
        questions, docs, embedder = load_questions("dev"), load_docs(), get_embedder()
        unload_all()
        model = SavedReplies(FOLDER / "replies.jsonl")
        generate.call_ollama([{"role": "user", "content": "Hi"}], {"type": "object"})  # load the model first
        for name in names or SETUPS:
            run_setup(name, questions, docs, embedder, model)
        unload_all()
    text = report()
    (FOLDER / "report.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)


if __name__ == "__main__":
    main()
