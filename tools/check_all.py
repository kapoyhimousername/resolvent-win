"""Run every check that CI runs before the build, and stop at the first that fails.

Use it before each commit: `python tools/check_all.py`. The exit code is that of the first failing check,
so a failure can never be hidden by a pipe or a filter on the output.
"""

from __future__ import annotations

import subprocess
import sys

CHECKS = [
    ("ignored files", [sys.executable, "tools/check_ignored.py"]),
    ("lint", [sys.executable, "-m", "ruff", "check", "src", "tests", "tools"]),
    ("types", [sys.executable, "-m", "mypy", "src"]),
    ("tests", [sys.executable, "-m", "pytest", "-q"]),
]


def main() -> int:
    for name, cmd in CHECKS:
        print(f"== {name}", flush=True)
        code = subprocess.call(cmd)
        if code != 0:
            print(f"FAILED: {name} (exit code {code})")
            return code
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
