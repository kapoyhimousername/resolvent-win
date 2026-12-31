"""The PIN that opens the section. The code holds only a salted scrypt hash of it.

One try takes about a quarter of a second and 128 MB of memory. After three wrong ones each further try waits longer.
This keeps the section out of sight. The passwords of the router are protected by the store of the system (vault.py).
"""

from __future__ import annotations

import hashlib
import hmac
import time

SALT = bytes.fromhex("5e12d0d5d76833dcc53333e4f825d964")
HASH = bytes.fromhex("7577d0bcc52202e259eea334803e7d6a2994013c8d4bb172547d49ecca973259")


def digest(pin: str, salt: bytes = SALT) -> bytes:
    return hashlib.scrypt(pin.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=256 * 1024 * 1024, dklen=32)


class Gate:
    def __init__(self, expected: bytes = HASH) -> None:
        self.expected = expected
        self.open = False
        self.wrong = 0
        self.next_try = 0.0

    def wait_s(self) -> int:
        """Seconds until the next try is allowed."""
        return max(0, round(self.next_try - time.monotonic() + 0.49))

    def enter(self, pin: str) -> bool:
        if self.wait_s() > 0:
            return False
        if pin.isascii() and pin.isdigit() and hmac.compare_digest(digest(pin), self.expected):
            self.open, self.wrong = True, 0
            return True
        self.wrong += 1
        if self.wrong >= 3:
            self.next_try = time.monotonic() + min(60, 5 * 2 ** (self.wrong - 3))
        return False
