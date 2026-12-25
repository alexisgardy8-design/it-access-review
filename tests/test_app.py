"""Run the dashboard without a browser and check that the filters work."""

import pytest
from streamlit.testing.v1 import AppTest

from src.config import PROJECT_ROOT, load_data, load_settings
from src.controls import run_all_controls
from src.scoring import score_findings


@pytest.fixture(scope="module")
def findings():
    settings = load_settings()
    data = load_data(settings)
    return score_findings(run_all_controls(data, settings), data["applications"], settings)


@pytest.fixture
def app():
    app = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception
    return app


def shown(app):
    return app.dataframe[0].value


def test_dashboard_shows_every_finding(app, findings):
    assert app.metric[0].value == str(len(findings))
    assert len(shown(app)) == len(findings)


def test_department_filter(app, findings):
    app.multiselect[0].select("Front Office").run()
    assert set(shown(app)["department"]) == {"Front Office"}
    assert len(shown(app)) == (findings["department"] == "Front Office").sum()


def test_application_filter_includes_findings_on_two_applications(app, findings):
    app.multiselect[1].select("Settlement").run()
    expected = findings["application"].str.contains("Settlement")
    assert len(shown(app)) == expected.sum()
    assert "Trade Capture; Settlement" in set(shown(app)["application"])


def test_severity_filter_updates_the_figures(app, findings):
    app.multiselect[2].select("Critical").run()
    critical = str((findings["severity"] == "Critical").sum())
    assert app.metric[0].value == app.metric[1].value == critical


def test_filters_are_combined(app, findings):
    app.multiselect[0].select("Treasury").run()
    app.multiselect[2].select("Medium").run()
    expected = (findings["department"] == "Treasury") & (findings["severity"] == "Medium")
    assert expected.any()
    assert len(shown(app)) == expected.sum()


def test_no_match_shows_a_message(app):
    app.multiselect[0].select("Unassigned").run()
    app.multiselect[2].select("Low").run()
    assert not app.exception
    assert app.info[0].value == "No finding matches these filters."
