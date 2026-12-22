"""Run every check that CI runs before the build, and stop at the first that fails.

Use it before each commit: `python tools/check_all.py`, and with `--with-layout` after any change to the
window (adds the layout check, a few minutes). The exit code is that of the first failing check,
so a failure can never be hidden by a pipe or a filter on the output.
"""

from __future__ import annotations

import subprocess
import sys

CHECKS = [
    ("ignored files", [sys.executable, "tools/check_ignored.py"]),
    ("writing", [sys.executable, "tools/check_writing.py"]),
    ("lint", [sys.executable, "-m", "ruff", "check", "src", "tests", "tools"]),
    ("types", [sys.executable, "-m", "mypy", "src"]),
    ("tests", [sys.executable, "-m", "pytest", "-q"]),
]


def layout_checks() -> list[tuple[str, list[str]]]:
    """The window's layout check at two settings (100%, and 100% with the largest text size), each with a
    new report file, so an old report can never pass for a new run. Needs a few minutes."""
    import os
    import tempfile

    out = []
    for scale, text in (("1", "1"), ("1", "2.25")):
        home = tempfile.mkdtemp(prefix="rvcheck-")
        report = os.path.join(home, "layout.json")
        cmd = [sys.executable, "-c",
               "import os, sys; os.environ.update(QT_QPA_PLATFORM=os.environ.get('QT_QPA_PLATFORM', 'offscreen'), "
               f"QT_SCALE_FACTOR='{scale}', RESOLVENT_TEXT_SCALE='{text}', RESOLVENT_SAMPLE_RUNS='1', "
               f"RESOLVENT_HOME=r'{home}'); sys.argv = ['resolvent', '--layout-check', '--out', r'{report}']; "
               "from resolvent.cli import main; sys.exit(main())"]
        out.append((f"layout at {scale}x, text {text}", cmd))
    return out


def main() -> int:
    checks = CHECKS + (layout_checks() if "--with-layout" in sys.argv else [])
    for name, cmd in checks:
        print(f"== {name}", flush=True)
        code = subprocess.call(cmd)
        if code != 0:
            print(f"FAILED: {name} (exit code {code})")
            return code
    print("All checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
