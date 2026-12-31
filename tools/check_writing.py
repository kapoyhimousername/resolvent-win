"""Check the texts a person reads against docs/WRITING.md: the window (QML), the texts the engine and the report
produce (Python strings), and the Markdown documents.

    python tools/check_writing.py            the lines that must be rewritten
    python tools/check_writing.py --warn     also long sentences and lists of three, for a person to judge

A text that was read and kept on purpose goes into docs/writing-allow.txt, one per line. A checker cannot judge
meaning: read the text aloud as well. The rules come from the glass-guide writing rules of the project's owner.
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ("addresses", "decide", "headless", "htmlreport", "networks", "plan", "recommend", "report", "runner", "safety",
      "servercheck", "session", "settingsrules", "transports", "engine/main", "gui/bridge")
DOCS = tuple(str(p.relative_to(ROOT)).replace("\\", "/") for p in sorted([*ROOT.glob("*.md"), *ROOT.glob("docs/*.md"), *ROOT.glob("docs/release-notes/*.md")])
             if p.name not in ("requirements-tracker.md", "WRITING.md"))     # the tracker quotes requests, and the rules quote what they ban

BAN = re.compile(r"\b(seamless(ly)?|robust|powerful|game-changer|delve|leverage[sd]?|elevate[sd]?|intricate|meticulous(ly)?|underscores?|"
                 r"pivotal|realm|tapestry|testament|showcases?|unlock(s|ed)?|empowers?|foster(s|ed)?|holistic|journey|simply|just|very|really|clearly|"
                 r"truly|crucial|critical|essential|vital|classic|importantly|comprehensive|ultimate|definitive|foolproof)\b", re.I)
SMALL = (r"\b(and|or|but|so|then|because|while|if|when|until|with|to|of|for|by|after|before|in|on|at|as|from)\b")
VERB = (r"\b(is|are|was|were|be|has|have|had|do|does|did|can|will|should|must|may|need|needs|keeps?|makes?|gets?|goes|go|holds?|runs?|"
        r"works?|shows?|uses?|opens?|stays?|reads?|takes?|gives?|turns?|lets?|comes?|stops?|starts?|adds?|saves?|tests?|sends?|lists?)\b")
ORDER = (r"^(Tap|Click|Press|Use|Add|Keep|Open|Try|Pick|Choose|Read|Check|Save|Get|Make|Start|Set|Turn|Select|Run|Install|Remove|Pull|Push|Move|"
         r"Copy|Point|Hover)\b")
GAIN = (r"\b(to (never|always|save time|get|enjoy|feel|improve|boost|gain|win)|for (a |an )?(better|cleaner|smoother|faster|more|less|perfect|great|easy))\b")


def problems(t: str) -> tuple[list[str], list[str]]:
    bad, look = [], []
    if BAN.search(t):
        bad.append("word: " + ", ".join(sorted({m.group(0).lower() for m in BAN.finditer(t)})))
    if "\u2014" in t:
        bad.append("em dash")
    if re.search(r"[a-z0-9)];\s+[a-z]", t):
        bad.append("semicolon")
    if re.search(r"\w!(\s|$)", t):
        bad.append("exclamation mark")
    if re.search(r"\bnot (just|only|merely|simply)\b|\bnot\b[^.]{0,40}\bbut\b|,\s*not\s+\w|\b(isn't|aren't|wasn't)\b[^.]{0,40}\.\s*(It|They|This)('s| is| are)\b|"
                 r"\bless\b[^.]{0,25},\s*more\b|\bno \w+, no \w+", t, re.I):
        bad.append("contrast (not X, Y)")
    if re.search(r",\s*(so|which)\s", t):
        look.append("'statement, so or which ...' (try two sentences)")
    sentences = [x.strip() for x in re.split(r"(?<=[.!?])\s+", t) if x.strip()]
    for x in sentences:
        y = x.rstrip(".!")
        if y.count(",") == 1 and 3 <= len(y.split()) <= 9 and not re.search(SMALL, y, re.I) and not re.search(VERB, y, re.I):
            a, b = (p.strip() for p in y.split(","))
            if a and b and not re.fullmatch(r"[\d .,:%$a-z]*\d[\d .,:%$a-z]*", a) and abs(len(a.split()) - len(b.split())) <= 2:
                bad.append("phrase, phrase")
        if re.search(ORDER, x) and re.search(GAIN, x, re.I):
            bad.append("order plus promised gain")
        if len(x.split()) > 28:
            look.append("sentence over 28 words")
    if len([x for x in sentences if len(x.split()) <= 3]) >= 3:
        bad.append("run of fragments")
    if re.search(r"\b\w+(?: \w+)?, \w+(?: \w+)?,? (and|or) \w+(?: \w+)?\b", t) and len(t.split()) > 6:
        look.append("list of three")
    return sorted(set(bad)), sorted(set(look))


def qml_texts() -> list[tuple[str, str]]:
    out = []
    for f in sorted((ROOT / "src/resolvent/gui/qml").rglob("*.qml")):
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if not line.lstrip().startswith("//"):
                out += [(f"{f.relative_to(ROOT)}:{n}", m.replace("\\n", " ").replace('\\"', '"'))
                        for m in re.findall(r'"((?:[^"\\]|\\.)*)"', line)]
    return out


def py_texts() -> list[tuple[str, str]]:
    out = []
    for name in PY:
        f = ROOT / "src/resolvent" / f"{name}.py"
        tree = ast.parse(f.read_text(encoding="utf-8"))
        docs = {id(n.body[0].value) for n in ast.walk(tree) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                and n.body and isinstance(n.body[0], ast.Expr)}
        inner = {id(v) for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) for v in n.values}
        for n in ast.walk(tree):
            text = ""
            if isinstance(n, ast.JoinedStr):
                text = "".join(str(v.value) if isinstance(v, ast.Constant) else "X" for v in n.values)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs | inner:
                text = n.value
            text = re.sub(r"<[^>]*>", " ", text)
            if text and not re.search(r"[{}\\^]|\(\?|::|=\"", text):
                out.append((f"{f.relative_to(ROOT)}:{n.lineno}", text))
    return out


def doc_texts() -> list[tuple[str, str]]:
    out = []
    for name in DOCS:
        f = ROOT / name
        code = False
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines() if f.exists() else [], 1):
            if line.startswith("```"):
                code = not code
            if not code and not line.startswith(("|", "    ")):
                text = re.sub(r"`[^`]*`|\[([^\]]*)\]\([^)]*\)", lambda m: m.group(1) or "X", line)
                out.append((f"{name}:{n}", re.sub(r'"[^"]*"|\*\*', "", text).lstrip("-# 0123456789.")))
    return out


def main() -> int:
    allow_file = ROOT / "docs/writing-allow.txt"
    allow = [x.strip() for x in allow_file.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")] if allow_file.exists() else []
    failed = 0
    for where, text in qml_texts() + py_texts() + doc_texts():
        if len(text.split()) < 3 or any(a in text for a in allow):
            continue
        bad, look = problems(text)
        if bad:
            failed += 1
            print(f"FIX   {where}  {bad}\n      {text[:220]}")
        elif look and "--warn" in sys.argv:
            print(f"LOOK  {where}  {look}\n      {text[:220]}")
    print(f"{failed} texts to rewrite")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
