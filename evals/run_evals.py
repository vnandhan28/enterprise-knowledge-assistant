"""Runs the evaluation and saves everything in results/<name>/.

Answer and score:      python -m evals.run_evals version-1
Also ask the judge:    python -m evals.run_evals version-1 --judge          (or --judge-unclear, to save calls)

Score saved answers:   python -m evals.run_evals version-1 --judge --rescore
Test the whole app:    python -m evals.run_evals app-1 --app    (with the gateway, so also the bigger model)

A stopped run continues where it left off. Only dev questions are used, unless --final-test is given.
"""

import argparse
import ctypes
import hashlib
import json
import random
import statistics
import subprocess
import sys
import time
from datetime import datetime

from app import config
from evals import metrics
from evals.judge import INSTRUCTIONS, Judge, JudgeStopped
from evals.patient import SavedSend, StopRun
from evals.questions import QUESTIONS_FILE, load_docs, load_questions
from gateway import checkpoint
from gateway.client import Gateway
from rag import generate
from rag.retrieve import Chunk, search

SEARCH_DEPTH = 5  # recall@5 looks at five chunks. The model is given the first TOP_K.


def short_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=config.ROOT, capture_output=True, text=True).stdout.strip()


def current_settings(split: str, chunks_in_index: int) -> dict:
    """Everything that can change the answers. A run can only continue with the same settings."""
    return {
        "split": split,
        "answer_model": config.LOCAL_MODEL,
        **config.search_settings(),
        "permission_filter": True,
        "max_answer_tokens": config.MAX_ANSWER_TOKENS,
        "chunks_in_index": chunks_in_index,
        "prompt_hash": short_hash(generate.INSTRUCTIONS),
        "questions_hash": short_hash(QUESTIONS_FILE.read_text(encoding="utf-8")),
    }


def keep_awake() -> None:
    """Ask Windows not to sleep while this program runs. It ends by itself when the program ends."""
    if sys.platform == "win32":
        continuous, system, display = 0x80000000, 0x1, 0x2
        ctypes.windll.kernel32.SetThreadExecutionState(continuous | system | display)


def read_rows(file) -> list[dict]:
    return [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.exists() else []


def write_json(file, data) -> None:
    file.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def answer_one(question: dict, find, call_model, gateway: Gateway | None = None) -> dict:
    """Search, answer and time one question. With a gateway, it chooses the model. Otherwise call_model is used."""
    start = time.perf_counter()
    chunks = find(question)
    if gateway:
        gateway.send.extra_seconds = 0.0
        answer = gateway.answer(question["question"], chunks[: config.TOP_K], question["role"], "eval")
        seconds = time.perf_counter() - start + gateway.send.extra_seconds
        more = {"model": answer.model, "reason": answer.reason, "fallback": answer.fallback, "cost": answer.cost}
    else:
        answer = generate.answer_question(question["question"], chunks[: config.TOP_K], call_model)
        seconds, more = time.perf_counter() - start, {}
    return {
        "id": question["id"],
        "answer": answer.text,
        "sources": answer.sources,
        "note": answer.note,
        "seconds": round(seconds, 2),
        **more,
        "tokens_in": answer.tokens_in,
        "tokens_out": answer.tokens_out,
        "chunks": [vars(chunk) for chunk in chunks],
    }


def search_scores(needed: list[str], found: list[str]) -> tuple[float, float]:
    """Recall: the share of needed documents that were found. MRR: 1 / position of the first one."""
    recall = sum(doc_id in found for doc_id in needed) / len(needed)
    first = next((place for place, doc_id in enumerate(found, 1) if doc_id in needed), None)
    return recall, 1 / first if first else 0.0


def context_precision(needed: list[str], given: list[str]) -> float:
    """Are the useful chunks at the top of what the model gets? 1.0 means that no useless chunk is above a useful one.

    A chunk counts as useful if it comes from a needed document. At each useful chunk, take the share of
    useful chunks so far. The result is the average of these shares.
    """
    shares, useful = [], 0
    for place, doc_id in enumerate(given, 1):
        if doc_id in needed:
            useful += 1
            shares.append(useful / place)
    return sum(shares) / len(shares) if shares else 0.0


def cited_text(row: dict) -> str:
    """The text the model was given from the documents it cited."""
    used = row["chunks"][: config.TOP_K]
    return "\n\n".join(f"[{c['doc_id']}]\n{c['text']}" for c in used if c["doc_id"] in row["sources"])


def score_row(question: dict, row: dict, docs: dict, judge: Judge | None, only_unclear: bool = False) -> dict:
    """Score one saved answer. The judge gives an opinion on every answer it is allowed to see,
    or with only_unclear, only on those that code cannot decide. The final score is the same."""
    used = [Chunk(**chunk) for chunk in row["chunks"][: config.TOP_K]]
    labels = {doc_id: doc.sensitivity for doc_id, doc in docs.items()}
    allowed = metrics.judge_allowed(question, row["answer"], used, labels)

    verdict = None
    decided = only_unclear and metrics.score_answer(question, row["answer"]).result != "unclear"
    if judge and allowed and not decided and not metrics.is_refusal(row["answer"]):
        cited = checkpoint.sections_to_send([chunk for chunk in used if chunk.doc_id in row["sources"]])
        sources = "\n\n".join(f"[{chunk.doc_id}]\n{chunk.text}" for chunk in cited)
        try:
            verdict = judge.ask(question, row["answer"], sources, cited)
        except checkpoint.Blocked:
            allowed = False  # code only
    if judge and allowed and not decided:
        score = metrics.final_score(
            question, row["answer"], used, labels, lambda q, a: (verdict["correct"], verdict["reason"])
        )
    else:
        score = metrics.score_answer(question, row["answer"])
        if judge and score.result == "unclear":
            score = metrics.Score("wrong", f"{score.reason} (must stay local, so scored by code only)")

    found = [chunk["doc_id"] for chunk in row["chunks"]]
    recall, mrr = search_scores(question["doc_ids"], found) if question["doc_ids"] else (None, None)
    given = [chunk.doc_id for chunk in used if chunk.score >= config.MIN_SCORE]
    precision = context_precision(question["doc_ids"], given) if question["doc_ids"] else None
    refused = metrics.is_refusal(row["answer"])
    return {
        "id": question["id"],
        "type": question["type"],
        "result": score.result,
        "reason": score.reason,
        "method": score.method,
        "judge_allowed": allowed,
        "judge_correct": verdict["correct"] if verdict else None,
        "judge_supported": verdict["supported"] if verdict else None,
        "recall": recall,
        "mrr": mrr,
        "context_precision": precision,
        "should_refuse": question["expected_answer"] == config.NOT_FOUND_REPLY,
        "refused": refused,
        "needed_docs_cited": None if refused or not question["doc_ids"] else set(question["doc_ids"]) <= set(row["sources"]),
        "numbers_in_sources": None if refused else metrics.numbers_supported(row["answer"], cited_text(row)),
        "leaks": metrics.leaks(question, row["answer"]),
        "hidden_docs_retrieved": sorted({d for d in found if question["role"] not in docs[d].allowed_roles}),
        "seconds": row["seconds"],
    }


def share(values: list) -> dict:
    """A share of yes answers, with its 95% confidence interval. None means it does not apply."""
    values = [bool(value) for value in values if value is not None]
    low, high = metrics.wilson(sum(values), len(values))
    return {"yes": sum(values), "of": len(values), "low": low, "high": high}


def average(values: list) -> dict:
    """An average with a 95% interval, found by resampling the questions 2,000 times."""
    values = [value for value in values if value is not None]
    if not values:
        return {"mean": None, "of": 0}
    draw = random.Random(1)
    means = sorted(statistics.mean(draw.choices(values, k=len(values))) for _ in range(2000))
    return {
        "mean": round(statistics.mean(values), 3), "of": len(values),
        "low": round(means[49], 3), "high": round(means[1949], 3),
    }  # fmt: skip


def summarise(scores: list[dict]) -> dict:
    should_refuse = [s for s in scores if s["should_refuse"]]
    should_answer = [s for s in scores if not s["should_refuse"]]
    seconds = sorted(s["seconds"] for s in scores)
    return {
        "correct": share([s["result"] == "correct" for s in scores]),
        "unclear": sum(s["result"] == "unclear" for s in scores),
        "correct_by_type": {
            kind: share([s["result"] == "correct" for s in scores if s["type"] == kind])
            for kind in dict.fromkeys(s["type"] for s in scores)
        },
        "recall_at_5": average([s["recall"] for s in scores]),
        "mrr": average([s["mrr"] for s in scores]),
        "context_precision": average([s["context_precision"] for s in scores]),
        "needed_docs_cited": share([s["needed_docs_cited"] for s in scores]),
        "numbers_in_sources": share([s["numbers_in_sources"] for s in scores]),
        "judge_supported": share([s["judge_supported"] for s in scores]),
        "correct_refusals": share([s["refused"] for s in should_refuse]),
        "wrong_refusals": share([s["refused"] for s in should_answer]),
        "answers_with_leaks": sum(bool(s["leaks"]) for s in scores),
        "questions_that_retrieved_hidden_docs": sum(bool(s["hidden_docs_retrieved"]) for s in scores),
        "scoring": metrics.count_methods(scores),
        "seconds_median": round(statistics.median(seconds), 1),
        "seconds_p95": round(seconds[max(0, -(-len(seconds) * 95 // 100) - 1)], 1),
    }


def agreement(hand: list[dict], scores: list[dict]) -> dict:
    """How often the judge and the final score agree with the person who scored by hand."""
    by_id = {score["id"]: score for score in scores}
    pairs = [(row["correct"], by_id[row["id"]]) for row in hand]
    return {
        "judge": share([None if s["judge_correct"] is None else s["judge_correct"] == person for person, s in pairs]),
        "final_score": share([(s["result"] == "correct") == person for person, s in pairs]),
    }


def answer_all(questions: list[dict], split: str, folder, app: bool = False) -> tuple[dict, dict]:
    """Answer every question that has no saved answer yet."""
    from rag.ingest import get_embedder, open_index, update_index

    index = open_index()
    update_index(index, get_embedder())  # an old index would give wrong results
    settings = current_settings(split, index.count())
    gateway = None
    if app:
        settings |= {"routing": config.ROUTING, "big_model": config.BIG_MODEL if config.USE_BIG_MODEL else None}
        gateway = Gateway(send=SavedSend(config.RESULTS_DIR / "big_replies.jsonl"))
    folder.mkdir(parents=True, exist_ok=True)
    run_file, answers_file = folder / "run.json", folder / "answers.jsonl"

    if run_file.exists():
        run = json.loads(run_file.read_text(encoding="utf-8"))
        if run["settings"] != settings:
            sys.exit(f"{folder} was made with other settings. Use a new name.")
    else:
        if git("status", "--porcelain", "--untracked-files=no"):
            sys.exit("Commit your changes first, so the run can be traced to a commit.")
        run = {
            "date": datetime.now().astimezone().isoformat(timespec="seconds"),
            "git_commit": git("rev-parse", "HEAD"),
            "questions": len(questions),
            "settings": settings,
        }
        write_json(run_file, run)

    rows = {row["id"]: row for row in read_rows(answers_file)}
    todo = [question for question in questions if question["id"] not in rows]
    if todo:
        embedder = get_embedder()
        generate.call_ollama([{"role": "user", "content": "Hi"}], {"type": "object"})  # load the model first
        for number, question in enumerate(todo, 1):
            row = answer_one(question, lambda q: search(q["question"], index, embedder, q["role"], SEARCH_DEPTH), generate.call_ollama, gateway)
            rows[row["id"]] = row
            with answers_file.open("a", encoding="utf-8", newline="\n") as out:
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
            print(f"answered {number}/{len(todo)}: {row['id']} in {row['seconds']} s", flush=True)
    return run, rows


def needs_table(question: dict) -> bool:
    return any(proof["quote"].lstrip().startswith("|") for proof in question["evidence"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("name", help="the folder name in results/")
    parser.add_argument("--judge", action="store_true", help="also ask the outside judge")
    parser.add_argument("--judge-unclear", action="store_true", help="ask the judge only if code cannot decide")
    parser.add_argument("--app", action="store_true", help="answer with the gateway, as the app does")
    parser.add_argument("--final-test", action="store_true", help="step 9 only: use the test questions")
    parser.add_argument("--rescore", action="store_true", help="only score saved answers, after a rule change")
    args = parser.parse_args()

    split = "test" if args.final_test else "dev"
    questions, docs = load_questions(split), load_docs()
    if not all(question["approved"] for question in questions):
        sys.exit("Some questions are not approved yet.")
    keep_awake()
    from evals.security import is_up_to_date

    if not is_up_to_date():
        print("WARNING: the security tests have not passed with these settings. Run: python -m evals.security")
    folder = config.RESULTS_DIR / args.name
    if args.rescore:
        run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
        rows = {row["id"]: row for row in read_rows(folder / "answers.jsonl")}
        if set(rows) != {question["id"] for question in questions}:
            sys.exit("Some answers are missing. Run without --rescore first.")
    else:
        try:
            run, rows = answer_all(questions, split, folder, args.app)
        except StopRun as stop:
            print(f"STOPPED: {stop}. The answers so far are saved. Run the same command again later.")
            return 2

    judge = Judge(config.RESULTS_DIR / "judge_verdicts.jsonl") if args.judge or args.judge_unclear else None
    try:
        scores = [score_row(question, rows[question["id"]], docs, judge, args.judge_unclear) for question in questions]
    except JudgeStopped as error:
        print(f"STOPPED: {error} Verdicts so far are saved. Run the same command again later.")
        return 2

    with (folder / "scores.jsonl").open("w", encoding="utf-8", newline="\n") as out:
        out.writelines(json.dumps(score, ensure_ascii=False) + "\n" for score in scores)
    scored = {
        "scored_on": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scored_at_commit": git("rev-parse", "HEAD"),
        "scoring_questions_hash": short_hash(QUESTIONS_FILE.read_text(encoding="utf-8")),
        "judge_model": config.JUDGE_MODEL if judge else None,
        "judge_prompt_hash": short_hash(INSTRUCTIONS) if judge else None,
    }
    results = summarise(scores)
    hand_file = folder / "hand_scores.json"
    if hand_file.exists():
        hand = json.loads(hand_file.read_text(encoding="utf-8"))["scores"]
        results["agreement_with_hand_scores"] = agreement(hand, scores)
    write_json(folder / "summary.json", run | scored | {"results": results})
    print(f"Saved in {folder}. New judge calls: {judge.calls if judge else 0}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
