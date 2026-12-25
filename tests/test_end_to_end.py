"""Compare the controls with the anomalies injected in the generated data.

This validates that the rules are implemented as specified. It says nothing
about how the tool would perform on real data.
"""

import pandas as pd
import pytest

from src.config import DATE_COLUMNS, load_data, load_settings, resolve_path
from src.controls import run_all_controls
from src.generate_data import generate_data, write_data


def as_pairs(table):
    return set(zip(table["control_id"], table["anomaly_key"]))


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    """Generate the data in a temporary folder, then load and test it."""
    settings = load_settings()
    folder = tmp_path_factory.mktemp("data")
    settings["paths"]["data"] = str(folder)
    write_data(generate_data(settings), settings)
    return {
        "findings": run_all_controls(load_data(settings), settings),
        "expected": pd.read_csv(folder / "expected_findings.csv"),
        "traps": pd.read_csv(folder / "trap_cases.csv"),
        "folder": folder,
    }


@pytest.mark.parametrize("control_id", ["C01", "C02", "C03", "C04", "C05", "C06"])
def test_findings_match_expected_anomalies(results, control_id):
    found = {p for p in as_pairs(results["findings"]) if p[0] == control_id}
    expected = {p for p in as_pairs(results["expected"]) if p[0] == control_id}
    assert expected, "no anomaly injected for this control"
    assert expected - found == set(), "missed anomalies"
    assert found - expected == set(), "false positives"


def test_no_duplicate_findings(results):
    assert not results["findings"].duplicated(["control_id", "anomaly_key"]).any()


def test_no_trap_case_is_reported(results):
    assert results["traps"]["reason"].nunique() == 6
    assert as_pairs(results["traps"]) & as_pairs(results["findings"]) == set()


def test_committed_data_matches_the_generator(results):
    """The CSV files in data/ are the ones that the current code generates."""
    data_dir = resolve_path(load_settings(), "data")
    for name in [*DATE_COLUMNS, "expected_findings", "trap_cases"]:
        committed = (data_dir / f"{name}.csv").read_text(encoding="utf-8")
        assert committed == (results["folder"] / f"{name}.csv").read_text(encoding="utf-8"), name
