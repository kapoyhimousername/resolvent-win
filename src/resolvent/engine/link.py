"""The link between the window process and the test engine process.

The window opens a listener on a private named pipe (a Unix socket off Windows), then starts
the engine as the same exe with `--engine --link <address>`. The engine connects back with a
random key passed in an environment variable, so no other program can join the link.
Messages are JSON objects sent as UTF-8 bytes, one object per message.

A pipe is used instead of standard input and output because a windowed exe built with
PyInstaller may have no usable standard handles.
"""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
import tempfile
from multiprocessing.connection import Client, Connection, Listener
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING and sys.platform == "win32":
    from multiprocessing.connection import PipeConnection

    Conn = Connection | PipeConnection
else:
    Conn = Connection

KEY_ENV = "RESOLVENT_LINK_KEY"
CREATE_NO_WINDOW = 0x08000000


def new_address() -> str:
    """Return a fresh, unguessable pipe address for this platform."""
    token = secrets.token_hex(8)
    if sys.platform == "win32":
        return rf"\\.\pipe\resolvent-{os.getpid()}-{token}"
    return os.path.join(tempfile.gettempdir(), f"resolvent-{os.getpid()}-{token}.sock")


def send(conn: Conn, message: dict[str, Any]) -> None:
    conn.send_bytes(json.dumps(message, separators=(",", ":")).encode("utf-8"))


def receive(conn: Conn, timeout: float | None = None) -> dict[str, Any] | None:
    """Return the next message, or None when nothing arrives within the timeout."""
    if timeout is not None and not conn.poll(timeout):
        return None
    data = conn.recv_bytes()
    message = json.loads(data.decode("utf-8"))
    if not isinstance(message, dict):
        raise ValueError("engine link message is not a JSON object")
    return message


def engine_command(address: str) -> list[str]:
    """The command line that starts the engine, for frozen and source runs alike."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--engine", "--link", address]
    # The Fedora package keeps the app outside Python's own folders, so the engine is told where this copy lies.
    root = str(Path(__file__).resolve().parents[2])
    start = f"import sys; sys.path[0] = {root!r}; from resolvent.cli import main; sys.exit(main())"
    quiet = ["-B"] if sys.dont_write_bytecode else []       # as this process, leave no bytecode behind
    return [sys.executable, *quiet, "-c", start, "--engine", "--link", address]


def engine_log() -> Path | None:
    """engine.log in the settings folder, for the engine's error output. The previous start's log is kept as
    engine.old.log, so a crash can still be read after Resolvent is opened again."""
    from resolvent import paths

    try:
        folder = paths.settings_dir()
        folder.mkdir(parents=True, exist_ok=True)
        log = folder / "engine.log"
        if log.exists():
            os.replace(log, folder / "engine.old.log")
        return log
    except OSError:
        return None


class EngineProcess:
    """Starts the engine and holds the connection to it. Used by the window and the self-test."""

    def __init__(self) -> None:
        self.address = new_address()
        self.key = secrets.token_bytes(32)
        self.listener = Listener(self.address, authkey=self.key)
        self.process: subprocess.Popen[bytes] | None = None
        self.conn: Conn | None = None
        self.next_id = 1
        self.events: list[dict[str, Any]] = []   # run and network events that arrived while waiting for a reply

    def start(self, timeout: float = 30.0) -> None:
        env = dict(os.environ)
        env[KEY_ENV] = self.key.hex()
        log = engine_log()
        if log:
            env["RESOLVENT_ENGINE_LOG"] = str(log)
        flags = CREATE_NO_WINDOW if sys.platform == "win32" else 0
        self.process = subprocess.Popen(
            engine_command(self.address), env=env, creationflags=flags,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        # Listener.accept() blocks, so wait for the engine in a helper thread with a deadline.
        import threading

        holder: dict[str, Conn] = {}

        def _accept() -> None:
            try:
                holder["conn"] = self.listener.accept()
            except Exception:  # noqa: BLE001 - the deadline below reports the failure
                pass

        worker = threading.Thread(target=_accept, daemon=True)
        worker.start()
        worker.join(timeout)
        if "conn" not in holder:
            self.stop()
            raise TimeoutError("the test engine did not connect in time")
        self.conn = holder["conn"]

    def request(self, message: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
        """Send one message and return its reply. Events that arrive first are kept in self.events."""
        if self.conn is None:
            raise RuntimeError("the engine is not running")
        send(self.conn, message)
        import time

        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            reply = receive(self.conn, max(0.0, left)) if left > 0 else None
            if reply is None:
                raise TimeoutError(f"no reply from the engine to {message.get('cmd')!r}")
            if reply.get("event") in ("run", "network"):
                self.events.append(reply)
                continue
            if "id" in message and reply.get("id") != message["id"]:
                continue
            return reply

    def call(self, cmd: str, timeout: float = 60.0, **params: Any) -> Any:
        """Run a command and return its data, or raise RuntimeError with the engine's reason."""
        msg = {"cmd": cmd, "id": self.next_id, **params}
        self.next_id += 1
        reply = self.request(msg, timeout)
        if not reply.get("ok"):
            raise RuntimeError(reply.get("detail") or f"{cmd} failed")
        return reply.get("data")

    def next_event(self, timeout: float = 1.0) -> dict[str, Any] | None:
        if self.events:
            return self.events.pop(0)
        if self.conn is None:
            return None
        return receive(self.conn, timeout)

    def stop(self, timeout: float = 10.0) -> int | None:
        if self.conn is not None:
            try:
                send(self.conn, {"cmd": "shutdown"})
            except OSError:
                pass
            self.conn.close()
            self.conn = None
        code: int | None = None
        if self.process is not None:
            try:
                code = self.process.wait(timeout)
            except subprocess.TimeoutExpired:
                self.process.kill()
                code = self.process.wait()
        self.listener.close()
        return code


def connect_from_engine(address: str) -> Conn:
    """Called inside the engine process to join the window's listener."""
    key_hex = os.environ.get(KEY_ENV, "")
    if not key_hex:
        raise RuntimeError(f"{KEY_ENV} is not set; the engine must be started by Resolvent")
    return Client(address, authkey=bytes.fromhex(key_hex))
