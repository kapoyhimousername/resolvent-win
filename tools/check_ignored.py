"""Fail when git ignores any file that is not a known build output or secret.

A broad .gitignore rule once hid tools/signing, so the scripts never reached the repository. This check
lists every file git ignores and compares it with the patterns below. Run it before each commit (the
pre-commit hook does) and in CI after the build. Exit code 0 means only expected files are ignored.
"""

from __future__ import annotations

import re
import subprocess
import sys

ALLOWED = [
    r"(^|/)__pycache__/", r"\.py[cod]$",
    r"^\.venv/", r"^\.(mypy|ruff|pytest)_cache/", r"^src/[^/]+\.egg-info/",
    r"^src/resolvent/gui/resources_rc\.py$", r"^src/resolvent/build_info\.py$", r"^assets/resources\.qrc$",
    r"^build/", r"^dist/", r"^installer/output/",
    r"^[^/]+\.log$", r"^selftest[^/]*\.json$",
    r"\.(pfx|p12|key|pem|cer)$", r"(^|/)\.env$", r"^signing/",
]


def ignored_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--others", "--ignored", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line.strip()]


def main() -> int:
    bad = [f for f in ignored_files() if not any(re.search(p, f) for p in ALLOWED)]
    if bad:
        print("These files are ignored by .gitignore but are not build outputs or secrets:")
        for f in bad:
            print(f"  {f}")
        print("Fix the rule in .gitignore, or add the file to ALLOWED in tools/check_ignored.py if it is generated.")
        return 1
    print("check_ignored: only build outputs and secrets are ignored.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
