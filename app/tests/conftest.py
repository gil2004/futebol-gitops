"""Fixtures partilhadas: um PostgreSQL verdadeiro e descartável (Testcontainers)."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Engine, create_engine, text
from testcontainers.community.postgres import PostgresContainer

from futebol import models  # noqa: F401  (regista as tabelas no Base.metadata)
from futebol.db import Base


@pytest.fixture(scope="session")
def pg_engine() -> Iterator[Engine]:
    """Arranca UM container PostgreSQL para toda a sessão de testes e apaga-o no fim."""
    with PostgresContainer("postgres:17", driver="psycopg") as postgres:
        engine = create_engine(postgres.get_connection_url())
        Base.metadata.create_all(engine)
        yield engine
        engine.dispose()


@pytest.fixture
def engine(pg_engine: Engine) -> Engine:
    """Cada teste começa com as tabelas vazias."""
    with pg_engine.begin() as connection:
        connection.execute(
            text("TRUNCATE sync_runs, standings, matches, teams RESTART IDENTITY CASCADE")
        )
    return pg_engine
