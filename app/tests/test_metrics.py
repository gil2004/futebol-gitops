import math
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from futebol import web
from futebol.models import SyncRun

QUANDO = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)


def test_ultimo_sync_em_unix_time(engine: Engine, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("futebol.web.get_engine", lambda: engine)

    assert web._last_sync_timestamp() == 0.0  # nunca houve sync

    with Session(engine) as s, s.begin():
        s.add(SyncRun(status="failed", finished_at=QUANDO, error="x"))
        s.add(SyncRun(status="success", finished_at=QUANDO))

    assert web._last_sync_timestamp() == QUANDO.timestamp()


def test_bd_em_baixo_da_nan(monkeypatch: pytest.MonkeyPatch) -> None:
    def rebenta() -> Engine:
        raise RuntimeError("BD em baixo")

    monkeypatch.setattr("futebol.web.get_engine", rebenta)

    assert math.isnan(web._last_sync_timestamp())
