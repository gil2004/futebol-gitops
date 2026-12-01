"""Aplicação web (FastAPI): páginas, /healthz e /readyz."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from futebol import queries
from futebol.config import get_settings
from futebol.db import database_is_up, get_session
from futebol.formatting import dia, ha_quanto, hora

PACKAGE_DIR = Path(__file__).parent
COMPETITION = "PPL"  # âmbito da app: só a Primeira Liga

templates = Jinja2Templates(directory=PACKAGE_DIR / "templates")
templates.env.filters["dia"] = dia
templates.env.filters["hora"] = hora

SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Corre uma vez no arranque: valida a configuração (fail fast)."""
    get_settings()
    yield


app = FastAPI(title="Futebol", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=PACKAGE_DIR / "static"), name="static")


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
