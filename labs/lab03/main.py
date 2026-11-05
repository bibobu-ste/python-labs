import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from shared import student

from . import config
from .database import initialize_database
from .repository import ConflictError, NotFoundError
from .routers import categories, records

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    yield


app = FastAPI(
    title="Облік часу опрацювання повідомлень",
    description=(
        f"{config.DOMAIN}. value — тривалість у **хвилинах** (>= 0, без верхньої "
        f"межі). Категорії: джерело повідомлення (siem, helpdesk, monitoring). "
        f"Довідковий поріг: {config.THRESHOLD} хв."
    ),
    lifespan=lifespan,
)
app.include_router(categories.router)
app.include_router(records.router)


@app.exception_handler(NotFoundError)
def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=404)


@app.exception_handler(ConflictError)
def _conflict(_: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(sqlite3.Error)
def _db_error(_: Request, exc: sqlite3.Error) -> JSONResponse:
    logger.exception("Помилка бази даних", exc_info=exc)
    return JSONResponse({"detail": "Внутрішня помилка сервера"}, status_code=500)


@app.get("/ping", tags=["service"], summary="Перевірка доступності")
def ping() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/student", tags=["service"], summary="Дані студента")
def get_student() -> dict[str, str | int]:
    return {
        "student_name": student.STUDENT_NAME,
        "group_name": student.GROUP_NAME,
        "variant_number": student.VARIANT_NUMBER,
    }
