import pytest
from fastapi.testclient import TestClient

from futebol.web import app

client = TestClient(app)


def test_healthz_responde_ok() -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_ok_quando_bd_responde(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("futebol.web.database_is_up", lambda: True)

    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readyz_503_quando_bd_em_baixo(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("futebol.web.database_is_up", lambda: False)

    response = client.get("/readyz")

    assert response.status_code == 503


def test_cabecalhos_de_seguranca() -> None:
    response = client.get("/healthz")

    assert "default-src 'self'" in response.headers["Content-Security-Policy"]
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "Strict-Transport-Security" not in response.headers  # HSTS só nos servidores


def test_documentacao_da_api_desligada() -> None:
    assert client.get("/docs").status_code == 404
    assert client.get("/openapi.json").status_code == 404


def test_metrics_formato_prometheus(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("futebol.web._last_sync_timestamp", lambda: 1764590400.0)
    client.get("/healthz")

    response = client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]
    assert 'http_requests_total{method="GET",route="/healthz",status="200"}' in response.text
    assert "futebol_last_successful_sync_timestamp_seconds" in response.text


def test_rotas_desconhecidas_nao_criam_series_novas() -> None:
    client.get("/nao-existe-123")

    response = client.get("/metrics")

    assert "/nao-existe-123" not in response.text  # agrupado em route="outra"
