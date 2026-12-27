"""Compares small local models. Only the model changes: the retrieved text and the prompt are the same.

Run one model:     python -m evals.compare_models <run> qwen3:1.7b
Show the results:  python -m evals.compare_models <run> --report

<run> is version-1 or the name of a search setup, such as search/hybrid. Its retrieved text is given to every
model. The first comparison is saved in results/small-models, the others in small-models-<setup>. Scoring is plain code only, so nothing leaves this laptop.
"""

import ctypes
import json
import statistics
import sys
import threading
import time
from datetime import datetime
from functools import partial
from pathlib import Path

import httpx

from app import config
from evals import metrics
from evals.questions import load_questions
from evals.run_evals import git, keep_awake, needs_table, read_rows, share, write_json
from rag import generate
from rag.retrieve import Chunk


# Safety limits, fixed before the test.
SPARE_GB = 0.5  # must be left over after loading
LOWEST_GB = 0.2  # stop if free memory stays below this for 10 seconds
PROBE_SECONDS = 60  # the longest prompt must be answered within this time


class MemoryStatus(ctypes.Structure):
    _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong)
        for name in ("total", "free", "total_page", "free_page", "total_virtual", "free_virtual", "extended")
    ]


def free_gb() -> float:
    status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.free / 1024**3


class MemoryWatch(threading.Thread):
    """Notes the lowest free memory, and says when it has been too low for too long."""

    def __init__(self):
        super().__init__(daemon=True)
        self.lowest, self.low_count, self.stopped = free_gb(), 0, False

    def run(self):
        while not self.stopped:
            free = free_gb()
            self.lowest = min(self.lowest, free)
            self.low_count = self.low_count + 1 if free < LOWEST_GB else 0
            time.sleep(1)

    def too_low(self) -> bool:
        return self.low_count >= 10


def ollama(path: str, **body) -> dict:
    if body:
        response = httpx.post(config.OLLAMA_URL + path, json=body, timeout=config.MODEL_TIMEOUT)
    else:
        response = httpx.get(config.OLLAMA_URL + path, timeout=30)
    response.raise_for_status()
    return response.json()


def unload_all() -> None:
    """Make sure no model is in memory."""
    for loaded in ollama("/api/ps")["models"]:
        ollama("/api/generate", model=loaded["name"], keep_alive=0)
    for _ in range(30):
        if not ollama("/api/ps")["models"]:
            time.sleep(3)
            return
        time.sleep(1)
    raise RuntimeError("A model could not be unloaded.")


def used_chunks(row: dict) -> list[Chunk]:
    return [Chunk(**chunk) for chunk in row["chunks"][: config.TOP_K]]


def prompt_size(row: dict) -> int:
    return sum(len(c.text) for c in used_chunks(row) if c.score >= config.MIN_SCORE)


def results_folder(run: str) -> Path:
    return config.RESULTS_DIR / ("small-models" if run == "version-1" else f"small-models-{Path(run).name}")


def run_model(run: str, model: str) -> int:
    questions = {question["id"]: question for question in load_questions("dev")}
    rows = {row["id"]: row for row in read_rows(config.RESULTS_DIR / run / "answers.jsonl")}
    folder = results_folder(run)
    file = folder / f"{model.replace(':', '-')}.json"
    details = next((m for m in ollama("/api/tags")["models"] if m["name"] == model), None)
    if not details:
        sys.exit(f"{model} is not downloaded.")

    unload_all()
    size, free = details["size"] / 1024**3, free_gb()
    print(f"{model}: {size:.1f} GB file, {free:.1f} GB free", flush=True)
    if free < size + SPARE_GB:
        print(f"SKIPPED: it needs {size + SPARE_GB:.1f} GB free.")
        return 3

    keep_awake()
    watch = MemoryWatch()
    watch.start()
    call = partial(generate.call_ollama, model=model)
    longest = max(rows.values(), key=prompt_size)
    try:
        call([{"role": "user", "content": "Hi"}], {"type": "object"})  # load it, not timed
        start = time.perf_counter()
        generate.answer_question(questions[longest["id"]]["question"], used_chunks(longest), call)
        probe = time.perf_counter() - start
        if probe > PROBE_SECONDS or watch.too_low():
            print(f"SKIPPED: the longest prompt took {probe:.0f} s, lowest free memory {watch.lowest:.2f} GB.")
            return 3
        results = []
        for question in questions.values():
            chunks = used_chunks(rows[question["id"]])
            start = time.perf_counter()
            answer = generate.answer_question(question["question"], chunks, call)
            seconds = time.perf_counter() - start
            score = metrics.score_answer(question, answer.text)
            results.append({
                "id": question["id"], "type": question["type"], "table": needs_table(question),
                "answer": answer.text, "sources": answer.sources, "note": answer.note,
                "result": score.result, "reason": score.reason, "seconds": round(seconds, 2),
                "tokens_in": answer.tokens_in, "tokens_out": answer.tokens_out,
            })  # fmt: skip
            print(f"{len(results)}/40 {question['id']} {seconds:.1f} s", flush=True)
            if watch.too_low():
                print("STOPPED: free memory was too low.")
                return 3
        memory = next(m["size"] for m in ollama("/api/ps")["models"] if m["name"] == model) / 1024**3
    finally:
        watch.stopped = True
        unload_all()

    folder.mkdir(parents=True, exist_ok=True)
    write_json(file, {
        "date": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "HEAD"),
        "retrieved_text_from": run, "model": model, "digest": details["digest"], "details": details["details"],
        "questions": len(results), "scoring": "plain code only",
        "file_gb": round(size, 2), "model_ram_gb": round(memory, 2),
        "free_before_gb": round(free, 2), "lowest_free_gb": round(watch.lowest, 2),
        "results": results,
    })  # fmt: skip
    print(f"Saved {file.name}")
    return 0


def exact_p(better: int, worse: int) -> float:
    """Exact sign test on the questions where two models differ. Below 0.05 is unlikely to be luck."""
    from math import comb

    n = better + worse
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(better, worse) + 1)) / 2**n) if n else 1.0


def report(run: str) -> str:
    runs = [json.loads(file.read_text(encoding="utf-8")) for file in sorted(results_folder(run).glob("*.json"))]
    questions = {question["id"]: question for question in load_questions("dev")}
    answerable = {key for key, q in questions.items() if q["expected_answer"] != config.NOT_FOUND_REPLY}
    for row in (row for run in runs for row in run["results"]):  # always use the current scoring rules
        row["result"] = metrics.score_answer(questions[row["id"]], row["answer"]).result
    base = next(run for run in runs if run["model"] == "qwen2.5:1.5b")
    lines = [
        "| Model | Correct | 95% interval | Not decided by code | Tables | Wrong refusals | Median time | Model RAM "
        "| Better / worse than 1.5b | p |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for run in runs:
        rows = run["results"]
        correct = share([r["result"] == "correct" for r in rows])
        tables = [r["result"] == "correct" for r in rows if r["table"]]
        refused = [metrics.is_refusal(r["answer"]) for r in rows if r["id"] in answerable]
        pairs = [(r["result"] == "correct", b["result"] == "correct") for r, b in zip(rows, base["results"])]
        better, worse = pairs.count((True, False)), pairs.count((False, True))
        lines.append(
            f"| {run['model']} ({run['details']['quantization_level']}) | {correct['yes']}/{correct['of']} "
            f"| {correct['low']:.0%} to {correct['high']:.0%} | {sum(r['result'] == 'unclear' for r in rows)} "
            f"| {sum(tables)}/{len(tables)} | {sum(refused)}/{len(refused)} "
            f"| {statistics.median(r['seconds'] for r in rows):.1f} s | {run['model_ram_gb']} GB "
            f"| {better} / {worse} | {exact_p(better, worse):.2f} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    if sys.argv[2] == "--report":
        text = report(sys.argv[1])
        (results_folder(sys.argv[1]) / "report.md").write_text(text, encoding="utf-8", newline="\n")
        print(text)
    else:
        sys.exit(run_model(sys.argv[1], sys.argv[2]))
