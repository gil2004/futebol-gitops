"""Aplicação web (FastAPI): páginas, /healthz e /readyz."""

import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy.orm import Session

from futebol import queries
from futebol.config import get_settings
from futebol.db import database_is_up, get_engine, get_session
from futebol.formatting import dia, ha_quanto, hora

PACKAGE_DIR = Path(__file__).parent
COMPETITION = "PPL"  # âmbito da app: só a Primeira Liga

templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
templates.env.filters["dia"] = dia
templates.env.filters["hora"] = hora

SessionDep = Annotated[Session, Depends(get_session)]

# Instruções de segurança enviadas ao browser em TODAS as respostas.
# img-src aceita "data:" porque o Pico.css desenha alguns ícones com SVG embutido.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; base-uri 'self'; "
        "form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


# --- Métricas Prometheus -----------------------------------------------------

REQUESTS = Counter("http_requests_total", "Pedidos HTTP recebidos", ["method", "route", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds", "Duração dos pedidos HTTP", ["method", "route"]
)
LAST_SYNC = Gauge(
    "futebol_last_successful_sync_timestamp_seconds",
    "Fim do último sync do worker com sucesso (Unix time; 0 = nunca houve)",
)


def _last_sync_timestamp() -> float:
    """Lido da BD no momento em que o Prometheus pede as métricas."""
    try:
        with Session(get_engine()) as session:
            last = queries.last_successful_sync(session)
    except Exception:  # BD em baixo: a métrica fica "sem valor" em vez de rebentar o /metrics
        return float("nan")
    return last.timestamp() if last else 0.0


# lambda: procura a função no momento da chamada (permite trocá-la nos testes)
LAST_SYNC.set_function(lambda: _last_sync_timestamp())


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Corre uma vez no arranque: valida a configuração (fail fast)."""
    get_settings()
    yield


app = FastAPI(
    title="Futebol",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=None,  # sem documentação pública da API: menos superfície de ataque
    redoc_url=None,
    openapi_url=None,
)
app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")


@app.middleware("http")
async def security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Acrescenta os cabeçalhos de segurança a todas as respostas."""
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


@app.middleware("http")
async def http_metrics(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Conta os pedidos e mede quanto demoram."""
    start = time.perf_counter()
    response = await call_next(request)
    # O MOLDE da rota ("/classificacao"), nunca o caminho pedido: evita cardinalidade infinita
    route = request.scope.get("route")
    path = getattr(route, "path", "outra")
    LATENCY.labels(request.method, path).observe(time.perf_counter() - start)
    REQUESTS.labels(request.method, path, str(response.status_code)).inc()
    return response


@app.get("/", response_class=HTMLResponse)
def index(request: Request, session: SessionDep) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "active": "jogos",
            "resultados": queries.latest_results(session, COMPETITION),
            "proximos": queries.upcoming_matches(session, COMPETITION),
            "atualizado": ha_quanto(queries.last_successful_sync(session), datetime.now(UTC)),
        },
    )


@app.get("/classificacao", response_class=HTMLResponse)
def classificacao(request: Request, session: SessionDep) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "classificacao.html",
        {
            "active": "classificacao",
            "tabela": queries.standings(session, COMPETITION),
            "atualizado": ha_quanto(queries.last_successful_sync(session), datetime.now(UTC)),
        },
    )


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """Liveness: o processo está vivo? Não verifica a BD de propósito."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness: a app consegue trabalhar? Verifica a ligação à BD."""
    if database_is_up():
        return JSONResponse({"status": "ok"})
    return JSONResponse({"status": "database unavailable"}, status_code=503)


@app.get("/metrics")
def metrics() -> Response:
    """Métricas para o Prometheus. Bloqueado no nginx: só acessível por dentro da rede."""
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
