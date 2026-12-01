"""Formatação para as páginas: datas em hora de Lisboa e 'há quanto tempo'.

A BD guarda tudo em UTC; a conversão para Lisboa acontece só aqui, ao mostrar.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

LISBOA = ZoneInfo("Europe/Lisbon")
MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def dia(valor: datetime) -> str:
    """'7 ago': o dia em Lisboa (um jogo às 23:30 UTC no verão já é dia seguinte)."""
    local = valor.astimezone(LISBOA)
    return f"{local.day} {MESES[local.month - 1]}"


def hora(valor: datetime) -> str:
    """'20:15': a hora em Lisboa (muda sozinha entre horário de verão e de inverno)."""
    return valor.astimezone(LISBOA).strftime("%H:%M")


def ha_quanto(valor: datetime | None, agora: datetime) -> str:
    """Texto do rodapé a partir do último sync com sucesso."""
    if valor is None:
        return "Ainda sem atualizações"
    minutos = int((agora - valor).total_seconds() // 60)
    if minutos < 1:
        return "Atualizado agora mesmo"
    if minutos < 60:
        return f"Atualizado há {minutos} min"
    horas = minutos // 60
    if horas < 24:
        return f"Atualizado há {horas} h"
    dias = horas // 24
    return f"Atualizado há {dias} {'dia' if dias == 1 else 'dias'}"
