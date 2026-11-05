import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from typing import Any

from .database import get_connection

RECORD_SELECT = (
    "SELECT r.id, r.code, r.title, r.category_id, c.name AS category_name, "
    "r.value, r.status FROM records r JOIN categories c ON c.id = r.category_id"
)


class NotFoundError(Exception):
    """Запис або категорію не знайдено."""


class ConflictError(Exception):
    """Порушення унікальності або зв'язку."""


def _connect() -> sqlite3.Connection:
    connection = get_connection()
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def _unique_conflict(message: str) -> Iterator[None]:
    try:
        yield
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise ConflictError(message) from exc
        raise


def _ensure_category(conn: sqlite3.Connection, category_id: int) -> None:
    row = conn.execute("SELECT 1 FROM categories WHERE id = ?", (category_id,))
    if row.fetchone() is None:
        raise NotFoundError("Категорію не знайдено")


def _get_record(conn: sqlite3.Connection, record_id: int) -> dict[str, Any]:
    row = conn.execute(RECORD_SELECT + " WHERE r.id = ?", (record_id,)).fetchone()
    if row is None:
        raise NotFoundError("Запис не знайдено")
    return dict(row)


def _insert_record(conn: sqlite3.Connection, data: dict[str, Any]) -> int:
    _ensure_category(conn, data["category_id"])
    cursor = conn.execute(
        "INSERT INTO records (code, title, category_id, value, status) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            data["code"],
            data["title"],
            data["category_id"],
            data["value"],
            data["status"],
        ),
    )
    return int(cursor.lastrowid)


DUP_CODE = "Запис з таким code вже існує"


def create_category(name: str) -> dict[str, Any]:
    with (
        closing(_connect()) as conn,
        _unique_conflict("Категорія з такою назвою вже існує"),
        conn,
    ):
        cursor = conn.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        return {"id": cursor.lastrowid, "name": name}


def list_categories() -> list[dict[str, Any]]:
    with closing(_connect()) as conn:
        rows = conn.execute("SELECT id, name FROM categories ORDER BY id")
        return [dict(r) for r in rows]


def delete_category(category_id: int) -> None:
    with closing(_connect()) as conn:
        try:
            with conn:
                cursor = conn.execute(
                    "DELETE FROM categories WHERE id = ?", (category_id,)
                )
        except sqlite3.IntegrityError as exc:  # ON DELETE RESTRICT
            raise ConflictError("Категорія містить записи") from exc
        if cursor.rowcount == 0:
            raise NotFoundError("Категорію не знайдено")


def create_record(data: dict[str, Any]) -> dict[str, Any]:
    with closing(_connect()) as conn, _unique_conflict(DUP_CODE), conn:
        return _get_record(conn, _insert_record(conn, data))


def create_records_bulk(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    with closing(_connect()) as conn, _unique_conflict(DUP_CODE), conn:
        ids = [_insert_record(conn, item) for item in items]
        return [_get_record(conn, i) for i in ids]


def get_record(record_id: int) -> dict[str, Any]:
    with closing(_connect()) as conn:
        return _get_record(conn, record_id)


def list_records(
    category_id: int | None,
    status: str | None,
    min_value: float | None,
    q: str | None,
    limit: int,
    offset: int,
) -> list[dict[str, Any]]:
    where: list[str] = []
    params: list[Any] = []
    if category_id is not None:
        where.append("r.category_id = ?")
        params.append(category_id)
    if status is not None:
        where.append("r.status = ?")
        params.append(status)
    if min_value is not None:
        where.append("r.value >= ?")
        params.append(min_value)
    if q is not None:
        where.append("instr(r.title, ?) > 0")
        params.append(q)
    sql = RECORD_SELECT
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY r.id LIMIT ? OFFSET ?"
    with closing(_connect()) as conn:
        return [dict(r) for r in conn.execute(sql, (*params, limit, offset))]


def replace_record(record_id: int, data: dict[str, Any]) -> dict[str, Any]:
    with closing(_connect()) as conn, _unique_conflict(DUP_CODE), conn:
        _get_record(conn, record_id)
        _ensure_category(conn, data["category_id"])
        conn.execute(
            "UPDATE records SET code = ?, title = ?, category_id = ?, "
            "value = ?, status = ? WHERE id = ?",
            (
                data["code"],
                data["title"],
                data["category_id"],
                data["value"],
                data["status"],
                record_id,
            ),
        )
        return _get_record(conn, record_id)


def delete_record(record_id: int) -> None:
    with closing(_connect()) as conn, conn:
        cursor = conn.execute("DELETE FROM records WHERE id = ?", (record_id,))
        if cursor.rowcount == 0:
            raise NotFoundError("Запис не знайдено")


def seed_all(categories: list[dict[str, Any]], records: list[dict[str, Any]]) -> bool:
    with closing(_connect()) as conn, conn:
        busy = conn.execute(
            "SELECT EXISTS(SELECT 1 FROM categories) OR EXISTS(SELECT 1 FROM records)"
        ).fetchone()[0]
        if busy:
            return False
        conn.executemany(
            "INSERT INTO categories (id, name) VALUES (:id, :name)", categories
        )
        for record in records:
            _insert_record(conn, record)
        return True
