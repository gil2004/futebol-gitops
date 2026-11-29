"""Ambiente do Alembic: liga as migrações à configuração e aos modelos da app."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from futebol import models  # noqa: F401  (importar regista as tabelas no Base.metadata)
from futebol.config import get_settings
from futebol.db import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# O URL vem do mesmo sítio que a app usa (DATABASE_URL), nunca do alembic.ini.
# O replace protege passwords com '%', que o ficheiro .ini interpretaria.
config.set_main_option("sqlalchemy.url", str(get_settings().database_url).replace("%", "%%"))

# O que o --autogenerate compara com a BD para saber o que mudou
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Gera o SQL sem ligar à BD (útil para rever o SQL antes de o aplicar)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Liga à BD e aplica as migrações."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
