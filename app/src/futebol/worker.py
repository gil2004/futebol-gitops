"""Worker: vai buscar os dados à football-data.org e grava-os na base de dados.

Corre, faz o trabalho e termina (one-shot). QUANDO corre é decidido fora daqui:
pelo CronJob do Kubernetes (fase 4) ou por ti, em local, com
`docker compose run --rm worker`.

Código de saída: 0 = sucesso, 1 = falha. O Kubernetes usa-o para saber se o job falhou.
"""

import logging
import sys
from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import Engine, delete, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from futebol.config import get_worker_settings
from futebol.db import get_engine
from futebol.football_api import (
    FootballDataClient,
    MatchData,
    StandingData,
    TeamData,
    create_http_client,
)
from futebol.models import Match, Standing, SyncRun, Team

logger = logging.getLogger("futebol.worker")

TEAM_COLUMNS = ("name", "short_name", "tla", "crest_url")
MATCH_COLUMNS = (
    "competition",
    "matchday",
    "utc_date",
    "status",
    "home_team_id",
    "away_team_id",
    "home_score",
    "away_score",
    "last_updated",
)


def run_sync(engine: Engine, client: FootballDataClient, competitions: Sequence[str]) -> bool:
    """Uma execução completa do worker. Devolve True se correu bem."""
    run_id = _start_run(engine)
    try:
        # 1. Pedir TUDO à API primeiro: se falhar aqui, a BD nem é tocada
        matches: list[MatchData] = []
        standings: list[StandingData] = []
        for code in competitions:
            matches.extend(client.get_matches(code))
            standings.extend(client.get_standings(code))

        # 2. Gravar TUDO numa só transação: tudo ou nada
        with Session(engine) as session, session.begin():
            _save(session, matches, standings, competitions)
    except Exception as exc:  # fronteira do worker: qualquer falha fica registada
        logger.exception("sync falhou")
        _finish_run(engine, run_id, "failed", str(exc))
        return False

    _finish_run(engine, run_id, "success", None)
    logger.info("sync ok: %d jogos, %d linhas de classificação", len(matches), len(standings))
    return True


def _start_run(engine: Engine) -> int:
    """Regista o início numa transação PRÓPRIA: fica gravado aconteça o que acontecer."""
    with Session(engine) as session, session.begin():
        run = SyncRun()
        session.add(run)
        session.flush()  # a BD atribui o id
        return run.id


def _finish_run(engine: Engine, run_id: int, status: str, error: str | None) -> None:
    with Session(engine) as session, session.begin():
        session.execute(
            update(SyncRun)
            .where(SyncRun.id == run_id)
            .values(status=status, finished_at=datetime.now(UTC), error=error)
        )


def _save(
    session: Session,
    matches: Sequence[MatchData],
    standings: Sequence[StandingData],
    competitions: Sequence[str],
) -> None:
    # Equipas: todas as que aparecem nos jogos e na classificação, sem repetidos
    teams: dict[int, TeamData] = {}
    for m in matches:
        teams[m.home_team.id] = m.home_team
        teams[m.away_team.id] = m.away_team
    for s in standings:
        teams[s.team.id] = s.team

    # Upsert: "se o id já existe, atualiza; se não, cria" → idempotente
    if teams:
        stmt = insert(Team).values(
            [
                {
                    "id": t.id,
                    "name": t.name,
                    "short_name": t.short_name,
                    "tla": t.tla,
                    "crest_url": t.crest_url,
                }
                for t in teams.values()
            ]
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[Team.id],
                set_={c: stmt.excluded[c] for c in TEAM_COLUMNS},
            )
        )

    if matches:
        stmt = insert(Match).values(
            [
                {
                    "id": m.id,
                    "competition": m.competition,
                    "matchday": m.matchday,
                    "utc_date": m.utc_date,
                    "status": m.status,
                    "home_team_id": m.home_team.id,
                    "away_team_id": m.away_team.id,
                    "home_score": m.home_score,
                    "away_score": m.away_score,
                    "last_updated": m.last_updated,
                }
                for m in matches
            ]
        )
        session.execute(
            stmt.on_conflict_do_update(
                index_elements=[Match.id],
                set_={c: stmt.excluded[c] for c in MATCH_COLUMNS},
            )
        )

    # Classificação: é sempre a "fotografia" atual, por isso substitui-se por inteiro
    session.execute(delete(Standing).where(Standing.competition.in_(competitions)))
    if standings:
        session.execute(
            insert(Standing).values(
                [
                    {
                        "competition": s.competition,
                        "team_id": s.team.id,
                        "position": s.position,
                        "played_games": s.played_games,
                        "won": s.won,
                        "draw": s.draw,
                        "lost": s.lost,
                        "goals_for": s.goals_for,
                        "goals_against": s.goals_against,
                        "goal_difference": s.goal_difference,
                        "points": s.points,
                        "form": s.form,
                    }
                    for s in standings
                ]
            )
        )


def main() -> int:
    settings = get_worker_settings()
    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    with create_http_client(settings.football_data_token.get_secret_value()) as http:
        ok = run_sync(get_engine(), FootballDataClient(http), settings.competition_codes)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
