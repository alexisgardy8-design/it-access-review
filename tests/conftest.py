"""Small hand-written data sets. Each test only states what matters to it."""

import pandas as pd
import pytest

from src.config import load_settings


@pytest.fixture
def settings():
    """Real settings, with the values that the tests rely on fixed here."""
    settings = load_settings()
    settings["audit_date"] = pd.Timestamp("2026-11-30")
    settings["thresholds"] = {"mover_grace_days": 30, "dormant_days": 90}
    settings["scoring"] = {
        "control_weights": {"C01": 5, "C02": 3, "C03": 5, "C04": 2, "C05": 4, "C06": 4},
        "aggravating_bonus": 3,
        "severity_thresholds": {"Critical": 15, "High": 10, "Medium": 5},
    }
    return settings


def employee(employee_id="E1", **changes):
    row = {
        "employee_id": employee_id, "name": "Test Person", "department": "Finance",
        "previous_department": None, "transfer_date": None, "manager_id": None,
        "hire_date": "2020-01-01", "termination_date": None, "status": "active",
    }
    return row | changes


def account(account_id="A1", **changes):
    row = {
        "account_id": account_id, "application": "Payments", "employee_id": "E1",
        "account_type": "personal", "owner_id": None, "status": "active",
        "created_date": "2020-01-01", "last_login": "2026-11-20",
        "is_privileged": False, "mfa_enabled": True,
    }
    return row | changes


def right(account_id, role, granted_date="2020-01-01"):
    return {
        "account_id": account_id, "role": role, "granted_date": granted_date,
        "approver_id": "E9",
    }


def exception(employee_id, rule_id, expiry_date):
    return {
        "employee_id": employee_id, "rule_id": rule_id, "approved_by": "E9",
        "expiry_date": expiry_date,
    }


def build_data(employees=(), accounts=(), rights=(), exceptions=()):
    """Turn lists of rows into the same tables as load_data()."""
    def table(rows, template, dates):
        frame = pd.DataFrame(list(rows), columns=list(template))
        for column in dates:
            frame[column] = pd.to_datetime(frame[column])
        return frame

    accounts_table = table(accounts, account(), ["created_date", "last_login"])
    for column in ("is_privileged", "mfa_enabled"):
        accounts_table[column] = accounts_table[column].astype(bool)
    return {
        "employees": table(
            employees, employee(), ["transfer_date", "hire_date", "termination_date"]
        ),
        "accounts": accounts_table,
        "entitlements": table(rights, right("A1", "X"), ["granted_date"]),
        "sod_exceptions": table(exceptions, exception("E1", "R", None), ["expiry_date"]),
        "applications": pd.DataFrame({
            "application": ["Trade Capture", "Settlement", "Payments", "Portal"],
            "description": "", "criticality": [3, 2, 3, 1],
        }),
        "sod_rules": pd.DataFrame(
            [
                ["R-PAY", "Create and approve a payment",
                 "Payments", "PAYMENT_CREATE", "Payments", "PAYMENT_APPROVE"],
                ["R-TRADE", "Enter and settle a trade",
                 "Trade Capture", "TRADE_ENTER", "Settlement", "TRADE_SETTLE"],
            ],
            columns=["rule_id", "description", "application_a", "role_a",
                     "application_b", "role_b"],
        ),
        "role_model": pd.DataFrame(
            [
                ["Back Office", "Payments", "PAYMENT_CREATE"],
                ["Back Office", "Payments", "PAYMENT_VIEW"],
                ["Finance", "Payments", "PAYMENT_VIEW"],
            ],
            columns=["department", "application", "role"],
        ),
    }
