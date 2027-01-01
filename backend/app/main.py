import asyncio
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import DataError, OperationalError

from . import (
    alerts,
    auth,
    banner,
    catalog,
    checkout,
    crashes,
    delivery,
    firebase,
    live,
    monitoring,
    orders,
    payments,
    refunds,
    reports,
    shops,
    staff,
    upload,
)
from .config import settings
from .db import DB
from .errors import ApiError
from .security import COOKIE

log = logging.getLogger("metrobloom")
docs = settings.env != "production"


@asynccontextmanager
async def lifespan(_: FastAPI):
    stop = threading.Event()
    saver = threading.Thread(target=monitoring.keep_flushing, args=(stop,), daemon=True)
    saver.start()
    yield
    stop.set()
    await asyncio.to_thread(monitoring.flush)


app = FastAPI(title="MetroBloom", lifespan=lifespan, docs_url="/api/docs" if docs else None, redoc_url=None, openapi_url="/api/openapi.json" if docs else None)
api = APIRouter(prefix="/api/v1")


def problem(status: int, code: str, message: str, /, **extra) -> JSONResponse:
    return JSONResponse({"detail": {"code": code, "message": message, **extra}}, status)


def where(request: Request) -> str:
    return f"{request.method} {getattr(request.scope.get('route'), 'path', 'unknown page')}"


@app.exception_handler(ApiError)
def on_api_error(_: Request, e: ApiError):
    return problem(e.status, e.code, e.message, **e.extra)


@app.exception_handler(RequestValidationError)
def on_bad_input(_: Request, e: RequestValidationError):
    fields = {".".join(str(p) for p in x["loc"][1:]): x["msg"].removeprefix("Value error, ") for x in e.errors()}
    return problem(422, "bad_input", "Please check what you entered.", fields=fields)


@app.exception_handler(DataError)
def on_unstorable_input(_: Request, e: DataError):
    return problem(422, "bad_input", "Please check what you entered.")


@app.exception_handler(OperationalError)
def on_database_trouble(request: Request, e: OperationalError):
    log.error("database: %s", e.orig)
    crashes.record("server", e, where(request))
    return problem(503, "busy", "We are busy right now. Please try again in a moment.")


@app.exception_handler(Exception)
def on_crash(request: Request, e: Exception):
    crashes.record("server", e, where(request))
    return problem(500, "server_error", "Something went wrong on our side. Please try again.")


@app.middleware("http")
async def same_site_only(request: Request, call_next):
    """A page on another site must not be able to act with our visitor's login."""
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        origin = request.headers.get("origin")
        wrong = origin is not None and origin != settings.site_origin
        if wrong or (origin is None and COOKIE in request.cookies):
            return problem(403, "bad_origin", "This request did not come from our website.")
    return await call_next(request)


app.middleware("http")(monitoring.count_requests)


@app.get("/healthz")
def healthz(db: DB):
    db.execute(text("SELECT 1"))
    return {"ok": True}


for part in (alerts, firebase, banner, live, crashes, auth, shops, staff, catalog, upload, checkout, payments, orders, delivery, refunds, reports, monitoring):
    api.include_router(part.router)
app.include_router(api)
if settings.env != "production":  # Nginx does this on the server
    app.mount("/media", StaticFiles(directory=settings.media_dir / "public"))
