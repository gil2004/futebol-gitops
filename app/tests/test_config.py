import pytest
from pydantic import ValidationError

from futebol.config import DatabaseSettings, WorkerSettings

DB_URL = "postgresql+psycopg://user:pass@db:5432/futebol"


def test_web_so_precisa_da_bd(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOOTBALL_DATA_TOKEN", raising=False)
    monkeypatch.setenv("DATABASE_URL", DB_URL)

    settings = DatabaseSettings(_env_file=None)  # sem token: não falha

    assert str(settings.database_url) == DB_URL


def test_worker_le_variaveis_de_ambiente(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOOTBALL_DATA_TOKEN", "token-secreto")
    monkeypatch.setenv("DATABASE_URL", DB_URL)
    monkeypatch.setenv("COMPETITIONS", "ppl, PL")

    settings = WorkerSettings(_env_file=None)

    assert settings.competition_codes == ["PPL", "PL"]
    assert "token-secreto" not in repr(settings)  # o segredo não aparece


def test_worker_sem_token_falha(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FOOTBALL_DATA_TOKEN", raising=False)
    monkeypatch.setenv("DATABASE_URL", DB_URL)

    with pytest.raises(ValidationError):
        WorkerSettings(_env_file=None)


def test_worker_com_token_vazio_falha(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FOOTBALL_DATA_TOKEN", "   ")
    monkeypatch.setenv("DATABASE_URL", DB_URL)

    with pytest.raises(ValidationError, match="vazio"):
        WorkerSettings(_env_file=None)
