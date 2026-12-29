"""Asks 10 dev questions 3 times each and reports how often the answers agree.

Run:  python -m evals.consistency

It asks the way the app does, with the router, but without the cache. All questions are asked once before the next
round starts, so the local model cannot just repeat what it still has in memory. No judge is used.
"""

import json
import random
import sys
from datetime import datetime

from app import config
from evals import metrics
from evals.patient import PatientSend, StopRun
from evals.questions import load_questions
from evals.run_evals import git, keep_awake, read_rows, share, short_hash, write_json
from gateway.client import Gateway
from rag import generate

FOLDER = config.RESULTS_DIR / "consistency"
QUESTIONS, ROUNDS = 10, 3


def pick(questions: list[dict]) -> list[dict]:
    """One question of every type, then others at random. Always the same ones."""
    order = random.Random(1).sample(questions, len(questions))
    first = list({question["type"]: question for question in reversed(order)}.values())
    return sorted((first + [q for q in order if q not in first])[:QUESTIONS], key=lambda q: q["id"])


def compare(question: dict, rows: list[dict]) -> dict:
    """Do the answers to one question agree? From strict to loose."""
    def same(value) -> bool:
        return len({value(row) for row in rows}) == 1

    return {
        "id": question["id"], "type": question["type"], "models": sorted({row["model"] or "none" for row in rows}),
        "same_words": same(lambda row: metrics.normalise(row["answer"])),
        "same_facts": same(  # all refuse or all answer, with the same numbers and the same sources
            lambda row: (
                metrics.is_refusal(row["answer"]), frozenset(generate.numbers_in(row["answer"])), frozenset(row["sources"]),
            )
        ),
        "same_score": same(lambda row: metrics.score_answer(question, row["answer"]).result),
        "answers": sorted({row["answer"] for row in rows}),
    }  # fmt: skip


def main() -> int:
    from rag import ingest, retrieve

    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("Commit your changes first, so the run can be traced to a commit.")
    keep_awake()
    index, embedder = ingest.open_index(), ingest.get_embedder()
    ingest.update_index(index, embedder)
    FOLDER.mkdir(exist_ok=True)
    settings = config.search_settings() | {
        "local_model": config.LOCAL_MODEL, "big_model": config.BIG_MODEL, "routing": config.ROUTING,
        "router_sure_score": config.ROUTER_SURE_SCORE, "prompt_hash": short_hash(generate.INSTRUCTIONS),
    }  # fmt: skip
    key, file = short_hash(json.dumps(settings)), FOLDER / "answers.jsonl"
    questions, send = pick(load_questions("dev")), PatientSend()
    rows = [row for row in read_rows(file) if row["settings_hash"] == key]
    done = {(row["id"], row["round"]) for row in rows}
    for round_number in range(1, ROUNDS + 1):
        for question in questions:
            if (question["id"], round_number) in done:
                continue
            chunks = retrieve.search(question["question"], index, embedder, question["role"])
            try:  # a new gateway has an empty cache
                answer = Gateway(send=send).answer(question["question"], chunks, question["role"], ingest.index_version(index))
            except StopRun as stop:
                print(f"STOPPED: {stop}. The answers so far are saved. Run the same command again later.")
                return 2
            row = {
                "id": question["id"], "round": round_number, "answer": answer.text, "sources": answer.sources,
                "model": answer.model, "reason": answer.reason, "fallback": answer.fallback, "settings_hash": key,
            }  # fmt: skip
            rows.append(row)
            with file.open("a", encoding="utf-8", newline="\n") as out:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"round {round_number}: {question['id']} {answer.model}", flush=True)

    results = [compare(question, [row for row in rows if row["id"] == question["id"]]) for question in questions]
    summary = {
        "date": datetime.now().astimezone().isoformat(timespec="seconds"), "git_commit": git("rev-parse", "HEAD"),
        "questions": len(questions), "rounds": ROUNDS, "settings": settings,
        "all_three_agree": {
            name: share([result[name] for result in results]) for name in ("same_words", "same_facts", "same_score")
        },
        "per_question": results,
    }  # fmt: skip
    write_json(FOLDER / "summary.json", summary)
    print(json.dumps(summary["all_three_agree"], indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
