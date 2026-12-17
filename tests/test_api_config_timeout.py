"""A configuration load that hangs must not hang the API (every endpoint waits on it)."""

from __future__ import annotations

import asyncio
import time

import pytest
from fastapi import HTTPException

import app.api.main as api_main
from app.api.main import create_app
from app.config import store
from tests.conftest import make_settings


async def test_hanging_config_load_falls_back_or_fails_fast(monkeypatch):
    monkeypatch.setattr(api_main, "CONFIG_LOAD_TIMEOUT_SECONDS", 0.2)
    monkeypatch.setattr(api_main, "CONFIG_CACHE_SECONDS", 0.0)
    settings = make_settings()
    good = store.single_experiment(settings)
    hang = asyncio.Event()

    async def load_configuration(db, base):
        if hang.is_set():
            await asyncio.sleep(3600)  # a query on a dead connection
        return good

    monkeypatch.setattr(store, "load_configuration", load_configuration)
    app = create_app(settings, db=object())
    load_config = app.state.load_config

    # Nothing cached yet: a clear 503 instead of waiting forever.
    hang.set()
    with pytest.raises(HTTPException) as err:
        await load_config(None)
    assert err.value.status_code == 503

    hang.clear()
    assert await load_config(None) is good

    # Cached: reads get the last configuration quickly, and the lock is free for the next caller.
    hang.set()
    t = time.monotonic()
    results = await asyncio.gather(*(load_config(None) for _ in range(3)))
    assert all(r is good for r in results)
    assert time.monotonic() - t < 2
    # A fresh load (config page, saves) must not act on stale values.
    with pytest.raises(HTTPException):
        await load_config(None, fresh=True)
