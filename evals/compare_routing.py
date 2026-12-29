"""Compares always small, always big, random routing and our router on the dev questions.

1. python -m evals.run_evals <run>                      the local model answers every question
2. python -m evals.compare_routing <run> --ask-big      the bigger model answers those that may leave
3. python -m evals.compare_routing <run> [--judge]      scores both and compares the four ways

Each model answers a question once, from the same search results. The four ways only differ in whose answer they
use, so nothing is asked twice. Questions with restricted text always use the local answer. A stopped run
continues where it left off. The result is saved in results/routing/comparison_<run>.json.
"""

import json
import random
import statistics
import sys
from datetime import datetime

from app import config
from evals import metrics
from evals.compare_models import exact_p
from evals.judge import Judge, JudgeStopped
from evals.patient import PatientSend, StopRun
from evals.questions import load_docs, load_questions
from evals.run_evals import git, keep_awake, read_rows, score_row, short_hash, write_json
from gateway import checkpoint, costs, router
from gateway.client import Gateway
from rag import generate
from rag.retrieve import Chunk

FOLDER = config.RESULTS_DIR / "routing"
DRAWS = 10_000
LIMITS = (0, 0.65, 0.70, 0.75, 0.80, 0.85)  # below this search score, the router asks the bigger model


def useful_chunks(row: dict) -> list[Chunk]:
    chunks = [Chunk(**chunk) for chunk in row["chunks"][: config.TOP_K]]
    return [chunk for chunk in chunks if chunk.score >= config.MIN_SCORE]


def may_leave(question: dict, row: dict) -> bool:
    sections = checkpoint.sections_to_send(useful_chunks(row))
    return checkpoint.is_allowed(
        generate.build_messages(question["question"], sections), sections, question["question"], question["role"]
    )


def ask_big(questions: list[dict], small: dict) -> None:
    """Get and save one answer of the bigger model for every question that may leave this machine."""
    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("Commit your changes first, so the run can be traced to a commit.")
    FOLDER.mkdir(exist_ok=True)
    file, send = FOLDER / "big_answers.jsonl", PatientSend()
    gateway = Gateway(send=send)
    prompt = short_hash(generate.INSTRUCTIONS)
    done = {row["id"] for row in read_rows(file) if row["prompt_hash"] == prompt}
    todo = [q for q in questions if q["id"] not in done and may_leave(q, small[q["id"]])]
    print(f"{len(todo)} questions for {config.BIG_MODEL}", flush=True)
    for number, question in enumerate(todo, 1):
        sections = checkpoint.sections_to_send(useful_chunks(small[question["id"]]))
        try:
            answer = generate.answer_question(
                question["question"], sections,
                lambda m, s: gateway.call_big(m, s, sections, question["question"], question["role"]),
            )
        except checkpoint.OutsideError as error:  # no valid reply: the user would get the local answer
            answer = generate.Answer(config.NOT_FOUND_REPLY, [], False, sections, config.BIG_MODEL, note=str(error))
        row = {
            "id": question["id"], "answer": answer.text, "sources": answer.sources, "note": answer.note,
            "seconds": round(send.seconds, 2), "tokens_in": answer.tokens_in, "tokens_out": answer.tokens_out,
            "model": config.BIG_MODEL, "prompt_hash": prompt, "git_commit": git("rev-parse", "HEAD"),
            "date": datetime.now().astimezone().isoformat(timespec="seconds"),
            "chunks": [vars(chunk) for chunk in sections],
        }  # fmt: skip
        with file.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{number}/{len(todo)} {question['id']} {row['seconds']} s", flush=True)


def compare(small: dict, big: dict, routed: set[str]) -> dict:
    """small and big: {id: {"correct", "seconds", "cost"}}. big only has the questions that may leave."""

    def result(chosen: set[str]) -> dict:
        rows = [big[key] if key in chosen else small[key] for key in small]
        correct = [row["correct"] for row in rows]
        low, high = metrics.wilson(sum(correct), len(correct))
        better = sum(big[key]["correct"] and not small[key]["correct"] for key in chosen)
        worse = sum(small[key]["correct"] and not big[key]["correct"] for key in chosen)
        return {
            "correct": sum(correct), "of": len(rows), "low": low, "high": high, "to_big_model": len(chosen),
            "seconds_median": round(statistics.median(row["seconds"] for row in rows), 1),
            "estimated_cost_per_1000_questions": round(sum(row["cost"] for row in rows) / len(rows) * 1000, 4),
            "better_than_small": better, "worse_than_small": worse, "p_against_small": round(exact_p(better, worse), 2),
        }  # fmt: skip

    draw, eligible = random.Random(1), sorted(big)
    tries = [set(draw.sample(eligible, len(routed))) for _ in range(DRAWS)]
    scores = sorted(sum((big if key in chosen else small)[key]["correct"] for key in small) for chosen in tries)
    ours = result(routed)
    return {
        "always_small": result(set()),
        "always_big": result(set(eligible)),
        "router": ours,
        "random": {
            "correct_average": round(statistics.mean(scores), 1), "of": len(small),
            "middle_95_percent": [scores[int(DRAWS * 0.025)], scores[int(DRAWS * 0.975)]],
            "to_big_model": len(routed), "draws": DRAWS,
            "share_of_draws_at_least_as_good_as_the_router": round(sum(s >= ours["correct"] for s in scores) / DRAWS, 3),
        },
    }  # fmt: skip


def main() -> int:
    keep_awake()
    run = sys.argv[1]
    questions, docs = load_questions("dev"), load_docs()
    small_rows = {row["id"]: row for row in read_rows(config.RESULTS_DIR / run / "answers.jsonl")}
    if "--ask-big" in sys.argv:
        try:
            ask_big(questions, small_rows)
        except StopRun as stop:
            print(f"STOPPED: {stop}. The answers so far are saved. Run the same command again later.")
            return 2
        return 0

    prompt = short_hash(generate.INSTRUCTIONS)
    big_rows = {r["id"]: r for r in read_rows(FOLDER / "big_answers.jsonl") if r["prompt_hash"] == prompt}
    eligible = {q["id"] for q in questions if may_leave(q, small_rows[q["id"]])}
    if set(big_rows) != eligible:
        sys.exit(f"{len(eligible - set(big_rows))} answers of the bigger model are missing. Run --ask-big first.")

    judge = Judge(config.RESULTS_DIR / "judge_verdicts.jsonl") if "--judge" in sys.argv else None
    scored = {"small": {}, "big": {}}
    try:
        for name, rows in (("small", small_rows), ("big", big_rows)):
            for question in questions:
                if question["id"] in rows:
                    row = rows[question["id"]]
                    score = score_row(question, row, docs, judge, only_unclear=True)
                    model = config.BIG_MODEL if name == "big" else config.LOCAL_MODEL
                    score |= {"correct": score["result"] == "correct"}
                    score["cost"] = costs.estimate(model, row["tokens_in"], row["tokens_out"])
                    scored[name][question["id"]] = score
    except JudgeStopped as stop:
        print(f"STOPPED: {stop} Verdicts so far are saved. Run the same command again later.")
        return 2

    def route(sure_score: float) -> dict:
        may_go = [q for q in questions if q["id"] in eligible]
        return {q["id"]: router.choose(q["question"], useful_chunks(small_rows[q["id"]]), sure_score) for q in may_go}

    def score_limit(sure_score: float) -> dict:
        routed = {key for key, (model, _) in route(sure_score).items() if model == "big"}
        return compare(scored["small"], scored["big"], routed)

    choices = route(config.ROUTER_SURE_SCORE)
    out_file = FOLDER / f"comparison_{run.replace('/', '_')}.json"
    limits = {limit: score_limit(limit) for limit in LIMITS}
    write_json(out_file, {
        "date": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "HEAD"),
        "questions": len(questions), "small_answers_from": run,
        "models": {"small": config.LOCAL_MODEL, "big": config.BIG_MODEL, "judge": config.JUDGE_MODEL if judge else None},
        "settings": config.search_settings() | {"prompt_hash": prompt, "router_sure_score": config.ROUTER_SURE_SCORE},
        "must_stay_local": sorted(set(small_rows) - eligible),
        "prices": {"in": config.BIG_PRICE_IN, "out": config.BIG_PRICE_OUT, "source": config.PRICE_SOURCE},
        "new_judge_calls": judge.calls if judge else 0,
        "results": score_limit(config.ROUTER_SURE_SCORE),
        "other_limits_tried": [
            {
                "sure_score": limit, "correct": r["router"]["correct"], "to_big_model": r["router"]["to_big_model"],
                "random_average": r["random"]["correct_average"], "random_at_least_as_good":
                r["random"]["share_of_draws_at_least_as_good_as_the_router"],
                "seconds_median": r["router"]["seconds_median"],
                "estimated_cost_per_1000_questions": r["router"]["estimated_cost_per_1000_questions"],
            }
            for limit, r in limits.items()
        ],
        "per_question": [
            {
                "id": q["id"], "type": q["type"], "small": scored["small"][q["id"]]["result"],
                "big": scored["big"].get(q["id"], {}).get("result", "must stay local"),
                "router": choices.get(q["id"], ("local", "must stay local")),
            }
            for q in questions
        ],
    })  # fmt: skip
    print((out_file).read_text(encoding="utf-8").split('"per_question"')[0])
    return 0


if __name__ == "__main__":
    sys.exit(main())
