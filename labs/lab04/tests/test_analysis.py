import pytest

from labs.lab04.analysis import build_report, extract_record
from labs.lab04.tests.helpers import CVE_ID, cve_of, make_metric, make_payload


def analyze(payload):
    return build_report(extract_record(payload, CVE_ID), CVE_ID, 9)


@pytest.mark.parametrize(
    ("score", "attack_vector", "decision"),
    [
        (4.9, "LOCAL", "other"),
        (5.0, "LOCAL", "review"),
        (5.1, "LOCAL", "review"),
        (9.8, "NETWORK", "other"),
    ],
)
def test_threshold_and_attack_vector(score, attack_vector, decision):
    metric = make_metric(baseScore=score, attackVector=attack_vector)
    report = analyze(make_payload([metric]))
    assert report["decision"] == decision
    assert report["observed"] == attack_vector
    assert report["rule"] == {
        "threshold": 5.0,
        "field": "attackVector",
        "expected": "LOCAL",
    }


def test_not_found():
    report = analyze({"vulnerabilities": []})
    assert report["decision"] == "not_found"
    assert report["score"] is None
    assert report["observed"] is None


def test_rejected_ignores_high_score():
    report = analyze(make_payload(status="Rejected"))
    assert report["decision"] == "rejected"
    assert report["score"] is None


def test_missing_metrics_is_insufficient_data():
    payload = make_payload()
    del cve_of(payload)["metrics"]
    report = analyze(payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None


def test_missing_attack_vector_is_insufficient_data():
    metric = make_metric()
    del metric["cvssData"]["attackVector"]
    report = analyze(make_payload([metric]))
    assert report["decision"] == "insufficient_data"
    assert report["observed"] is None


@pytest.mark.parametrize("value", [None, 1, "INTERNET"])
def test_invalid_attack_vector_raises(value):
    with pytest.raises(ValueError):
        analyze(make_payload([make_metric(attackVector=value)]))


def test_primary_wins_over_earlier_secondary():
    payload = make_payload(
        [
            make_metric(source="secondary", metric_type="Secondary", baseScore=5.0),
            make_metric(source="primary", metric_type="Primary", baseScore=9.0),
        ]
    )
    report = analyze(payload)
    assert (report["score"], report["score_source"]) == (9.0, "primary")


def test_first_metric_used_without_primary():
    payload = make_payload(
        [
            make_metric(source="first", metric_type="Secondary", baseScore=4.0),
            make_metric(source="second", metric_type="Secondary", baseScore=9.0),
        ]
    )
    report = analyze(payload)
    assert (report["score"], report["score_source"]) == (4.0, "first")
