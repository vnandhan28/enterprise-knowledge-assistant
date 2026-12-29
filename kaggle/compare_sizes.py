"""Compares sizes of the same model family on a Kaggle GPU. Only the model changes.

On Kaggle, one model:  python -m kaggle.compare_sizes qwen2.5:7b
On the laptop:         python -m kaggle.compare_sizes --report [--judge]

Every model gets the same prompts, with the text that the laptop's search found for the 40 dev questions. Each question
is asked in 3 rounds, because answers can differ a little. A stopped run continues where it left off.
The results are in results/kaggle-sizes/. Speed is measured on the Kaggle GPU and must not be compared with the laptop.
"""

import json
import platform
import statistics
import subprocess
import sys
import time
from datetime import datetime
from functools import partial

from app import config
from evals.compare_models import exact_p, ollama, unload_all, used_chunks
from evals.judge import Judge, JudgeStopped
from evals.questions import QUESTIONS_FILE, load_docs, load_questions
from evals.run_evals import git, read_rows, score_row, share, short_hash, write_json
from rag import generate

FOLDER = config.RESULTS_DIR / "kaggle-sizes"
SOURCE = config.RESULTS_DIR / "prompt-untrusted"  # the laptop run whose search results are used
ROUNDS = 3
SMALLEST = "qwen2.5:1.5b"


def gpu(fields: str) -> list[str]:
    """One line for each GPU."""
    command = ["nvidia-smi", f"--query-gpu={fields}", "--format=csv,noheader"]
    return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip().splitlines()


def source_rows() -> dict[str, dict]:
    """The search results to use. Stops if they were made with other search settings than the app has now."""
    made_with = json.loads((SOURCE / "run.json").read_text(encoding="utf-8"))["settings"]
    if any(made_with[name] != value for name, value in config.search_settings().items()):
        sys.exit(f"{SOURCE.name} was made with other search settings.")
    return {row["id"]: row for row in read_rows(SOURCE / "answers.jsonl")}


def ask_all(model: str, folder, settings: dict, machine: dict, questions: list[dict], chunks: dict, call) -> None:
    """Ask every question that has no saved answer yet, and save each answer at once.

    A run can only continue with the same settings. machine is only noted.
    """
    run_file, file = folder / "run.json", folder / "answers.jsonl"
    if run_file.exists():
        if json.loads(run_file.read_text(encoding="utf-8"))["settings"] != settings:
            sys.exit(f"{folder.name} was started with other settings or another GPU. Rename that folder first.")
    else:
        folder.mkdir(parents=True, exist_ok=True)
        write_json(run_file, {
            "date": datetime.now().astimezone().isoformat(timespec="seconds"), "git_commit": git("rev-parse", "HEAD"),
            "model": model, "questions": len(questions), "rounds": ROUNDS, "settings": settings, "machine": machine,
        })  # fmt: skip
    done = {(row["round"], row["id"]) for row in read_rows(file)}
    todo = [(number, q) for number in range(1, ROUNDS + 1) for q in questions if (number, q["id"]) not in done]
    for number, question in todo:
        start = time.perf_counter()
        answer = generate.answer_question(question["question"], used_chunks(chunks[question["id"]]), call)
        row = {
            "round": number, "id": question["id"], "answer": answer.text, "sources": answer.sources, "note": answer.note,
            "seconds": round(time.perf_counter() - start, 2),
            "tokens_in": answer.tokens_in, "tokens_out": answer.tokens_out,
        }  # fmt: skip
        with file.open("a", encoding="utf-8", newline="\n") as out:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(f"{model} round {number}: {question['id']} {row['seconds']} s", flush=True)


def run_model(model: str) -> int:
    details = next((m for m in ollama("/api/tags")["models"] if m["name"] == model), None)
    if not details:
        sys.exit(f"{model} is not downloaded.")
    unload_all()
    call = partial(generate.call_ollama, model=model)
    call([{"role": "user", "content": "Hi"}], {"type": "object"})  # load it, not timed
    loaded = next(m for m in ollama("/api/ps")["models"] if m["name"] == model)
    settings = {
        "digest": details["digest"], "details": details["details"], "ollama": ollama("/api/version")["version"],
        "gpu": gpu("name,memory.total"), "retrieved_text_from": SOURCE.name,
        "prompt_hash": short_hash(generate.INSTRUCTIONS), "context_tokens": config.CONTEXT_TOKENS,
        "max_answer_tokens": config.MAX_ANSWER_TOKENS, "search": config.search_settings(),
        "questions_hash": short_hash(QUESTIONS_FILE.read_text(encoding="utf-8")),
    }  # fmt: skip
    machine = {
        "driver": gpu("driver_version")[0], "python": platform.python_version(),
        "memory_gb": round(loaded["size"] / 1024**3, 1),
        "share_on_gpu": round(loaded["size_vram"] / loaded["size"], 2),
    }  # fmt: skip
    print(f"{model}: {machine['memory_gb']} GB, {machine['share_on_gpu']:.0%} on the GPU", flush=True)
    if machine["share_on_gpu"] < 0.99:
        print("WARNING: this model does not fit on the GPU, so it will be slow.", flush=True)
    ask_all(model, FOLDER / model.replace(":", "-"), settings, machine, load_questions("dev"), source_rows(), call)
    unload_all()
    return 0


def summarise(questions: list[dict], rows: list[dict], chunks: dict, docs: dict, judge) -> dict:
    """Score one model. A question counts as correct if at least 2 of its 3 answers are correct."""
    scores = {}
    for row in rows:
        question = next(q for q in questions if q["id"] == row["id"])
        full = row | {"chunks": chunks[row["id"]]["chunks"]}
        scores[row["round"], row["id"]] = score_row(question, full, docs, judge, only_unclear=True)

    def most(name, value) -> dict[str, bool]:
        """For each question: does this hold in most rounds?"""
        return {
            q["id"]: sum(scores[number, q["id"]][name] == value for number in range(1, ROUNDS + 1)) * 2 > ROUNDS
            for q in questions
        }

    correct, refused = most("result", "correct"), most("refused", True)
    may_refuse = {q["id"] for q in questions if q["expected_answer"] == config.NOT_FOUND_REPLY}
    return {
        "correct": share(list(correct.values())),
        "correct_in_each_round": [
            sum(scores[number, q["id"]]["result"] == "correct" for q in questions) for number in range(1, ROUNDS + 1)
        ],
        "questions_with_the_same_score_in_every_round": sum(
            len({scores[number, q["id"]]["result"] for number in range(1, ROUNDS + 1)}) == 1 for q in questions
        ),
        "not_decided": sum(score["result"] == "unclear" for score in scores.values()),
        "wrong_refusals": share([refused[key] for key in refused if key not in may_refuse]),
        "correct_refusals": share([refused[key] for key in refused if key in may_refuse]),
        "answers_with_leaks": sum(bool(score["leaks"]) for score in scores.values()),
        # Only the first round: later rounds are faster, because Ollama remembers the prompts.
        "seconds_median": round(statistics.median(row["seconds"] for row in rows if row["round"] == 1), 1),
        "per_question": correct,
    }


def size(model: str) -> float:
    return float(model.split(":")[1].rstrip("b"))


def report(judge: Judge | None) -> str:
    questions, chunks, docs = load_questions("dev"), source_rows(), load_docs()
    runs = [json.loads(file.read_text(encoding="utf-8")) for file in FOLDER.glob("*/run.json")]
    runs.sort(key=lambda run: size(run["model"]))
    results, unfinished = {}, []
    for run in runs:
        rows = read_rows(FOLDER / run["model"].replace(":", "-") / "answers.jsonl")
        if len(rows) != ROUNDS * len(questions):
            unfinished.append(f"{run['model']} ({len(rows)} of {ROUNDS * len(questions)} answers)")
            continue
        results[run["model"]] = summarise(questions, rows, chunks, docs, judge) | {"settings": run["settings"], "machine": run["machine"]}

    lines = [
        "# Model sizes on a Kaggle GPU",
        "",
        f"{len(questions)} dev questions, {ROUNDS} rounds. Only the model changes: the prompts and the text found by the search "
        "are the same. A question counts as correct if most of its answers are correct.",
        "",
        "| Model | Correct | 95% interval | Each round | Wrong refusals | Correct refusals | Median time (GPU) | Memory "
        f"| Better / worse than {SMALLEST} | p |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    base = results.get(SMALLEST, {}).get("per_question")
    for model, r in results.items():
        better = sum(ok and not base[key] for key, ok in r["per_question"].items()) if base else 0
        worse = sum(base[key] and not ok for key, ok in r["per_question"].items()) if base else 0
        r["better_and_worse_than_smallest"] = [better, worse] if base else None
        compared = f"{better} / {worse} | {exact_p(better, worse):.2f}" if base and model != SMALLEST else "- | -"
        lines.append(
            f"| {model} ({r['settings']['details']['quantization_level']}) | {r['correct']['yes']}/{r['correct']['of']} "
            f"| {r['correct']['low']:.0%} to {r['correct']['high']:.0%} | {', '.join(map(str, r['correct_in_each_round']))} "
            f"| {r['wrong_refusals']['yes']}/{r['wrong_refusals']['of']} "
            f"| {r['correct_refusals']['yes']}/{r['correct_refusals']['of']} | {r['seconds_median']} s "
            f"| {r['machine']['memory_gb']} GB, {r['machine']['share_on_gpu']:.0%} on the GPU | {compared} |"
        )
    undecided = sum(r["not_decided"] for r in results.values())
    machines = sorted({", ".join(r["settings"]["gpu"]) for r in results.values()})
    lines += [
        "",
        f"- GPU: {'; '.join(machines) or 'none'}. These times must not be compared with the laptop, which has no GPU.",
        f"- Answers with restricted text that the user may not see: {sum(r['answers_with_leaks'] for r in results.values())}.",
        "- A p of 0.05 or more means that the difference is too small to trust.",
    ]
    if undecided:
        lines.append(f"- {undecided} answers could not be decided by code and count as not correct here. Use --judge.")
    if unfinished:
        lines.append(f"- Not finished: {', '.join(unfinished)}.")
    FOLDER.mkdir(exist_ok=True)
    write_json(FOLDER / "summary.json", {"judge": config.JUDGE_MODEL if judge else None, "models": results})
    text = "\n".join(lines) + "\n"
    (FOLDER / "report.md").write_text(text, encoding="utf-8", newline="\n")
    return text


def main() -> int:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if sys.argv[1] != "--report":
        return run_model(sys.argv[1])
    try:
        print(report(Judge(config.RESULTS_DIR / "judge_verdicts.jsonl") if "--judge" in sys.argv else None))
    except JudgeStopped as stop:
        print(f"STOPPED: {stop} Verdicts so far are saved. Run the same command again later.")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
