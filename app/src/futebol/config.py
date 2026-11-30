"""Configuração da aplicação, lida de variáveis de ambiente (12-Factor App).

Menor privilégio: cada parte da app só pede o que precisa.
- web e migrate: DatabaseSettings (só a BD)
- worker: WorkerSettings (BD + token da API + competições)
"""

from functools import lru_cache
from typing import Literal

from pydantic import PostgresDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """O que a web e as migrações precisam: só a ligação à BD."""

    model_config = SettingsConfigDict(
        # Em local lê o .env (na raiz ou na pasta app/). Em containers não há .env:
        # as variáveis vêm do docker-compose, do Kubernetes ou do Secrets Manager.
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: PostgresDsn
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


class WorkerSettings(DatabaseSettings):
    """O worker precisa também do token da API e das competições."""

    # SecretStr esconde o valor em logs e mensagens de erro (aparece '**********').
    football_data_token: SecretStr
    competitions: str = "PPL"

    @field_validator("football_data_token")
    @classmethod
    def token_nao_vazio(cls, value: SecretStr) -> SecretStr:
        """Fail fast: um FOOTBALL_DATA_TOKEN= vazio no .env é um erro, não um token."""
        if not value.get_secret_value().strip():
            raise ValueError("FOOTBALL_DATA_TOKEN está vazio")
        return value

    @property
    def competition_codes(self) -> list[str]:
        """'ppl, PL' -> ['PPL', 'PL']."""
        return [c.strip().upper() for c in self.competitions.split(",") if c.strip()]


@lru_cache
def get_settings() -> DatabaseSettings:
    """Configuração da web e das migrações (lida uma única vez)."""
    return DatabaseSettings()


@lru_cache
def get_worker_settings() -> WorkerSettings:
    """Configuração do worker (lida uma única vez)."""
    return WorkerSettings()
