import json
from pathlib import Path
from unittest.mock import Mock

from labs.lab04 import main as cli
from labs.lab04.tests.helpers import CVE_ID

SAMPLE_PATH = Path(__file__).parents[1] / "data" / "nvd_sample.json"


def test_local_run_prints_only_report(monkeypatch, capsys):
    monkeypatch.setattr(
        cli, "fetch_response", Mock(side_effect=AssertionError("no network"))
    )
    code = cli.main(["--cve", CVE_ID, "--input", str(SAMPLE_PATH)])
    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    report = json.loads(captured.out)
    assert report["variant"] == 9
    assert report["score"] == 9.8
    assert report["observed"] == "NETWORK"
    assert report["decision"] == "other"


def test_missing_file_fails(capsys, tmp_path):
    assert cli.main(["--cve", CVE_ID, "--input", str(tmp_path / "nope.json")]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "файл" in captured.err


def test_invalid_json_file_fails(capsys, tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    assert cli.main(["--cve", CVE_ID, "--input", str(broken)]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "JSON" in captured.err
