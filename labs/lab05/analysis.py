"""Очищення, зведення та обчислення (без читання й запису файлів)."""

import math
import re
from datetime import date

import numpy as np
import pandas as pd
from scipy import stats

from labs.lab05.parsing import RAW_COLUMNS

GROUPS = {"group-1", "group-2", "group-3", "group-4"}
MISSING_MARKS = {"", chr(0x2014)}
MIN_PAIRS = 3
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
NUMBER_PATTERN = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)")
SUMMARY_COLUMNS = [
    "group",
    "rows",
    "known_y",
    "missing_y",
    "mean_y",
    "median_y",
    "above_count",
]


class CalculationError(Exception):
    """Обчислення дало NaN або нескінченність."""


class NoCleanRowsError(Exception):
    """Після очищення не лишилось жодного рядка."""


def _number(text: str, name: str) -> tuple[float | None, str]:
    if not NUMBER_PATTERN.fullmatch(text):
        return None, f"{name} не є числом"
    value = float(text.replace(",", "."))
    if not math.isfinite(value):
        return None, f"{name} не є скінченним числом"
    if value < 0:
        return None, f"{name} від'ємне"
    return value, ""


def _check_row(row: dict) -> tuple[str, float, float]:
    """повертає(причина або "", x, y); y = NaN для пропуску"""
    nan = float("nan")
    if not row["record_id"]:
        return "порожній record_id", nan, nan
    if not DATE_PATTERN.fullmatch(row["observed_at"]):
        return "дата не у форматі YYYY-MM-DD", nan, nan
    try:
        date.fromisoformat(row["observed_at"])
    except ValueError:
        return "неіснуюча календарна дата", nan, nan
    if row["group"] not in GROUPS:
        return "невідома група", nan, nan
    x_value, reason = _number(row["x"], "x")
    if x_value is None:
        return reason, nan, nan
    if row["y"] in MISSING_MARKS:
        return "", x_value, nan
    y_value, reason = _number(row["y"], "y")
    if y_value is None:
        return reason, nan, nan
    return "", x_value, y_value


def clean_records(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """застосовує правила очищення; повертає clean, rejected та показники якості"""
    checks = pd.DataFrame(
        [_check_row(row) for row in raw.to_dict("records")],
        index=raw.index,
        columns=["reason", "x_value", "y_value"],
    )
    is_rejected = checks["reason"] != ""
    rejected = raw[is_rejected].assign(reason=checks.loc[is_rejected, "reason"])
    valid = raw[~is_rejected].assign(
        x=checks.loc[~is_rejected, "x_value"], y=checks.loc[~is_rejected, "y_value"]
    )
    valid = valid.assign(
        observed_at=pd.to_datetime(valid["observed_at"], format="%Y-%m-%d")
    )
    clean = valid.drop_duplicates(subset="record_id", keep="first")
    quality = {
        "raw_count": len(raw),
        "rejected_count": len(rejected),
        "duplicate_count": len(valid) - len(clean),
        "clean_count": len(clean),
        "missing_y_count": int(clean["y"].isna().sum()),
    }
    if quality["raw_count"] != (
        quality["rejected_count"] + quality["duplicate_count"] + quality["clean_count"]
    ):
        raise CalculationError("Кількості якості не сходяться з raw_count")
    return clean.reset_index(drop=True), rejected.reset_index(drop=True), quality


def summarize_groups(clean: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Зведення за групами: кількості, середнє, медіана, кількість y >= T."""
    grouped = clean.groupby("group")["y"]
    summary = pd.DataFrame(
        {
            "rows": grouped.size(),
            "known_y": grouped.count(),
            "mean_y": grouped.mean(),
            "median_y": grouped.median(),
            "above_count": grouped.agg(lambda values: int((values >= threshold).sum())),
        }
    )
    summary["missing_y"] = summary["rows"] - summary["known_y"]
    return summary.reset_index().sort_values("group")[SUMMARY_COLUMNS]


def numpy_summary(clean: pd.DataFrame) -> dict:
    """Середнє та стандартне відхилення (ddof=0) усіх відомих y."""
    values = clean["y"].dropna().to_numpy(dtype=float)
    if values.size == 0:
        return {"mean_y": None, "std_y": None}
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=0))
    if not (math.isfinite(mean) and math.isfinite(std)):
        raise CalculationError("Середнє або стандартне відхилення не скінченне")
    return {"mean_y": mean, "std_y": std}


def correlate(frame: pd.DataFrame) -> dict:
    """Кореляція Пірсона за повними парами (x, y) з кількістю пар і статусом."""
    pairs = frame[frame["x"].notna() & frame["y"].notna()]
    x_values = pairs["x"].to_numpy(dtype=float)
    y_values = pairs["y"].to_numpy(dtype=float)
    if len(pairs) < MIN_PAIRS:
        return {"pairs": len(pairs), "r": None, "status": "insufficient_data"}
    if np.all(x_values == x_values[0]) or np.all(y_values == y_values[0]):
        return {"pairs": len(pairs), "r": None, "status": "constant_input"}
    r = float(stats.pearsonr(x_values, y_values).statistic)
    if not math.isfinite(r):
        raise CalculationError("Коефіцієнт кореляції не скінченний")
    return {"pairs": len(pairs), "r": r, "status": "ok"}


def analyze(raw: pd.DataFrame, variant: int, threshold: float) -> dict:
    """Повний аналіз: clean, rejected, group_summary і словник summary."""
    if list(raw.columns) != RAW_COLUMNS:
        raise ValueError("Неочікувані стовпці первинної таблиці")
    clean, rejected, quality = clean_records(raw)
    if clean.empty:
        raise NoCleanRowsError("Після очищення не лишилось придатних рядків")
    summary = {
        "variant": variant,
        "threshold": threshold,
        "quality": quality,
        "numpy_summary": numpy_summary(clean),
        "correlation": {
            "overall": correlate(clean),
            "by_group": {
                group: correlate(frame) for group, frame in clean.groupby("group")
            },
        },
    }
    return {
        "clean": clean,
        "rejected": rejected,
        "group_summary": summarize_groups(clean, threshold),
        "summary": summary,
    }
