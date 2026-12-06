"""Entry point of the engine process.

Stage 0 supports only the commands the self-test needs: ping and shutdown.
Stage 1 adds network detection, test plans, and measurement.
"""

from __future__ import annotations

from resolvent import identity
from resolvent.engine.link import connect_from_engine, receive, send


def run(address: str) -> int:
    conn = connect_from_engine(address)
    try:
        while True:
            message = receive(conn)
            if message is None:
                continue
            cmd = message.get("cmd")
            if cmd == "ping":
                send(conn, {"event": "pong", "ok": True, "version": identity.VERSION})
            elif cmd == "shutdown":
                return 0
            else:
                send(conn, {"event": "error", "ok": False, "detail": f"unknown command {cmd!r}"})
    except EOFError:
        # The window closed the link, so the engine stops too.
        return 0
    finally:
        conn.close()
