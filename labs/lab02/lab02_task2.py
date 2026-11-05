import argparse
import csv
import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

log = logging.getLogger("headers_audit")

REQUIRED = [
    "Strict-Transport-Security",
    "Content-Security-Policy",
    "X-Frame-Options",
    "X-Content-Type-Options",
]
LEAK_HEADERS = ["Server", "X-Powered-By"]
VERSION_RE = re.compile(r"[\w.-]+/\d+(?:\.\d+)+")  # e.g. Apache/2.4.49
HSTS_AGE_RE = re.compile(r"max-age=(\d+)", re.IGNORECASE)
HSTS_MIN_AGE = 31_536_000
HEADER_POINTS = 20  # 4 * 20 = 80, +20 for no leaks
LEAK_PENALTY = 10
GRADES = [(95, "A+"), (80, "A"), (70, "B"), (60, "C"), (50, "D"), (0, "F")]


@dataclass
class Result:
    url: str
    score: int = 0
    grade: str = "F"
    status: str = "FAIL"
    missing: list[str] = field(default_factory=list)
    leaks: dict[str, str] = field(default_factory=dict)


def audit(url: str, headers: dict[str, str], strict: bool) -> Result:
    h = {k.lower(): str(v) for k, v in headers.items()}
    r = Result(url)
    for name in REQUIRED:
        value = h.get(name.lower())
        if value is None:
            r.missing.append(name)
            continue
        full = HEADER_POINTS
        if name == "Strict-Transport-Security":
            m = HSTS_AGE_RE.search(value)
            if not m or int(m.group(1)) < HSTS_MIN_AGE:
                full //= 2  # weak HSTS: half points
        r.score += full
    r.score += max(0, 20 - LEAK_PENALTY * len(_leaks(h, r)))
    r.grade = next(g for limit, g in GRADES if r.score >= limit)
    pass_min, warn_min = (90, 70) if strict else (80, 50)
    r.status = (
        "PASS" if r.score >= pass_min else "WARN" if r.score >= warn_min else "FAIL"
    )
    return r


def _leaks(h: dict[str, str], r: Result) -> dict[str, str]:
    for name in LEAK_HEADERS:
        v = h.get(name.lower())
        # X-Powered-By is always a tech-stack leak; Server only with a version
        if v and (name == "X-Powered-By" or VERSION_RE.search(v)):
            r.leaks[name] = v
    return r.leaks


def load(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(
        "url" in i and "headers" in i for i in data
    ):
        raise ValueError("expected a list of {url, headers} objects")
    return data


def save_csv(results: list[Result], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["url", "score", "grade", "status", "missing_headers", "leaks"])
        for r in results:
            leaks = "; ".join(f"{k}: {v}" for k, v in r.leaks.items())
            w.writerow([r.url, r.score, r.grade, r.status, ", ".join(r.missing), leaks])


def add_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--headers-file", type=Path, required=True)
    p.add_argument("--output-csv", type=Path, required=True)
    p.add_argument(
        "--strict", action="store_true", help="stricter PASS/WARN thresholds"
    )
    p.add_argument(
        "--log-level", default="INFO", choices=["DEBUG", "INFO", "WARNING", "ERROR"]
    )


def run(args: argparse.Namespace) -> int:
    logging.basicConfig(level=args.log_level, format="[%(levelname)s] %(message)s")
    log.info("Auditing HTTP response headers from %s...", args.headers_file)
    try:
        items = load(args.headers_file)
    except (OSError, ValueError) as e:  # JSONDecodeError is a ValueError
        log.error("Cannot read headers file: %s", e)
        return 2

    results = [audit(i["url"], i["headers"], args.strict) for i in items]
    print(f"{'Target Resource':<34}{'Score':<14}{'Status':<8}Missing Security Headers")
    print("-" * 90)
    for r in results:
        score = f"{r.score}/100 ({r.grade})"
        print(f"{r.url:<34}{score:<14}{r.status:<8}{', '.join(r.missing) or 'None'}")
        for name in r.missing:
            log.warning("%s is missing %s", r.url, name)

    print("\n=== Server Software Leak Alerts ===")
    for r in results:
        for name, value in r.leaks.items():
            print(f"[LEAK] {r.url} leaks version in '{name}': {value}")

    try:
        save_csv(results, args.output_csv)
    except OSError as e:
        log.error("Cannot write report: %s", e)
        return 2
    log.info("Header audit report generated at %s", args.output_csv)
    return 1 if any(r.status == "FAIL" for r in results) else 0
