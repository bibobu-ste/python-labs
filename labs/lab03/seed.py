import json
import sqlite3

from pydantic import ValidationError

from . import repository
from .database import BASE_DIR, initialize_database
from .schemas import RecordCreate, SeedCategory

SEED_PATH = BASE_DIR / "data" / "seed.json"


def main() -> None:
    initialize_database()
    try:
        raw = json.loads(SEED_PATH.read_text(encoding="utf-8"))
        categories = [SeedCategory(**c).model_dump() for c in raw["categories"]]
        records = [RecordCreate(**r).model_dump() for r in raw["records"]]
        done = repository.seed_all(categories, records)
    except (
        OSError,
        KeyError,
        TypeError,
        ValueError,
        ValidationError,
        sqlite3.Error,
        repository.NotFoundError,
        repository.ConflictError,
    ) as exc:
        raise SystemExit(f"Seed скасовано, база не змінена: {exc}") from exc
    if done:
        print(f"Додано: {len(categories)} категорій, {len(records)} записів.")
    else:
        print("База непорожня — нічого не змінено.")


if __name__ == "__main__":
    main()
