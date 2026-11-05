"""Маршрути записів."""

from typing import Annotated

from fastapi import APIRouter, Body, Path, Query, Response, status

from .. import repository
from ..schemas import RecordCreate, RecordRead, RecordReplace, Status

router = APIRouter(prefix="/records", tags=["records"])

E404 = {404: {"description": "Запис або категорію не знайдено"}}
E409 = {409: {"description": "Дублікат code"}}
RecordId = Annotated[int, Path(gt=0, description="ID запису")]


@router.get("", response_model=list[RecordRead], summary="Список записів")
def list_records(
    category_id: Annotated[int | None, Query(gt=0, description="Категорія")] = None,
    status: Annotated[Status | None, Query(description="Статус")] = None,
    min_value: Annotated[
        float | None,
        Query(ge=0, allow_inf_nan=False, description="value >= min_value (хв)"),
    ] = None,
    q: Annotated[
        str | None,
        Query(min_length=1, max_length=120, description="Підрядок у title"),
    ] = None,
    limit: Annotated[int, Query(ge=1, le=100, description="Макс. записів")] = 20,
    offset: Annotated[int, Query(ge=0, description="Скільки пропустити")] = 0,
) -> list[dict]:
    """Записи з фільтрами (AND), сортування за id."""
    return repository.list_records(category_id, status, min_value, q, limit, offset)


@router.post(
    "/bulk",
    response_model=list[RecordRead],
    status_code=status.HTTP_201_CREATED,
    summary="Пакетне створення (атомарно)",
    responses={**E404, **E409},
)
def create_bulk(
    body: Annotated[list[RecordCreate], Body(min_length=1, max_length=100)],
) -> list[dict]:
    """Створити 1–100 записів в одній транзакції."""
    return repository.create_records_bulk([r.model_dump() for r in body])


@router.post(
    "",
    response_model=RecordRead,
    status_code=status.HTTP_201_CREATED,
    summary="Створити запис",
    responses={**E404, **E409},
)
def create_record(body: RecordCreate) -> dict:
    """Створити запис."""
    return repository.create_record(body.model_dump())


@router.get(
    "/{record_id}", response_model=RecordRead, summary="Запис за id", responses=E404
)
def get_record(record_id: RecordId) -> dict:
    """Один запис."""
    return repository.get_record(record_id)


@router.put(
    "/{record_id}",
    response_model=RecordRead,
    summary="Замінити запис",
    responses={**E404, **E409},
)
def replace_record(record_id: RecordId, body: RecordReplace) -> dict:
    """Повна заміна змінюваних полів."""
    return repository.replace_record(record_id, body.model_dump())


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Видалити запис",
    responses=E404,
)
def delete_record(record_id: RecordId) -> Response:
    """Видалити запис."""
    repository.delete_record(record_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
