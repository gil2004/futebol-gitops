from datetime import UTC, datetime

from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from futebol.football_api import (
    FootballDataClient,
    MatchData,
    RateLimitedError,
    StandingData,
    TeamData,
)
from futebol.models import Match, Standing, SyncRun, Team
from futebol.worker import run_sync

PORTO = TeamData(503, "FC Porto", "Porto", "FCP", None)
SPORTING = TeamData(498, "Sporting Clube de Portugal", "Sporting CP", "SPO", None)
BENFICA = TeamData(1903, "Sport Lisboa e Benfica", "SL Benfica", "BEN", None)
AGORA = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def jogo(
    id_: int, casa: TeamData, fora: TeamData, golos: tuple[int, int] | None = None
) -> MatchData:
    return MatchData(
        id=id_,
        competition="PPL",
        matchday=13,
        utc_date=AGORA,
        status="FINISHED" if golos else "TIMED",
        home_team=casa,
        away_team=fora,
        home_score=golos[0] if golos else None,
        away_score=golos[1] if golos else None,
        last_updated=AGORA,
    )


def linha(equipa: TeamData, posicao: int, pontos: int) -> StandingData:
    return StandingData(
        competition="PPL",
        team=equipa,
        position=posicao,
        played_games=12,
        won=0,
        draw=0,
        lost=0,
        goals_for=0,
        goals_against=0,
        goal_difference=0,
        points=pontos,
        form=None,
    )


class ClienteFalso(FootballDataClient):
    """Substitui a API: devolve dados prontos (ou um erro), sem pedidos HTTP."""

    def __init__(
        self, jogos: list[MatchData], tabela: list[StandingData], erro: Exception | None = None
    ) -> None:
        self.jogos = jogos
        self.tabela = tabela
        self.erro = erro

    def get_matches(self, competition: str) -> list[MatchData]:
        if self.erro:
            raise self.erro
        return self.jogos

    def get_standings(self, competition: str) -> list[StandingData]:
        return self.tabela


def test_sync_grava_jogos_equipas_e_classificacao(engine: Engine) -> None:
    cliente = ClienteFalso(
        [jogo(1, PORTO, SPORTING), jogo(2, BENFICA, PORTO, (2, 1))],
        [linha(PORTO, 1, 36)],
    )

    assert run_sync(engine, cliente, ["PPL"]) is True

    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(Team)) == 3
        assert s.scalar(select(func.count()).select_from(Match)) == 2
        assert s.scalar(select(func.count()).select_from(Standing)) == 1
        run = s.scalars(select(SyncRun)).one()
        assert run.status == "success"
        assert run.finished_at is not None
        assert run.error is None


def test_sync_repetido_atualiza_sem_duplicar(engine: Engine) -> None:
    run_sync(engine, ClienteFalso([jogo(1, PORTO, SPORTING)], []), ["PPL"])
    run_sync(engine, ClienteFalso([jogo(1, PORTO, SPORTING, (3, 0))], []), ["PPL"])

    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(Match)) == 1  # não duplicou
        match = s.get(Match, 1)
        assert match is not None
        assert match.home_score == 3  # atualizou o resultado
        assert match.status == "FINISHED"
        assert s.scalar(select(func.count()).select_from(SyncRun)) == 2


def test_classificacao_e_substituida(engine: Engine) -> None:
    run_sync(engine, ClienteFalso([], [linha(PORTO, 1, 36), linha(SPORTING, 2, 30)]), ["PPL"])
    run_sync(engine, ClienteFalso([], [linha(SPORTING, 1, 39)]), ["PPL"])

    with Session(engine) as s:
        linhas = s.scalars(select(Standing)).all()
        assert [(r.team_id, r.position) for r in linhas] == [(498, 1)]


def test_falha_da_api_fica_registada(engine: Engine) -> None:
    cliente = ClienteFalso([], [], erro=RateLimitedError(40))

    assert run_sync(engine, cliente, ["PPL"]) is False

    with Session(engine) as s:
        run = s.scalars(select(SyncRun)).one()
        assert run.status == "failed"
        assert run.error is not None
        assert "limite" in run.error
        assert s.scalar(select(func.count()).select_from(Match)) == 0  # BD intacta
