"""CLI: HTML-сторінки варіанта -> clean.csv, rejected.csv, group_summary.csv, summary.json."""

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from labs.lab05.analysis import CalculationError, NoCleanRowsError, analyze
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page
from shared.student import VARIANT_NUMBER

PAGE_NAMES = ("page_1.html", "page_2.html")
THRESHOLDS = {9: 15}


class CliError(Exception):
    """Помилка запуску з повідомленням для користувача (код завершення 1)."""


def read_pages(input_dir: Path) -> pd.DataFrame:
    records = []
    for name in PAGE_NAMES:
        path = input_dir / name
        try:
            html = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise CliError(f"Не знайдено файл {path}.") from None
        except UnicodeDecodeError:
            raise CliError(f"Файл {path} не є коректним UTF-8.") from None
        except OSError:
            raise CliError(f"Не вдалося прочитати файл {path}.") from None
        try:
            records.extend(parse_page(html, name))
        except PageStructureError as error:
            raise CliError(f"Неправильна структура сторінки {path}: {error}.") from None
    return pd.DataFrame(records, columns=RAW_COLUMNS)


def check_output_dir(output_dir: Path) -> None:
    if output_dir.exists() and (not output_dir.is_dir() or any(output_dir.iterdir())):
        raise CliError(
            f"Каталог результатів {output_dir} непорожній або не є каталогом; "
            "запуск зупинено без перезапису."
        )


def render_outputs(results: dict) -> dict[str, str]:
    csv_options = {"index": False, "date_format": "%Y-%m-%d", "lineterminator": "\n"}
    try:
        summary_text = json.dumps(
            results["summary"], ensure_ascii=False, indent=2, allow_nan=False
        )
    except ValueError:
        raise CliError("Результати містять недопустиме число (NaN чи нескінченність).")
    return {
        "clean.csv": results["clean"].to_csv(**csv_options),
        "rejected.csv": results["rejected"].to_csv(**csv_options),
        "group_summary.csv": results["group_summary"].to_csv(**csv_options),
        "summary.json": summary_text + "\n",
    }


def write_outputs(output_dir: Path, files: dict[str, str]) -> None:
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (output_dir / name).write_text(text, encoding="utf-8", newline="\n")
    except OSError:
        raise CliError(
            f"Не вдалося записати файли у {output_dir}; результат неповний."
        ) from None


def main(argv: list[str] | None = None) -> int:
    """0 успіх, 1 помилка даних чи запису, 2 аргументи"""
    parser = argparse.ArgumentParser(description="Аналіз HTML-сторінок варіанта")
    parser.add_argument("--input-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    if VARIANT_NUMBER not in THRESHOLDS:
        print(f"Варіант {VARIANT_NUMBER} не підтримано.", file=sys.stderr)
        return 2

    try:
        check_output_dir(args.output_dir)
        raw = read_pages(args.input_dir)
        results = analyze(raw, VARIANT_NUMBER, THRESHOLDS[VARIANT_NUMBER])
        files = render_outputs(results)
        write_outputs(args.output_dir, files)
    except CliError as error:
        print(error, file=sys.stderr)
        return 1
    except NoCleanRowsError:
        print(
            "після очищення немає придатних рядків;файли не записано.", file=sys.stderr
        )
        return 1
    except CalculationError as error:
        print(f"Помилка обчислення: {error}; файли не записано.", file=sys.stderr)
        return 1
    print(f"Готово: чотири файли записано у {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
