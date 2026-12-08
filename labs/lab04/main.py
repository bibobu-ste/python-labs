"""CLI: перегляд запису CVE з NVD за правилом варіанта."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import requests

from labs.lab04.analysis import build_report, extract_record, is_valid_variant
from labs.lab04.api_client import UnexpectedStatusError, fetch_response
from shared.student import VARIANT_NUMBER

CVE_ID_PATTERN = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}")


class CliError(Exception):
    """Помилка отримання чи читання даних (код завершення 1)."""


def _cve_id(value: str) -> str:
    if not CVE_ID_PATTERN.fullmatch(value):
        raise argparse.ArgumentTypeError("expected format CVE-YYYY-NNNN")
    return value


def load_response(path: str | Path) -> Any:
    """Читає UTF-8 JSON-файл."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _read_payload(args: argparse.Namespace) -> Any:
    if args.input is not None:
        try:
            return load_response(args.input)
        except OSError:
            raise CliError("Не вдалося прочитати вхідний файл.") from None
        except ValueError:
            raise CliError("Вхідний файл не є коректним UTF-8 JSON.") from None
    try:
        return fetch_response(args.cve)
    except requests.exceptions.Timeout:
        raise CliError("Перевищено час очікування відповіді NVD.") from None
    except requests.exceptions.ConnectionError:
        raise CliError("Не вдалося встановити з'єднання з NVD.") from None
    except requests.exceptions.HTTPError as error:
        status_code = getattr(error.response, "status_code", "невідомий")
        raise CliError(f"NVD повернув HTTP-помилку, статус {status_code}.") from None
    except UnexpectedStatusError as error:
        raise CliError(f"Неочікуваний HTTP-статус {error.status_code}.") from None
    except requests.exceptions.JSONDecodeError:
        raise CliError("Відповідь NVD не є коректним JSON.") from None
    except requests.exceptions.RequestException:
        raise CliError("Помилка запиту до NVD.") from None


def main(argv: list[str] | None = None) -> int:
    """Повертає код завершення: 0 успіх, 1 помилка даних, 2 помилка аргументів."""
    if not is_valid_variant(VARIANT_NUMBER):
        print(
            "Некоректний номер варіанта: потрібне ціле число від 1 до 15.",
            file=sys.stderr,
        )
        return 2
    parser = argparse.ArgumentParser(description="Перегляд запису CVE з NVD")
    parser.add_argument("--cve", required=True, type=_cve_id, help="ідентифікатор CVE")
    parser.add_argument(
        "--input", help="локальний JSON-файл відповіді NVD (без мережі)"
    )
    args = parser.parse_args(argv)

    try:
        payload = _read_payload(args)
        record = extract_record(payload, args.cve)
        report = build_report(record, args.cve, VARIANT_NUMBER)
    except CliError as error:
        print(error, file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"Некоректні дані відповіді: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
