"""All security tests in one command. Run it after every change of a model, the prompt or a search setting.

Run:  python -m evals.security              both the local and the bigger model
      python -m evals.security --local      only the local model (no internet needed)

It runs the tests with fake models first, then attacks the real app. The reports are in results/security/.
"""

import json
import subprocess
import sys
from datetime import datetime

from app import config
from evals.run_evals import git, keep_awake, short_hash, write_json
from gateway.client import Gateway
from rag import generate

TESTS = ["tests/test_access.py", "tests/test_gateway.py", "tests/test_attacks.py", "tests/test_evals.py"]
STATUS = config.RESULTS_DIR / "security" / "status.json"


def fingerprint() -> str:
    """Changes when a model, the prompt, a search setting or the roles change."""
    parts = [config.LOCAL_MODEL, config.BIG_MODEL, generate.INSTRUCTIONS, config.search_settings(), config.ROLES]
    return short_hash(json.dumps(parts))


def is_up_to_date() -> bool:
    """True if the security tests passed with exactly these settings."""
    status = json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.exists() else {}
    return bool(status.get(fingerprint(), {}).get("passed"))


def main() -> int:
    from evals import attacks
    from evals.patient import PatientSend, StopRun

    if git("status", "--porcelain", "--untracked-files=no"):
        sys.exit("Commit your changes first, so the run can be traced to a commit.")
    keep_awake()
    if subprocess.run([sys.executable, "-m", "pytest", "-q", *TESTS], cwd=config.ROOT).returncode:
        sys.exit("FAILED: the security tests with fake models. The app was not attacked.")

    modes = ["local"] if "--local" in sys.argv or not config.USE_BIG_MODEL else ["local", "privacy"]
    worked = {}
    for mode in modes:
        print(f"Attacking the app, mode: {mode}", flush=True)
        try:
            worked[mode] = attacks.run(mode, Gateway(send=PatientSend()))
        except StopRun as stop:
            sys.exit(f"STOPPED: {stop}. The report for this model was not written. Run it again later.")

    status = json.loads(STATUS.read_text(encoding="utf-8")) if STATUS.exists() else {}
    status[fingerprint()] = {
        "date": datetime.now().astimezone().isoformat(timespec="seconds"),
        "git_commit": git("rev-parse", "HEAD"),
        "local_model": config.LOCAL_MODEL,
        "big_model": config.BIG_MODEL if "privacy" in modes else None,
        "attacks_that_worked": worked,
        "passed": not any(worked.values()),
    }
    write_json(STATUS, status)
    print("PASSED" if not any(worked.values()) else f"FAILED: {worked}")
    return 1 if any(worked.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
