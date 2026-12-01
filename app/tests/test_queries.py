from datetime import UTC, datetime

from sqlalchemy import Engine
from sqlalchemy.orm import Session

from futebol import queries
from futebol.models import Match, Standing, SyncRun, Team


def dia(d: int, hora: int = 20) -> datetime:
    return datetime(2026, 12, d, hora, 0, tzinfo=UTC)


def preparar(engine: Engine) -> None:
    with Session(engine) as s, s.begin():
        s.add_all([Team(id=1, name="FC Porto"), Team(id=2, name="SL Benfica")])
        s.flush()
        s.add_all(
            [
                Match(
                    id=10,
                    competition="PPL",
                    utc_date=dia(1),
                    status="FINISHED",
                    home_team_id=1,
                    away_team_id=2,
                    home_score=1,
                    away_score=0,
                    last_updated=dia(1),
                ),
                Match(
                    id=11,
                    competition="PPL",
                    utc_date=dia(5),
                    status="FINISHED",
                    home_team_id=2,
                    away_team_id=1,
                    home_score=2,
                    away_score=2,
                    last_updated=dia(5),
                ),
                Match(
                    id=12,
                    competition="PPL",
                    utc_date=dia(20),
                    status="TIMED",
                    home_team_id=1,
                    away_team_id=2,
                    last_updated=dia(5),
                ),
                Match(
                    id=13,
                    competition="PPL",
                    utc_date=dia(15, 0),
                    status="SCHEDULED",
                    home_team_id=2,
                    away_team_id=1,
                    last_updated=dia(5),
                ),
                Match(
                    id=14,
                    competition="PL",
                    utc_date=dia(3),
                    status="FINISHED",  # outra liga
                    home_team_id=1,
                    away_team_id=2,
                    home_score=0,
                    away_score=0,
                    last_updated=dia(3),
                ),
            ]
        )
        s.add_all(
            [
                Standing(
                    competition="PPL",
                    team_id=2,
                    position=2,
                    played_games=2,
                    won=0,
                    draw=1,
                    lost=1,
                    goals_for=2,
                    goals_against=3,
                    goal_difference=-1,
                    points=1,
                ),
                Standing(
                    competition="PPL",
                    team_id=1,
                    position=1,
                    played_games=2,
                    won=1,
                    draw=1,
                    lost=0,
                    goals_for=3,
                    goals_against=2,
                    goal_difference=1,
                    points=4,
                ),
            ]
        )
        s.add_all(
            [
                SyncRun(status="success", finished_at=dia(5, 10)),
                SyncRun(status="failed", finished_at=dia(5, 11), error="limite"),
            ]
        )


def test_ultimos_resultados_mais_recente_primeiro(engine: Engine) -> None:
    preparar(engine)
    with Session(engine) as s:
        jogos = queries.latest_results(s, "PPL")
        assert [j.id for j in jogos] == [11, 10]  # sem o 14 (outra liga)
        assert jogos[0].home_team.name == "SL Benfica"  # equipas já carregadas


def test_proximos_jogos_por_data(engine: Engine) -> None:
    preparar(engine)
    with Session(engine) as s:
        assert [j.id for j in queries.upcoming_matches(s, "PPL")] == [13, 12]


def test_classificacao_ordenada(engine: Engine) -> None:
    preparar(engine)
    with Session(engine) as s:
        assert [r.team.name for r in queries.standings(s, "PPL")] == ["FC Porto", "SL Benfica"]


def test_ultimo_sync_ignora_falhas(engine: Engine) -> None:
    preparar(engine)
    with Session(engine) as s:
        assert queries.last_successful_sync(s) == dia(5, 10)


def test_sem_dados(engine: Engine) -> None:
    with Session(engine) as s:
        assert queries.latest_results(s, "PPL") == []
        assert queries.last_successful_sync(s) is None
