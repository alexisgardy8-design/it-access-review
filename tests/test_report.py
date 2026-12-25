"""The Excel file, the report and the README must show the same figures."""

import pytest
from openpyxl import load_workbook

from src.config import PROJECT_ROOT, load_data, load_settings
from src.controls import run_all_controls
from src.report import (
    CONTROL_NAMES, SEVERITY_COLORS, build_markdown_report, compute_key_figures,
    count_by_control, markdown_results_table, write_excel,
)
from src.scoring import score_findings
from tests.conftest import account, build_data, employee


@pytest.fixture(scope="module")
def audit():
    settings = load_settings()
    data = load_data(settings)
    findings = score_findings(run_all_controls(data, settings), data["applications"], settings)
    return {"settings": settings, "data": data, "findings": findings}


@pytest.fixture(scope="module")
def workbook(audit, tmp_path_factory):
    settings = audit["settings"] | {"paths": {"output": str(tmp_path_factory.mktemp("out"))}}
    return load_workbook(write_excel(audit["findings"], audit["data"], settings))


def read_summary(workbook):
    """Summary sheet as {label: [values]}."""
    return {
        row[0]: [v for v in row[1:] if v is not None]
        for row in workbook["Summary"].iter_rows(values_only=True) if row[0]
    }


def test_excel_sheets(workbook):
    assert workbook.sheetnames == ["Summary", "All findings", *CONTROL_NAMES]


def test_excel_rows_match_the_findings(audit, workbook):
    findings = audit["findings"]
    assert workbook["All findings"].max_row - 1 == len(findings)
    for control_id in CONTROL_NAMES:
        expected = (findings["control_id"] == control_id).sum()
        assert workbook[control_id].max_row - 1 == expected


def test_excel_summary_matches_the_findings(audit, workbook):
    summary = read_summary(workbook)
    for label, value in compute_key_figures(audit["findings"], audit["data"]).items():
        assert summary[label] == [value]
    for control_id, row in count_by_control(audit["findings"]).iterrows():
        label = f"{control_id} {CONTROL_NAMES[control_id]}" if control_id != "Total" else "Total"
        assert summary[label] == row.tolist()


def test_excel_has_filters_and_severity_colors(workbook):
    sheet = workbook["All findings"]
    assert sheet.auto_filter.ref == sheet.dimensions
    column = [cell.value for cell in sheet[1]].index("severity") + 1
    for row in range(2, sheet.max_row + 1):
        cell = sheet.cell(row=row, column=column)
        assert cell.fill.fgColor.rgb.endswith(SEVERITY_COLORS[cell.value][0])


def test_report_has_every_required_field_for_each_control(audit):
    report = build_markdown_report(audit["findings"], audit["data"], audit["settings"])
    assert markdown_results_table(audit["findings"]) in report
    details = report.split("## 5. Detailed findings")[1]
    for field in ["Condition", "Criteria", "Risk", "Potential root cause", "Recommendation",
                  "Action owner", "Target date"]:
        assert details.count(f"**{field}") == len(CONTROL_NAMES), field


def test_committed_deliverables_are_up_to_date(audit):
    """The files in output/ are the ones that the current code produces."""
    output = PROJECT_ROOT / "output"
    report = build_markdown_report(audit["findings"], audit["data"], audit["settings"])
    assert (output / "audit_report.md").read_text(encoding="utf-8") == report
    summary = read_summary(load_workbook(output / "findings.xlsx"))
    assert summary["Findings"] == [len(audit["findings"])]


def test_report_without_findings(settings):
    data = build_data([employee()], [account()])
    findings = score_findings(run_all_controls(data, settings), data["applications"], settings)
    report = build_markdown_report(findings, data, settings)
    assert "**0 findings**" in report
    assert "### C0" not in report


def test_readme_shows_the_computed_figures(audit):
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    assert markdown_results_table(audit["findings"]) in readme
    figures = compute_key_figures(audit["findings"], audit["data"])
    for label in ["Accounts in scope", "Active accounts tested", "Findings",
                  "Critical findings", "Accounts with at least one finding"]:
        assert f"- {label}: {figures[label]}\n" in readme
