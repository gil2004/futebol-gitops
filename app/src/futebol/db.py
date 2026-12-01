"""Ligação ao PostgreSQL (SQLAlchemy 2.0)."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session

from futebol.config import get_settings

# Nomes previsíveis para chaves e índices: o Alembic precisa deles para
# conseguir alterar ou apagar constraints em migrações futuras.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Classe-mãe de todos os modelos (tabelas)."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


@lru_cache
def get_engine() -> Engine:
    """Cria o engine (pool de ligações) uma única vez, só quando é preciso."""
    return create_engine(
        str(get_settings().database_url),
        pool_pre_ping=True,  # testa a ligação antes de a usar (a BD pode ter reiniciado)
        connect_args={"connect_timeout": 3},  # não ficar pendurado se a BD não responder
    )


def database_is_up() -> bool:
    """Readiness: a BD responde a um SELECT 1?"""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return False
    return True


def get_session() -> Iterator[Session]:
    """Uma sessão por pedido HTTP; fechada no fim (dependência do FastAPI)."""
    with Session(get_engine()) as session:
        yield session
