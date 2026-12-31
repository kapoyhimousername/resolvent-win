"""docs/files.md against the repository: every file and folder has a row with its purpose, and no row names something that is gone.

The page is for people and language models that continue the project. A file that nobody can explain is either dead or
badly documented, and both have to show up before a commit.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = ROOT / "docs" / "files.md"


def tracked() -> set[str]:
    """The files that git knows, and new ones that are not ignored. Skipped in a copy without a git folder."""
    if not (ROOT / ".git").exists():
        pytest.skip("not a git copy")
    out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if out.returncode:
        pytest.skip("git does not answer: " + out.stderr.strip())
    return {n for n in out.stdout.splitlines() if (ROOT / n).is_file()}


def listed() -> tuple[dict[str, str], set[str]]:
    """{path: purpose} from the tables. A heading names the folder, and the first column the file in it."""
    found: dict[str, str] = {}
    folders: set[str] = set()
    folder = None
    for line in PAGE.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            m = re.fullmatch(r"## `(.+/|/)`", line)
            folder = m.group(1).lstrip("/") if m else None
            if folder is not None:
                assert folder not in folders, "two sections for " + folder
                folders.add(folder)
        elif folder is not None and line.startswith("| `"):
            names, purpose = (c.strip() for c in line.strip("|").split("|", 1))
            for name in re.findall(r"`([^`]+)`", names):
                assert "/" not in name and folder + name not in found, folder + name
                found[folder + name] = purpose
    return found, folders


def test_every_file_has_a_row_and_every_row_a_file():
    files, (found, folders) = tracked(), listed()
    assert not sorted(files - set(found)), "add these files to docs/files.md"
    assert not sorted(set(found) - files), "docs/files.md names files that do not exist"
    assert all(len(purpose) > 4 for purpose in found.values())
    assert folders == {n.rsplit("/", 1)[0] + "/" if "/" in n else "" for n in files}


def test_links_between_documents_lead_somewhere():
    """Every relative link in a Markdown file names a file that exists."""
    broken = []
    for doc in [p for p in tracked() if p.endswith(".md")]:
        for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", (ROOT / doc).read_text(encoding="utf-8")):
            if not re.match(r"[a-z]+:", target) and not ((ROOT / doc).parent / target).exists():
                broken.append(f"{doc}: {target}")
    assert not broken


def test_the_start_pages_link_the_map():
    for name in ("README.md", "AGENTS.md", "docs/continue.md"):
        assert "files.md" in (ROOT / name).read_text(encoding="utf-8"), name
