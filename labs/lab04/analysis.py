"""Перевірка відповіді NVD та правило варіанта (без I/O)."""

import math
from typing import Any, NoReturn

RULES: dict[int, tuple[float, str, str]] = {
    1: (7.0, "attackVector", "NETWORK"),
    2: (8.0, "attackComplexity", "LOW"),
    3: (7.0, "privilegesRequired", "NONE"),
    4: (8.0, "userInteraction", "NONE"),
    5: (7.0, "confidentialityImpact", "HIGH"),
    6: (7.0, "integrityImpact", "HIGH"),
    7: (7.0, "availabilityImpact", "HIGH"),
    8: (9.0, "scope", "CHANGED"),
    9: (5.0, "attackVector", "LOCAL"),
    10: (6.0, "privilegesRequired", "LOW"),
    11: (6.0, "userInteraction", "REQUIRED"),
    12: (6.0, "confidentialityImpact", "LOW"),
    13: (6.0, "integrityImpact", "LOW"),
    14: (6.0, "availabilityImpact", "LOW"),
    15: (8.0, "attackComplexity", "HIGH"),
}

IMPACT_VALUES = {"NONE", "LOW", "HIGH"}
ALLOWED_VALUES: dict[str, set[str]] = {
    "attackVector": {"NETWORK", "ADJACENT_NETWORK", "LOCAL", "PHYSICAL"},
    "attackComplexity": {"LOW", "HIGH"},
    "privilegesRequired": IMPACT_VALUES,
    "userInteraction": {"NONE", "REQUIRED"},
    "scope": {"UNCHANGED", "CHANGED"},
    "confidentialityImpact": IMPACT_VALUES,
    "integrityImpact": IMPACT_VALUES,
    "availabilityImpact": IMPACT_VALUES,
}


def _fail(message: str) -> NoReturn:
    raise ValueError(message)


def is_valid_variant(variant: Any) -> bool:
    """Ціле число 1..15, не bool."""
    return (
        isinstance(variant, int) and not isinstance(variant, bool) and variant in RULES
    )


def _optional_string(container: dict, key: str) -> str | None:
    if key not in container:
        return None
    value = container[key]
    if not isinstance(value, str) or not value.strip():
        _fail(f"'{key}' must be a non-empty string")
    return value


def _english_description(cve: dict) -> str | None:
    if "descriptions" not in cve:
        return None
    descriptions = cve["descriptions"]
    if not isinstance(descriptions, list):
        _fail("'descriptions' must be a list")
    chosen = None
    for entry in descriptions:
        if (
            not isinstance(entry, dict)
            or not isinstance(entry.get("lang"), str)
            or not isinstance(entry.get("value"), str)
        ):
            _fail("Each description needs string 'lang' and 'value'")
        if chosen is None and entry["lang"] == "en" and entry["value"].strip():
            chosen = entry["value"]
    return chosen


def _select_metric(cve: dict) -> dict | None:
    """Перший Primary, інакше перший елемент cvssMetricV31; None, якщо оцінок немає."""
    if "metrics" not in cve:
        return None
    metrics = cve["metrics"]
    if not isinstance(metrics, dict):
        _fail("'metrics' must be an object")
    if "cvssMetricV31" not in metrics:
        return None
    entries = metrics["cvssMetricV31"]
    if not isinstance(entries, list):
        _fail("'cvssMetricV31' must be a list")
    if not entries:
        return None
    if not all(isinstance(entry, dict) for entry in entries):
        _fail("'cvssMetricV31' items must be objects")
    return next(
        (entry for entry in entries if entry.get("type") == "Primary"), entries[0]
    )


def _build_cvss(entry: dict) -> dict:
    cvss_data = entry.get("cvssData")
    if not isinstance(cvss_data, dict):
        _fail("'cvssData' must be an object")
    score = cvss_data.get("baseScore")
    if (
        isinstance(score, bool)
        or not isinstance(score, (int, float))
        or not math.isfinite(score)
        or not 0 <= score <= 10
    ):
        _fail("'baseScore' must be a finite number from 0 to 10")
    version = _optional_string(cvss_data, "version")
    if version not in (None, "3.1"):
        _fail("CVSS version must be '3.1'")
    return {
        "version": version,
        "vector": _optional_string(cvss_data, "vectorString"),
        "source": _optional_string(entry, "source"),
        "score": score,
        "data": cvss_data,
    }


def extract_record(payload: Any, cve_id: str) -> dict | None:
    """Перевіряє відповідь NVD.

    Повертає None, якщо запису немає, інакше словник:
    {"vuln_status": str | None, "description": str | None,
     "cvss": None | {"version", "vector", "source", "score", "data": cvssData}}.
    `cvss` лишається None для Rejected, відсутнього статусу та відсутньої оцінки v3.1.
    """
    if not isinstance(payload, dict) or not isinstance(
        payload.get("vulnerabilities"), list
    ):
        _fail("Response must be an object with a 'vulnerabilities' list")
    items = payload["vulnerabilities"]
    if not items:
        return None
    if len(items) != 1:
        _fail("Expected at most one vulnerability")
    cve = items[0].get("cve") if isinstance(items[0], dict) else None
    if not isinstance(cve, dict):
        _fail("Vulnerability must contain a 'cve' object")
    if cve.get("id") != cve_id:
        _fail("Returned CVE id does not match the requested one")

    status = _optional_string(cve, "vulnStatus")
    record = {
        "vuln_status": status,
        "description": _english_description(cve),
        "cvss": None,
    }
    if status is None or status == "Rejected":
        return record
    metric = _select_metric(cve)
    if metric is not None:
        record["cvss"] = _build_cvss(metric)
    return record


def build_report(record: dict | None, cve_id: str, variant: int) -> dict:
    """Застосовує правило варіанта до внутрішнього запису."""
    if not is_valid_variant(variant):
        _fail("Variant must be an integer from 1 to 15")
    threshold, field, expected = RULES[variant]
    report: dict[str, Any] = {
        "cve_id": cve_id,
        "variant": variant,
        "description": None,
        "vuln_status": None,
        "cvss_version": None,
        "score": None,
        "score_source": None,
        "vector": None,
        "rule": {"threshold": threshold, "field": field, "expected": expected},
        "observed": None,
        "decision": "not_found",
    }
    if record is None:
        return report

    report["description"] = record["description"]
    report["vuln_status"] = record["vuln_status"]
    cvss = record["cvss"]
    if record["vuln_status"] == "Rejected":
        report["decision"] = "rejected"
        return report
    report["decision"] = "insufficient_data"
    if record["vuln_status"] is None or cvss is None:
        return report

    report["cvss_version"] = cvss["version"]
    report["score"] = cvss["score"]
    report["score_source"] = cvss["source"]
    report["vector"] = cvss["vector"]
    if field not in cvss["data"]:
        return report
    observed = cvss["data"][field]
    if not isinstance(observed, str) or observed not in ALLOWED_VALUES[field]:
        _fail(f"'{field}' has an invalid value")
    report["observed"] = observed
    matches = cvss["score"] >= threshold and observed == expected
    report["decision"] = "review" if matches else "other"
    return report
