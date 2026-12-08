"""Побудова синтетичних відповідей NVD для тестів."""

CVE_ID = "CVE-2099-10001"


def make_cvss_data(**overrides):
    data = {
        "version": "3.1",
        "vectorString": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H",
        "attackVector": "NETWORK",
        "attackComplexity": "LOW",
        "privilegesRequired": "NONE",
        "userInteraction": "NONE",
        "scope": "UNCHANGED",
        "confidentialityImpact": "HIGH",
        "integrityImpact": "HIGH",
        "availabilityImpact": "HIGH",
        "baseScore": 9.8,
    }
    data.update(overrides)
    return data


def make_metric(source="nvd@nist.gov", metric_type="Primary", **cvss_overrides):
    return {
        "source": source,
        "type": metric_type,
        "cvssData": make_cvss_data(**cvss_overrides),
    }


def make_payload(metrics=None, status="Analyzed"):
    if metrics is None:
        metrics = [make_metric()]
    return {
        "vulnerabilities": [
            {
                "cve": {
                    "id": CVE_ID,
                    "vulnStatus": status,
                    "descriptions": [{"lang": "en", "value": "Synthetic."}],
                    "metrics": {"cvssMetricV31": metrics},
                }
            }
        ]
    }


def cve_of(payload):
    return payload["vulnerabilities"][0]["cve"]
