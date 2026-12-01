"""Consultas usadas pelas páginas. Só leitura: quem escreve é o worker."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from futebol.models import Match, Standing, SyncRun

FINISHED = "FINISHED"
UPCOMING = ("SCHEDULED", "TIMED")


def latest_results(session: Session, competition: str, limit: int = 9) -> Sequence[Match]:
    """Jogos terminados, do mais recente para o mais antigo."""
    stmt = (
        select(Match)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .where(Match.competition == competition, Match.status == FINISHED)
        .order_by(Match.utc_date.desc())
        .limit(limit)
    )
    return session.scalars(stmt).all()


def upcoming_matches(session: Session, competition: str, limit: int = 9) -> Sequence[Match]:
    """Próximos jogos por DATA (não por jornada: há jogos adiados fora de ordem)."""
    stmt = (
        select(Match)
        .options(joinedload(Match.home_team), joinedload(Match.away_team))
        .where(Match.competition == competition, Match.status.in_(UPCOMING))
        .order_by(Match.utc_date.asc())
        .limit(limit)
    )
    return session.scalars(stmt).all()


def standings(session: Session, competition: str) -> Sequence[Standing]:
    """A tabela classificativa, do 1.º ao último."""
    stmt = (
        select(Standing)
        .options(joinedload(Standing.team))
        .where(Standing.competition == competition)
        .order_by(Standing.position)
    )
    return session.scalars(stmt).all()


def last_successful_sync(session: Session) -> datetime | None:
    """Quando terminou a última execução do worker que correu bem (None = nunca)."""
    stmt = (
        select(SyncRun.finished_at)
        .where(SyncRun.status == "success")
        .order_by(SyncRun.finished_at.desc())
        .limit(1)
    )
    return session.scalar(stmt)
