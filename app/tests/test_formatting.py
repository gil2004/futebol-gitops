from datetime import UTC, datetime

from futebol.formatting import dia, ha_quanto, hora


def test_hora_de_verao_e_de_inverno() -> None:
    assert hora(datetime(2026, 8, 7, 19, 15, tzinfo=UTC)) == "20:15"  # verão: UTC+1
    assert hora(datetime(2026, 12, 13, 20, 30, tzinfo=UTC)) == "20:30"  # inverno: UTC+0


def test_dia_em_lisboa_passa_a_meia_noite() -> None:
    assert dia(datetime(2026, 8, 7, 23, 30, tzinfo=UTC)) == "8 ago"  # 00:30 em Lisboa


def test_ha_quanto() -> None:
    agora = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    assert ha_quanto(None, agora) == "Ainda sem atualizações"
    assert ha_quanto(datetime(2026, 12, 1, 11, 48, tzinfo=UTC), agora) == "Atualizado há 12 min"
    assert ha_quanto(datetime(2026, 12, 1, 9, 0, tzinfo=UTC), agora) == "Atualizado há 3 h"
    assert ha_quanto(datetime(2026, 11, 30, 11, 0, tzinfo=UTC), agora) == "Atualizado há 1 dia"
