import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import main as cli
from labs.lab05.analysis import analyze, correlate
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page

DATA_DIR = Path(__file__).parents[1] / "data" / "variant_09"
THRESHOLD = 15


def card(record_id="V09-001", date="2026-10-19", group="group-1", x="1", y="10"):
    return (
        f'<article class="measurement" data-id="{record_id}">'
        "<h2>Спостереження <span>1</span></h2>"
        f'<time datetime="{date}">Дата: {date}</time>'
        f'<span class="group"> {group} </span>'
        f'<span class="x"> {x} </span><span class="y"> {y} </span></article>'
    )


def page(*cards):
    return (
        '<aside><span class="y">999999</span></aside>'
        f'<main id="measurements">{"".join(cards)}</main>'
    )


def raw_of(*cards):
    return pd.DataFrame(parse_page(page(*cards), "page_1.html"), columns=RAW_COLUMNS)


def test_parse_keeps_card_and_skips_outside_element():
    records = parse_page(page(card(y="1,5")), "page_1.html")
    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "V09-001",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "1",
            "y": "1,5",
        }
    ]


def test_parse_without_container_fails():
    with pytest.raises(PageStructureError):
        parse_page("<p>немає</p>", "page_1.html")


def test_cleaning_converts_comma_keeps_missing_and_rejects_bad_text():
    raw = raw_of(
        card("A", y="12,5"),
        card("B", y=chr(0x2014)),
        card("C", y="abc"),
    )
    result = analyze(raw, 9, THRESHOLD)
    clean = result["clean"]
    assert list(clean["record_id"]) == ["A", "B"]
    assert clean["y"].iloc[0] == pytest.approx(12.5)
    assert np.isnan(clean["y"].iloc[1])
    assert list(result["rejected"]["record_id"]) == ["C"]
    assert result["rejected"]["reason"].iloc[0] != ""


def test_duplicate_keeps_first_and_is_counted():
    raw = raw_of(card("A", y="1"), card("A", y="2"), card("B", y="3"))
    quality = analyze(raw, 9, THRESHOLD)["summary"]["quality"]
    clean = analyze(raw, 9, THRESHOLD)["clean"]
    assert list(clean["y"]) == [1.0, 3.0]
    assert quality == {
        "raw_count": 3,
        "rejected_count": 0,
        "duplicate_count": 1,
        "clean_count": 2,
        "missing_y_count": 0,
    }


def test_control_example_from_methodology():
    raw = raw_of(
        card("A", x="1", y="10"),
        card("B", x="2", y=""),
        card("C", x="3", y="30"),
    )
    result = analyze(raw, 9, 30)
    row = result["group_summary"].iloc[0]
    assert (row["rows"], row["known_y"], row["missing_y"]) == (3, 2, 1)
    assert row["mean_y"] == pytest.approx(20)
    assert row["median_y"] == pytest.approx(20)
    assert row["above_count"] == 1
    assert result["summary"]["numpy_summary"]["mean_y"] == pytest.approx(20)
    assert result["summary"]["numpy_summary"]["std_y"] == pytest.approx(10)
    expected = {"pairs": 2, "r": None, "status": "insufficient_data"}
    assert result["summary"]["correlation"]["overall"] == expected
    assert result["summary"]["correlation"]["by_group"]["group-1"] == expected


def test_perfect_negative_correlation():
    frame = pd.DataFrame({"x": [1.0, 2.0, 3.0], "y": [3.0, 2.0, 1.0]})
    result = correlate(frame)
    assert result["status"] == "ok"
    assert result["r"] == pytest.approx(-1)


def test_constant_x_gives_constant_input():
    frame = pd.DataFrame({"x": [5.0, 5.0, 5.0], "y": [1.0, 2.0, 3.0]})
    assert correlate(frame) == {"pairs": 3, "r": None, "status": "constant_input"}


def test_full_run_on_variant_data(tmp_path, capsys):
    output_dir = tmp_path / "run_01"
    code = cli.main(["--input-dir", str(DATA_DIR), "--output-dir", str(output_dir)])
    assert code == 0
    assert "Готово" in capsys.readouterr().out
    summary = json.loads((output_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["variant"] == 9
    assert summary["threshold"] == 15
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["overall"]["pairs"] == 32
    assert summary["correlation"]["by_group"]["group-4"]["status"] == "constant_input"
    groups = pd.read_csv(output_dir / "group_summary.csv")
    assert list(groups["rows"]) == [9, 9, 8, 8]
    assert list(groups["known_y"]) == [8, 8, 8, 8]


def test_nonempty_output_dir_is_not_overwritten(tmp_path, capsys):
    (tmp_path / "old.txt").write_text("keep", encoding="utf-8")
    code = cli.main(["--input-dir", str(DATA_DIR), "--output-dir", str(tmp_path)])
    assert code == 1
    assert (tmp_path / "old.txt").read_text(encoding="utf-8") == "keep"
    assert "без перезапису" in capsys.readouterr().err


def test_missing_input_file_fails(tmp_path, capsys):
    code = cli.main(
        ["--input-dir", str(tmp_path), "--output-dir", str(tmp_path / "out")]
    )
    assert code == 1
    assert "page_1.html" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
