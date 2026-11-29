"""Tabelas da base de dados (modelos SQLAlchemy 2.0)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from futebol.db import Base

# --- Dados de negócio: o que o visitante vê -------------------------------


class Team(Base):
    __tablename__ = "teams"

    # autoincrement=False: o id vem da API, não é gerado pela BD (permite upsert)
    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(100))
    short_name: Mapped[str | None] = mapped_column(String(50))
    tla: Mapped[str | None] = mapped_column(String(3))
    crest_url: Mapped[str | None] = mapped_column(String(255))


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    competition: Mapped[str] = mapped_column(String(10), index=True)
    matchday: Mapped[int | None]
    utc_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[str] = mapped_column(String(20))
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    home_score: Mapped[int | None]  # NULL = ainda não jogado
    away_score: Mapped[int | None]
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    home_team: Mapped[Team] = relationship(foreign_keys=[home_team_id])
    away_team: Mapped[Team] = relationship(foreign_keys=[away_team_id])


class Standing(Base):
    __tablename__ = "standings"

    # Chave composta: cada equipa aparece uma vez por competição
    competition: Mapped[str] = mapped_column(String(10), primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"), primary_key=True)
    position: Mapped[int]
    played_games: Mapped[int]
    won: Mapped[int]
    draw: Mapped[int]
    lost: Mapped[int]
    goals_for: Mapped[int]
    goals_against: Mapped[int]
    goal_difference: Mapped[int]
    points: Mapped[int]
    form: Mapped[str | None] = mapped_column(String(20))

    team: Mapped[Team] = relationship()


# --- Dados operacionais: para monitorização e diagnóstico --------------------


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(primary_key=True)  # este sim, gerado pela BD
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(10), server_default="running")
    error: Mapped[str | None] = mapped_column(Text)
