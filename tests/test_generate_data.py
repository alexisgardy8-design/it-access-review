"""Checks on the generated population."""

import pandas as pd
import pytest

from src.config import load_settings
from src.generate_data import generate_data


@pytest.fixture(scope="module")
def tables():
    return generate_data(load_settings())


def test_generation_is_reproducible(tables):
    second_run = generate_data(load_settings())
    for name, table in tables.items():
        pd.testing.assert_frame_equal(table, second_run[name])


def test_volumes(tables):
    assert len(tables["employees"]) == 1000
    assert len(tables["applications"]) == 8
    assert tables["employees"]["department"].nunique() == 10


def test_identifiers_are_unique(tables):
    assert tables["employees"]["employee_id"].is_unique
    assert tables["accounts"]["account_id"].is_unique
    assert not tables["expected_findings"].duplicated().any()


def test_references_are_consistent(tables):
    assert set(tables["accounts"]["application"]) <= set(tables["applications"]["application"])
    assert set(tables["entitlements"]["account_id"]) <= set(tables["accounts"]["account_id"])


def test_dates_are_plausible(tables):
    audit_date = load_settings()["audit_date"]
    accounts = tables["accounts"]
    used = accounts[accounts["last_login"].notna()]
    assert (used["last_login"] >= used["created_date"]).all()
    assert (used["last_login"] <= audit_date).all()
    owned = accounts.merge(tables["employees"], on="employee_id")
    assert (owned["created_date"] >= owned["hire_date"]).all()


def test_every_control_has_expected_anomalies_and_traps_do_not_overlap(tables):
    expected = tables["expected_findings"]
    assert set(expected["control_id"]) == {"C01", "C02", "C03", "C04", "C05", "C06"}
    keys = ["control_id", "anomaly_key"]
    assert tables["trap_cases"].merge(expected, on=keys).empty
