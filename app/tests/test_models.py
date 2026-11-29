from datetime import UTC, datetime

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from futebol.db import Base
from futebol.models import Match, Team


def test_jogo_liga_as_equipas() -> None:
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)  # só nos testes; nos ambientes reais é o Alembic

    with Session(engine) as session:
        session.add_all([Team(id=1, name="Benfica"), Team(id=2, name="FC Porto")])
        session.add(
            Match(
                id=100,
                competition="PPL",
                utc_date=datetime(2026, 11, 29, 20, 30, tzinfo=UTC),
                status="SCHEDULED",
                home_team_id=1,
                away_team_id=2,
                last_updated=datetime.now(UTC),
            )
        )
        session.commit()

        match = session.scalars(select(Match)).one()

        assert match.home_team.name == "Benfica"
        assert match.away_team.name == "FC Porto"
        assert match.home_score is None  # ainda não jogado
