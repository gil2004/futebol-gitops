from collections.abc import Iterator
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from futebol.db import get_session
from futebol.models import Match, Standing, Team
from futebol.web import app

QUANDO = datetime(2026, 12, 13, 20, 30, tzinfo=UTC)


@pytest.fixture
def cliente(engine: Engine) -> Iterator[TestClient]:
    """A app a usar o PostgreSQL de teste em vez da BD 'a sério'."""

    def sessao_de_teste() -> Iterator[Session]:
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_session] = sessao_de_teste
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_paginas_com_bd_vazia(cliente: TestClient) -> None:
    assert "Ainda não há resultados" in cliente.get("/").text
    assert "ainda não está disponível" in cliente.get("/classificacao").text


def test_paginas_com_dados(engine: Engine, cliente: TestClient) -> None:
    with Session(engine) as s, s.begin():
        s.add_all(
            [
                Team(id=1, name="FC Porto", short_name="Porto"),
                Team(id=2, name="CF Estrela da Amadora", short_name="Amadora"),
            ]
        )
        s.flush()
        s.add(
            Match(
                id=1,
                competition="PPL",
                utc_date=QUANDO,
                status="TIMED",
                home_team_id=1,
                away_team_id=2,
                last_updated=QUANDO,
            )
        )
        s.add(
            Standing(
                competition="PPL",
                team_id=1,
                position=1,
                played_games=12,
                won=12,
                draw=0,
                lost=0,
                goals_for=29,
                goals_against=5,
                goal_difference=24,
                points=36,
            )
        )

    pagina = cliente.get("/").text
    assert "Porto" in pagina
    assert "13 dez" in pagina
    assert "20:30" in pagina

    tabela = cliente.get("/classificacao").text
    assert "+24" in tabela
    assert "36" in tabela


def test_css_servido_pela_app(cliente: TestClient) -> None:
    resposta = cliente.get("/static/pico.min.css")
    assert resposta.status_code == 200
    assert "text/css" in resposta.headers["content-type"]
