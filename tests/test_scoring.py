"""Risk score, severity levels and ordering."""

import pytest

from src.controls import run_all_controls
from src.scoring import compute_score, highest_criticality, score_findings, to_severity
from tests.conftest import account, build_data, employee


@pytest.mark.parametrize("control_id, criticality, aggravated, expected", [
    ("C01", 3, True, 18),   # 5 x 3 + 3, the maximum
    ("C01", 3, False, 15),
    ("C02", 2, True, 9),
    ("C04", 1, False, 2),   # the minimum
])
def test_score_formula(settings, control_id, criticality, aggravated, expected):
    assert compute_score(control_id, criticality, aggravated, settings["scoring"]) == expected


@pytest.mark.parametrize("score, severity", [
    (15, "Critical"), (14, "High"), (10, "High"), (9, "Medium"), (5, "Medium"), (4, "Low"),
])
def test_severity_boundaries(settings, score, severity):
    assert to_severity(score, settings["scoring"]) == severity


def test_most_sensitive_application_drives_the_score():
    assert highest_criticality("Portal; Payments", {"Portal": 1, "Payments": 3}) == 3


def test_findings_are_ranked_and_numbered(settings):
    data = build_data(
        [employee(termination_date="2026-10-01")],
        [account("A1", application="Portal", last_login="2026-09-01"),
         account("A2", application="Payments", last_login="2026-10-15")],
    )
    scored = score_findings(run_all_controls(data, settings), data["applications"], settings)
    assert scored["account_id"].tolist() == ["A2", "A1"]
    assert scored["finding_id"].tolist() == ["C01-001", "C01-002"]
    assert scored["risk_score"].tolist() == [18, 5]
    assert scored["severity"].tolist() == ["Critical", "Medium"]


def test_scoring_accepts_an_empty_table(settings):
    data = build_data([employee()], [account()])
    scored = score_findings(run_all_controls(data, settings), data["applications"], settings)
    assert scored.empty
