from __future__ import annotations

import os
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import pytest
import pytest_asyncio

from tests.fakenet import Behavior, CertSet, FakeResolver, make_cert_set

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def cert_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("certs")


@pytest.fixture(scope="session")
def real_certs(cert_dir: Path) -> CertSet:
    return make_cert_set(cert_dir, "real", "Fakenet Trusted Test Authority")


@pytest.fixture(scope="session")
def interceptor_certs(cert_dir: Path) -> CertSet:
    return make_cert_set(cert_dir, "interceptor", "Example Antivirus Web Shield Root")


@pytest_asyncio.fixture
async def fake_resolver(real_certs: CertSet) -> AsyncIterator[Callable[..., object]]:
    """Factory: `await fake_resolver(Behavior(...), intercepted=False)` returns started Endpoints."""
    started: list[FakeResolver] = []
    interceptor: dict[str, CertSet] = {}

    async def factory(behavior: Behavior | None = None, intercepted: bool = False,
                      interceptor_set: CertSet | None = None):
        presented = real_certs
        if intercepted:
            assert interceptor_set is not None
            presented = interceptor_set
        resolver = FakeResolver(behavior or Behavior(), presented, real_certs.ca_path)
        started.append(resolver)
        return await resolver.start()

    yield factory
    for resolver in started:
        await resolver.stop()
    interceptor.clear()
