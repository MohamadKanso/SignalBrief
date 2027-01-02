import gzip
import json

import pytest

from service import filings


@pytest.fixture()
def filing(monkeypatch):
    def series(values):
        return {
            "units": {
                "USD": [
                    {
                        "start": f"{y}-01-01",
                        "end": f"{y}-12-31",
                        "filed": "2026-01-15",
                        "val": val,
                        "form": "10-K",
                        "fp": "FY",
                        "accn": "0000320193-26-000001",
                    }
                    for y, val in enumerate(values, 2023)
                ]
            }
        }

    facts = {
        "Revenues": series([90, 100, 120]),
        "OperatingIncomeLoss": series([9, 10, 18]),
        "NetIncomeLoss": series([-2, 5, 10]),
    }
    payload = {"cik": 320193, "facts": {"us-gaap": facts}}
    monkeypatch.setattr(filings, "_cache", {})
    monkeypatch.setattr(filings, "_next_request", 0)
    monkeypatch.setattr(filings, "download", lambda _: gzip.compress(json.dumps(payload).encode()))
    return facts


def test_reruns_graph_with_cached_inputs(filing):
    report = filings.run("AAPL")
    assert report["calculations"]["growth"][-1] == 20
    assert report["calculations"]["margin_change"] == 5
    assert report["years"][-1]["research"] is None
    assert report["years"][0]["profit"] == -2
    assert len(report["trace"]) == 6 and not report["cached"]
    assert report["accession"] in report["link"]
    again = filings.run("AAPL")
    assert again["cached"] and report["retrieved"] == again["retrieved"]
    assert again["generated"] != report["generated"]


def test_does_not_look_up_arbitrary_inputs(monkeypatch):
    monkeypatch.setattr(filings, "fetch", lambda _: pytest.fail("unexpected request"))
    with pytest.raises(filings.Unsupported):
        filings.run("unknown issuer")


def test_no_unrelated_issuer(filing):
    with pytest.raises(filings.Unsupported, match="issuer"):
        filings.run("MSFT")


@pytest.mark.parametrize(
    "field,value", [("form", "10-Q"), ("start", "2024-10-01"), ("accn", "0000320193-25-000001")]
)
def test_exclude_noncomparable_rows(filing, field, value):
    filing["Revenues"]["units"]["USD"][1][field] = value
    with pytest.raises(filings.Unsupported, match="comparable"):
        filings.run("AAPL")


def test_conflicting_values(filing):
    rows = filing["Revenues"]["units"]["USD"]
    rows.append({**rows[-1], "val": 125})
    with pytest.raises(filings.Unsupported):
        filings.run("AAPL")


def test_no_margin_when_periods_mismatch(filing):
    filing["OperatingIncomeLoss"]["units"]["USD"][-1]["start"] = "2025-01-02"
    report = filings.run("AAPL")
    assert report["calculations"]["margin_change"] is None
    assert "margin" not in report["summary"]


def test_no_stale_filing_when_latest_has_no_revenue(filing):
    filing["Revenues"]["units"]["USD"].pop()
    with pytest.raises(filings.Unsupported):
        filings.run("AAPL")
