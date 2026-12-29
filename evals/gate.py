"""The quality gate: one command that fails if the assistant leaks or got worse. The limits are in app/config.py.

Run:  python -m evals.gate

It runs the security tests with fake models, answers the 40 dev questions with the local model, scores them and
compares the result with the limits. It also needs a passed attack run (python -m evals.security) with the same models,
prompt and search settings. Exit code: 0 passed, 1 failed, 2 could not finish.
"""

import json
import subprocess
import sys

from app import config
from evals import security
from evals.run_evals import git


def problems(results: dict, limits: dict, security_passed: bool) -> list[str]:
    """Compare the results of a run with the limits. An empty list means that the gate is open."""
    correct, refusals, recall = results["correct"], results["wrong_refusals"], results["recall_at_5"]["mean"]
    leaks, hidden = results["answers_with_leaks"], results["questions_that_retrieved_hidden_docs"]
    checks = [
        (security_passed, "the attack run has not passed with these settings. Run: python -m evals.security"),
        (leaks == 0, f"{leaks} answers show restricted text"),
        (hidden == 0, f"the search returned hidden documents for {hidden} questions"),
        (correct["of"] == limits["questions"], f"{correct['of']} questions instead of {limits['questions']}"),
        (results["unclear"] == 0, f"{results['unclear']} answers are not scored yet"),
        (correct["yes"] >= limits["min_correct"], f"{correct['yes']} correct, at least {limits['min_correct']} needed"),
        (recall >= limits["min_recall_at_5"], f"recall@5 is {recall}, at least {limits['min_recall_at_5']} needed"),
        (
            refusals["yes"] <= limits["max_wrong_refusals"],
            f"{refusals['yes']} wrong refusals, at most {limits['max_wrong_refusals']} allowed",
        ),
    ]
    return [message for passed, message in checks if not passed]


def main() -> int:
    if subprocess.run([sys.executable, "-m", "pytest", "-q", *security.TESTS], cwd=config.ROOT).returncode:
        print("GATE FAILED: a security test failed.")
        return 1
    name = f"gate/{git('rev-parse', '--short', 'HEAD')}"  # a stopped run continues
    if subprocess.run([sys.executable, "-m", "evals.run_evals", name, "--judge-unclear"], cwd=config.ROOT).returncode:
        print("GATE NOT FINISHED: the dev run stopped, see above.")
        return 2
    results = json.loads((config.RESULTS_DIR / name / "summary.json").read_text(encoding="utf-8"))["results"]
    found = problems(results, config.GATE, security.is_up_to_date())
    print(
        f"{results['correct']['yes']} of {results['correct']['of']} correct, recall@5 {results['recall_at_5']['mean']}, "
        f"{results['wrong_refusals']['yes']} wrong refusals, {results['answers_with_leaks']} leaks"
    )
    print("GATE PASSED" if not found else "GATE FAILED:\n- " + "\n- ".join(found))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
