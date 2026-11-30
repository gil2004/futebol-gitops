from collections.abc import Callable
from datetime import UTC, datetime

import httpx
import pytest

from futebol.football_api import (
    BASE_URL,
    FootballApiError,
    FootballDataClient,
    RateLimitedError,
    create_http_client,
)

# Dados de exemplo copiados (e encurtados) de respostas reais da API
PORTO = {
    "id": 503,
    "name": "FC Porto",
    "shortName": "Porto",
    "tla": "FCP",
    "crest": "https://crests.football-data.org/503.png",
}
AMADORA = {
    "id": 9136,
    "name": "CF Estrela da Amadora",
    "shortName": "Amadora",
    "tla": "AMA",
    "crest": "https://crests.football-data.org/9136.png",
}
SPORTING = {
    "id": 498,
    "name": "Sporting Clube de Portugal",
    "shortName": "Sporting CP",
    "tla": "SPO",
    "crest": "https://crests.football-data.org/498.png",
}
# "CD " com espaço no fim: vem mesmo assim da API
SANTA_CLARA = {
    "id": 5530,
    "name": "CD Santa Clara",
    "shortName": "Santa Clara",
    "tla": "CD ",
    "crest": "https://crests.football-data.org/5530.png",
}

JOGO_MARCADO = {
    "id": 567382,
    "utcDate": "2026-12-13T20:30:00Z",
    "status": "TIMED",
    "matchday": 14,
    "homeTeam": PORTO,
    "awayTeam": AMADORA,
    "score": {"winner": None, "fullTime": {"home": None, "away": None}},
    "lastUpdated": "2026-11-30T00:20:29Z",
}
JOGO_TERMINADO = {  # jogo e resultado inventados para o teste
    "id": 999001,
    "utcDate": "2026-11-29T18:00:00Z",
    "status": "FINISHED",
    "matchday": 12,
    "homeTeam": SPORTING,
    "awayTeam": SANTA_CLARA,
    "score": {"winner": "HOME_TEAM", "fullTime": {"home": 2, "away": 1}},
    "lastUpdated": "2026-11-29T20:05:00Z",
}


def cliente_com(handler: Callable[[httpx.Request], httpx.Response]) -> FootballDataClient:
    """Cliente cujo 'transporte' é o simulador: nenhum pedido sai do computador."""
    http = httpx.Client(base_url=BASE_URL, transport=httpx.MockTransport(handler))
    return FootballDataClient(http)


def test_jogos_traduzidos_da_api() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v4/competitions/PPL/matches"
        return httpx.Response(200, json={"matches": [JOGO_MARCADO, JOGO_TERMINADO]})

    marcado, terminado = cliente_com(handler).get_matches("PPL")

    assert marcado.home_team.name == "FC Porto"
    assert marcado.utc_date == datetime(2026, 12, 13, 20, 30, tzinfo=UTC)
    assert marcado.home_score is None  # ainda não jogado
    assert terminado.home_score == 2
    assert terminado.away_score == 1
    assert terminado.away_team.tla == "CD"  # o espaço foi limpo
    assert terminado.competition == "PPL"


def test_classificacao_usa_tabela_total() -> None:
    linha = {
        "position": 1,
        "team": PORTO,
        "playedGames": 12,
        "form": None,
        "won": 12,
        "draw": 0,
        "lost": 0,
        "points": 36,
        "goalsFor": 29,
        "goalsAgainst": 5,
        "goalDifference": 24,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"standings": [{"type": "TOTAL", "table": [linha]}]})

    (lider,) = cliente_com(handler).get_standings("PPL")

    assert lider.team.name == "FC Porto"
    assert lider.points == 36
    assert lider.form is None


def test_classificacao_sem_tabela_total_falha() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"standings": [{"type": "HOME", "table": []}]})

    with pytest.raises(FootballApiError):
        cliente_com(handler).get_standings("PPL")


def test_limite_de_pedidos() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"X-RequestCounter-Reset": "40"})

    with pytest.raises(RateLimitedError) as erro:
        cliente_com(handler).get_matches("PPL")

    assert erro.value.retry_after_seconds == 40


def test_acesso_negado() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403)

    with pytest.raises(FootballApiError, match="acesso negado"):
        cliente_com(handler).get_matches("PPL")


def test_falha_de_rede() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("sem rede", request=request)

    with pytest.raises(FootballApiError, match="falha de rede"):
        cliente_com(handler).get_matches("PPL")


def test_resposta_com_formato_inesperado() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"outra_coisa": True})

    with pytest.raises(FootballApiError, match="formato inesperado"):
        cliente_com(handler).get_matches("PPL")


def test_cliente_http_envia_o_token() -> None:
    with create_http_client("token-de-teste") as http:
        assert http.headers["X-Auth-Token"] == "token-de-teste"
        assert str(http.base_url).startswith(BASE_URL)
