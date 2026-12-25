"""Positive, negative and boundary cases for each control. Audit date: 2026-11-30."""

import pytest

from src.controls import (
    check_dormant_accounts, check_leavers, check_movers, check_orphan_accounts,
    check_privileged_accounts, check_segregation_of_duties, run_all_controls,
)
from tests.conftest import account, build_data, employee, exception, right


def keys(findings):
    return [f["anomaly_key"] for f in findings]


# ---------- C01 Leavers ----------

def test_c01_active_account_of_a_leaver_is_reported(settings):
    data = build_data(
        [employee(termination_date="2026-10-01")], [account(last_login="2026-09-30")]
    )
    findings = check_leavers(data, settings)
    assert keys(findings) == ["A1"]
    assert findings[0]["aggravating_factor"] == ""


def test_c01_login_after_departure_is_aggravating(settings):
    data = build_data(
        [employee(termination_date="2026-10-01")], [account(last_login="2026-10-02")]
    )
    assert check_leavers(data, settings)[0]["aggravating_factor"] == "Login after departure"


def test_c01_login_on_the_departure_day_is_not_aggravating(settings):
    data = build_data(
        [employee(termination_date="2026-10-01")], [account(last_login="2026-10-01")]
    )
    assert check_leavers(data, settings)[0]["aggravating_factor"] == ""


def test_c01_disabled_account_is_not_reported(settings):
    data = build_data([employee(termination_date="2026-10-01")], [account(status="disabled")])
    assert check_leavers(data, settings) == []


@pytest.mark.parametrize("departure, reported", [
    ("2026-11-29", True),   # left the day before the audit date
    ("2026-11-30", False),  # last working day is the audit date
    ("2026-12-31", False),  # planned departure
    (None, False),
])
def test_c01_boundary_on_departure_date(settings, departure, reported):
    data = build_data([employee(termination_date=departure)], [account()])
    assert bool(check_leavers(data, settings)) is reported


# ---------- C02 Movers ----------

def mover(transfer_date):
    return employee(previous_department="Back Office", transfer_date=transfer_date)


def test_c02_leftover_right_is_reported(settings):
    data = build_data([mover("2026-06-01")], [account()], [right("A1", "PAYMENT_CREATE")])
    findings = check_movers(data, settings)
    assert keys(findings) == ["A1"]
    assert "PAYMENT_CREATE" in findings[0]["evidence"]


def test_c02_right_also_needed_in_the_new_job_is_not_reported(settings):
    data = build_data([mover("2026-06-01")], [account()], [right("A1", "PAYMENT_VIEW")])
    assert check_movers(data, settings) == []


def test_c02_right_granted_again_after_the_transfer_is_not_a_leftover(settings):
    data = build_data(
        [mover("2026-06-01")], [account()], [right("A1", "PAYMENT_CREATE", "2026-07-01")]
    )
    assert check_movers(data, settings) == []


def test_c02_disabled_account_is_not_reported(settings):
    data = build_data(
        [mover("2026-06-01")], [account(status="disabled")], [right("A1", "PAYMENT_CREATE")]
    )
    assert check_movers(data, settings) == []


@pytest.mark.parametrize("transfer_date, reported", [
    ("2026-10-30", True),   # 31 days
    ("2026-10-31", False),  # exactly 30 days
    ("2026-11-10", False),  # 20 days
])
def test_c02_boundary_on_grace_period(settings, transfer_date, reported):
    data = build_data([mover(transfer_date)], [account()], [right("A1", "PAYMENT_CREATE")])
    assert bool(check_movers(data, settings)) is reported


# ---------- C03 Segregation of duties ----------

BOTH_PAYMENT_RIGHTS = [right("A1", "PAYMENT_CREATE"), right("A1", "PAYMENT_APPROVE")]


def test_c03_conflict_in_one_application(settings):
    data = build_data([employee()], [account()], BOTH_PAYMENT_RIGHTS)
    findings = check_segregation_of_duties(data, settings)
    assert keys(findings) == ["E1|R-PAY"]
    assert findings[0]["account_id"] == "A1"


def test_c03_conflict_across_two_applications(settings):
    data = build_data(
        [employee()],
        [account("A1", application="Trade Capture"), account("A2", application="Settlement")],
        [right("A1", "TRADE_ENTER"), right("A2", "TRADE_SETTLE")],
    )
    finding = check_segregation_of_duties(data, settings)[0]
    assert finding["account_id"] == "A1; A2"
    assert finding["application"] == "Trade Capture; Settlement"


def test_c03_rights_held_by_two_people_are_fine(settings):
    data = build_data(
        [employee("E1"), employee("E2")],
        [account("A1"), account("A2", employee_id="E2")],
        [right("A1", "PAYMENT_CREATE"), right("A2", "PAYMENT_APPROVE")],
    )
    assert check_segregation_of_duties(data, settings) == []


def test_c03_disabled_account_does_not_count(settings):
    data = build_data(
        [employee()],
        [account("A1", application="Trade Capture"),
         account("A2", application="Settlement", status="disabled")],
        [right("A1", "TRADE_ENTER"), right("A2", "TRADE_SETTLE")],
    )
    assert check_segregation_of_duties(data, settings) == []


@pytest.mark.parametrize("expiry_date, reported", [
    ("2026-11-29", True),   # expired yesterday
    ("2026-11-30", False),  # last day of validity
    ("2027-03-01", False),
])
def test_c03_boundary_on_exception_expiry(settings, expiry_date, reported):
    data = build_data(
        [employee()], [account()], BOTH_PAYMENT_RIGHTS, [exception("E1", "R-PAY", expiry_date)]
    )
    findings = check_segregation_of_duties(data, settings)
    assert bool(findings) is reported
    if reported:
        assert findings[0]["aggravating_factor"] == "Expired exception"


def test_c03_exception_for_another_rule_does_not_help(settings):
    data = build_data(
        [employee()], [account()], BOTH_PAYMENT_RIGHTS,
        [exception("E1", "R-TRADE", "2027-03-01")],
    )
    assert keys(check_segregation_of_duties(data, settings)) == ["E1|R-PAY"]


# ---------- C04 Dormant accounts ----------

@pytest.mark.parametrize("last_login, reported", [
    ("2026-08-31", True),   # 91 days
    ("2026-09-01", False),  # exactly 90 days
    ("2026-11-20", False),
])
def test_c04_boundary_on_last_login(settings, last_login, reported):
    data = build_data([employee()], [account(last_login=last_login)])
    assert bool(check_dormant_accounts(data, settings)) is reported


@pytest.mark.parametrize("created_date, reported", [
    ("2026-08-31", True),   # never used, created 91 days ago
    ("2026-09-01", False),  # exactly 90 days
    ("2026-11-10", False),  # 20 days
])
def test_c04_boundary_on_never_used_account(settings, created_date, reported):
    data = build_data([employee()], [account(created_date=created_date, last_login=None)])
    assert bool(check_dormant_accounts(data, settings)) is reported


def test_c04_account_already_reported_as_leaver_is_excluded(settings):
    data = build_data(
        [employee(termination_date="2026-05-01")], [account(last_login="2026-04-01")]
    )
    assert keys(check_leavers(data, settings)) == ["A1"]
    assert check_dormant_accounts(data, settings) == []


def test_c04_disabled_account_is_not_reported(settings):
    data = build_data([employee()], [account(last_login="2025-01-01", status="disabled")])
    assert check_dormant_accounts(data, settings) == []


# ---------- C05 Privileged accounts ----------

@pytest.mark.parametrize("privileged, mfa, status, reported", [
    (True, False, "active", True),
    (True, True, "active", False),
    (False, False, "active", False),    # boundary: no MFA, but a standard account
    (True, False, "disabled", False),   # boundary: exposed, but already disabled
])
def test_c05_privileged_without_mfa(settings, privileged, mfa, status, reported):
    data = build_data(
        [employee()], [account(is_privileged=privileged, mfa_enabled=mfa, status=status)]
    )
    assert bool(check_privileged_accounts(data, settings)) is reported


# ---------- C06 Orphan accounts ----------

@pytest.mark.parametrize("employee_id, reported", [("E1", False), ("E404", True), (None, True)])
def test_c06_personal_account(settings, employee_id, reported):
    data = build_data([employee()], [account(employee_id=employee_id)])
    assert bool(check_orphan_accounts(data, settings)) is reported


@pytest.mark.parametrize("owner_id, reported", [("E1", False), ("E404", True), (None, True)])
def test_c06_service_account(settings, owner_id, reported):
    data = build_data(
        [employee()], [account(account_type="service", employee_id=None, owner_id=owner_id)]
    )
    assert bool(check_orphan_accounts(data, settings)) is reported


@pytest.mark.parametrize("departure, reported", [("2026-11-29", True), ("2026-11-30", False)])
def test_c06_boundary_on_owner_departure(settings, departure, reported):
    data = build_data(
        [employee(termination_date=departure)],
        [account(account_type="service", employee_id=None, owner_id="E1")],
    )
    assert bool(check_orphan_accounts(data, settings)) is reported


def test_c06_personal_account_of_a_leaver_belongs_to_c01_only(settings):
    data = build_data([employee(termination_date="2026-05-01")], [account()])
    assert check_orphan_accounts(data, settings) == []


# ---------- all controls ----------

def test_clean_data_gives_an_empty_table(settings):
    findings = run_all_controls(build_data([employee()], [account()]), settings)
    assert findings.empty
    assert "control_id" in findings.columns
