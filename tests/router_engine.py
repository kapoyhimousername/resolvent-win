"""The engine for tests/test_router_window.py: the real one, with the made-up router's port, a PIN of the test, and a
password store in a file. The window starts it as a process of its own, like the real engine."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from resolvent import netcheck
from resolvent.router import gate, link, section, vault

PIN = "246813"


class FileStore:
    def __init__(self) -> None:
        self.file = Path(os.environ["RESOLVENT_HOME"]) / "store.json"

    def _all(self) -> dict[str, str]:
        return json.loads(self.file.read_text()) if self.file.exists() else {}

    def get_password(self, service: str, kind: str) -> str | None:
        return self._all().get(kind)

    def set_password(self, service: str, kind: str, password: str) -> None:
        self.file.write_text(json.dumps(self._all() | {kind: password}))

    def delete_password(self, service: str, kind: str) -> None:
        self.file.write_text(json.dumps({k: v for k, v in self._all().items() if k != kind}))


async def examined(protocols: list[str], family: str) -> netcheck.Checks:
    return netcheck.Checks(blocked={"doq": "This network refuses DoQ on UDP port 853."} if "doq" in protocols else {})


def main() -> int:
    from resolvent.cli import main as start

    link.PORT = int(os.environ["ROUTER_PORT"])
    gate.digest = lambda pin, salt=b"": hashlib.sha256(pin.encode()).digest()
    section.Gate = lambda: gate.Gate(hashlib.sha256(PIN.encode()).digest())
    vault._backend = FileStore
    section.safety.check = lambda snap: section.safety.SafetyReport()
    section.netcheck.examine = examined
    section.Section.here = lambda self: bool(self.setup)
    return start(["--engine", "--link", sys.argv[1]])


if __name__ == "__main__":
    raise SystemExit(main())
