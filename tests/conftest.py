"""Fixtures: the synthetic cartridge, and the real one if it is here."""

from pathlib import Path

import pytest

import cartridge
from tools.dubcrt import Dubcrt

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def crt_path(tmp_path_factory):
    path = tmp_path_factory.mktemp("crt") / "synthetic.crt"
    path.write_bytes(cartridge.image())
    return path


@pytest.fixture(name="booted", scope="session")
def _booted():
    session = Dubcrt(cartridge.image())
    session.boot()
    return session


@pytest.fixture
def title(booted):
    """The synthetic cartridge at its title."""
    return booted.clone()


@pytest.fixture(scope="session")
def real_crt():
    path = ROOT / "dubcrt.crt"
    if not path.exists():
        pytest.skip("dubcrt.crt is not here")
    return path
