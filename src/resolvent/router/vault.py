"""Where the setup of the section is kept.

Passwords go into the password store of the system: Windows Credential Manager, or the keyring of the Linux desktop
(Secret Service). They are never written to a file, a log or a test. When the store does not work, or when the
owner does not want them kept, they stay in memory until the app closes.

Everything else is in router/setup.json in the settings folder: address, host key fingerprints, user names, and the
time of the modem's power cut.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from .. import paths

SERVICE = "Resolvent My router"
KINDS = ("ssh", "adguard")


def folder() -> Path:
    return paths.settings_dir() / "router"


class StoreError(Exception):
    """The password store of the system cannot be used."""


def _backend() -> Any:
    """The store of this system. It is named here, because the search for installed ones fails in a packed app."""
    try:
        if sys.platform == "win32":
            from keyring.backends.Windows import WinVaultKeyring as Store
        else:
            from keyring.backends.SecretService import Keyring as Store
        store = Store()
        if store.priority <= 0:
            raise StoreError("no password store")
        return store
    except StoreError:
        raise
    except Exception as e:  # noqa: BLE001  (a missing library, a locked or missing keyring: many kinds of error)
        raise StoreError(f"{type(e).__name__}: {e}"[:160]) from None


class Vault:
    def __init__(self) -> None:
        self._memory: dict[str, str] = {}
        self.note = ""                  # why passwords are not kept, for the page

    def get(self, kind: str) -> str:
        if kind not in self._memory:
            try:
                self._memory[kind] = _backend().get_password(SERVICE, kind) or ""
            except Exception as e:  # noqa: BLE001
                self.note = f"The password store of this PC did not answer ({type(e).__name__})."
                return ""
        return self._memory[kind]

    def put(self, kind: str, password: str, keep: bool) -> bool:
        """Returns True when the password is in the store of the system."""
        self._memory[kind] = password
        try:
            store = _backend()
            if keep:
                store.set_password(SERVICE, kind, password)
                self.note = ""
                return store.get_password(SERVICE, kind) == password
            if store.get_password(SERVICE, kind) is not None:
                store.delete_password(SERVICE, kind)
        except Exception as e:  # noqa: BLE001
            if keep:
                self.note = f"The password store of this PC cannot be used ({type(e).__name__}). The passwords stay until Resolvent closes."
        return False

    def forget(self) -> None:
        self._memory.clear()
        for kind in KINDS:
            try:
                store = _backend()
                if store.get_password(SERVICE, kind) is not None:
                    store.delete_password(SERVICE, kind)
            except Exception as e:  # noqa: BLE001
                self.note = f"The password store of this PC did not answer ({type(e).__name__})."


def load_setup() -> dict[str, Any]:
    try:
        d = json.loads((folder() / "setup.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    ok = (isinstance(d, dict) and isinstance(d.get("host"), str) and isinstance(d.get("user"), str)
          and isinstance(d.get("fingerprints"), list) and all(isinstance(x, str) for x in d["fingerprints"]) and d["fingerprints"])
    return d if ok else {}


def save_setup(d: dict[str, Any]) -> None:
    folder().mkdir(parents=True, exist_ok=True)
    paths.write_atomic(folder() / "setup.json", json.dumps(d, indent=1))


def remove_setup() -> None:
    (folder() / "setup.json").unlink(missing_ok=True)
