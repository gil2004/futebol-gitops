"""Cliente da API football-data.org (v4).

Sabe COMO falar com a API: endereço, autenticação, tradução dos campos e erros.
Não decide QUANDO nem o que fazer com os dados: isso é o trabalho do worker.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

BASE_URL = "https://api.football-data.org/v4"


# --- Erros ----------------------------------------------------------------


class FootballApiError(Exception):
    """Erro ao falar com a football-data.org."""


class RateLimitedError(FootballApiError):
    """A API respondeu 429: demasiados pedidos neste minuto."""

    def __init__(self, retry_after_seconds: int | None) -> None:
        super().__init__(f"limite de pedidos atingido (repetir daqui a {retry_after_seconds} s)")
        self.retry_after_seconds = retry_after_seconds


# --- Dados já traduzidos (o resto da app nunca vê o formato da API) ----------


@dataclass(frozen=True)
class TeamData:
    id: int
    name: str
    short_name: str | None
    tla: str | None
    crest_url: str | None


@dataclass(frozen=True)
class MatchData:
    id: int
    competition: str
    matchday: int | None
    utc_date: datetime
    status: str
    home_team: TeamData
    away_team: TeamData
    home_score: int | None
    away_score: int | None
    last_updated: datetime


@dataclass(frozen=True)
class StandingData:
    competition: str
    team: TeamData
    position: int
    played_games: int
    won: int
    draw: int
    lost: int
    goals_for: int
    goals_against: int
    goal_difference: int
    points: int
    form: str | None


# --- Cliente ----------------------------------------------------------------


def create_http_client(token: str, timeout_seconds: float = 10.0) -> httpx.Client:
    """O httpx.Client 'a sério': endereço base, token e timeout."""
    return httpx.Client(
        base_url=BASE_URL,
        headers={"X-Auth-Token": token},
        timeout=timeout_seconds,
    )


class FootballDataClient:
    """Recebe o httpx.Client de fora: em produção o real, nos testes um falso."""

    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def get_matches(self, competition: str) -> list[MatchData]:
        data = self._get(f"/competitions/{competition}/matches")
        try:
            return [_parse_match(raw, competition) for raw in data["matches"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise FootballApiError(
                f"{competition}: formato inesperado nos jogos ({exc!r})"
            ) from exc

    def get_standings(self, competition: str) -> list[StandingData]:
        data = self._get(f"/competitions/{competition}/standings")
        try:
            total = next((s for s in data["standings"] if s["type"] == "TOTAL"), None)
            if total is None:
                raise FootballApiError(f"{competition}: a resposta não tem a tabela TOTAL")
            return [_parse_standing(row, competition) for row in total["table"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise FootballApiError(
                f"{competition}: formato inesperado na classificação ({exc!r})"
            ) from exc

    def _get(self, path: str) -> dict[str, Any]:
        try:
            response = self._http.get(path)
        except httpx.HTTPError as exc:  # sem rede, DNS, timeout…
            raise FootballApiError(f"{path}: falha de rede ({exc})") from exc

        if response.status_code == 429:
            reset = response.headers.get("X-RequestCounter-Reset", "")
            raise RateLimitedError(int(reset) if reset.isdigit() else None)
        if response.status_code == 403:
            raise FootballApiError(f"{path}: acesso negado (token inválido ou fora do plano)")
        if response.status_code != 200:
            raise FootballApiError(f"{path}: resposta inesperada {response.status_code}")

        body: dict[str, Any] = response.json()
        return body


# --- Tradução: formato da API (camelCase) → formato da app (snake_case) -------


def _text(value: Any) -> str | None:
    """Limpa espaços à volta ('CD ' → 'CD'); texto vazio passa a None."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _parse_team(raw: dict[str, Any]) -> TeamData:
    return TeamData(
        id=int(raw["id"]),
        name=str(raw["name"]).strip(),
        short_name=_text(raw.get("shortName")),
        tla=_text(raw.get("tla")),
        crest_url=_text(raw.get("crest")),
    )


def _parse_match(raw: dict[str, Any], competition: str) -> MatchData:
    full_time = raw["score"]["fullTime"]
    return MatchData(
        id=int(raw["id"]),
        competition=competition,
        matchday=raw.get("matchday"),
        utc_date=datetime.fromisoformat(raw["utcDate"]),
        status=str(raw["status"]),
        home_team=_parse_team(raw["homeTeam"]),
        away_team=_parse_team(raw["awayTeam"]),
        home_score=full_time.get("home"),
        away_score=full_time.get("away"),
        last_updated=datetime.fromisoformat(raw["lastUpdated"]),
    )


def _parse_standing(raw: dict[str, Any], competition: str) -> StandingData:
    return StandingData(
        competition=competition,
        team=_parse_team(raw["team"]),
        position=int(raw["position"]),
        played_games=int(raw["playedGames"]),
        won=int(raw["won"]),
        draw=int(raw["draw"]),
        lost=int(raw["lost"]),
        goals_for=int(raw["goalsFor"]),
        goals_against=int(raw["goalsAgainst"]),
        goal_difference=int(raw["goalDifference"]),
        points=int(raw["points"]),
        form=_text(raw.get("form")),
    )
