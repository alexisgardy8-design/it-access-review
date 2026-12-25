"""Write the two deliverables: findings.xlsx and audit_report.md.

Both use the same scored findings and the same summary, so figures always agree.
"""

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from src.config import resolve_path
from src.scoring import SEVERITY_ORDER

CONTROL_NAMES = {
    "C01": "Leavers",
    "C02": "Movers",
    "C03": "Segregation of duties",
    "C04": "Dormant accounts",
    "C05": "Privileged accounts without MFA",
    "C06": "Orphan accounts",
}

# Background and text colours for each severity level.
SEVERITY_COLORS = {
    "Critical": ("DC3C3D", "FFFFFF"),
    "High": ("F18A59", "191919"),
    "Medium": ("FBB315", "191919"),
    "Low": ("E0E0E0", "191919"),
}
HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
COLUMN_WIDTHS = {
    "finding_id": 12, "control_id": 11, "employee_id": 13, "account_id": 17, "application": 27,
    "description": 48, "evidence": 62, "risk_score": 11, "severity": 11, "recommendation": 58,
    "department": 18, "aggravating_factor": 24, "anomaly_key": 16,
}

# Audit wording for each control. {grace} and {dormant} come from settings.yaml.
AUDIT_TEXTS = {
    "C01": {
        "criteria": "Access must be removed once employment ends "
                    "(ISO/IEC 27001:2022 A.5.18 and A.6.5).",
        "risk": "A former employee, or anyone who obtains the credentials, can still read data "
                "or enter transactions.",
        "cause": "Departures may not be sent from HR to IT in time, or accounts may be closed "
                 "manually, application by application.",
        "recommendation": "Disable the accounts listed, investigate every login made after "
                          "departure, and trigger account closure from the HR departure event.",
        "owner": "Head of IT Operations, with HR",
    },
    "C02": {
        "criteria": "Rights must match the current job. Former rights must be removed within "
                    "{grace} days of a transfer (ISO/IEC 27001:2022 A.5.18).",
        "risk": "Rights accumulate over a career, beyond what the job requires, and can end up "
                "creating incompatible combinations.",
        "cause": "The transfer process may grant new rights without asking the former manager "
                 "to remove the old ones.",
        "recommendation": "Remove the leftover roles and add a removal step, signed off by both "
                          "managers, to the transfer process.",
        "owner": "Heads of the receiving departments, with IT Operations",
    },
    "C03": {
        "criteria": "No one may hold two incompatible rights without a valid, approved exception "
                    "(ISO/IEC 27001:2022 A.5.3).",
        "risk": "One person can start and complete a sensitive operation alone, which makes "
                "fraud or an undetected error possible.",
        "cause": "Requests may be approved one application at a time, without checking existing "
                 "rights. Exceptions may not be tracked until they expire.",
        "recommendation": "Remove one of the two rights in each case. Where that is not possible, "
                          "approve a time-limited exception with a compensating control. Check "
                          "the rules before granting access.",
        "owner": "Business application owners, with Risk",
    },
    "C04": {
        "criteria": "Accounts without a login for more than {dormant} days must be reviewed and "
                    "disabled if no longer needed (ISO/IEC 27001:2022 A.5.18).",
        "risk": "An unused account can be compromised without its holder noticing.",
        "cause": "Inactivity may not be monitored, or access may be granted by default to people "
                 "who do not need it.",
        "recommendation": "Confirm the need with line managers, disable the other accounts, and "
                          "automate a regular inactivity review.",
        "owner": "Business application owners",
    },
    "C05": {
        "criteria": "Privileged access must be restricted and protected by strong authentication "
                    "(ISO/IEC 27001:2022 A.8.2 and A.8.5).",
        "risk": "A single stolen password is enough to change data, settings or production code.",
        "cause": "MFA may have been rolled out to standard users first, or some applications may "
                 "not support it.",
        "recommendation": "Enforce MFA on the accounts listed and block privileged access "
                          "without it.",
        "owner": "Head of IT Operations",
    },
    "C06": {
        "criteria": "Every account must be linked to an identified person or an active owner "
                    "(ISO/IEC 27001:2022 A.5.16).",
        "risk": "No one answers for the account: its use cannot be explained and its rights are "
                "never reviewed.",
        "cause": "Accounts may be created outside the standard process, or ownership may not be "
                 "handed over when the owner leaves.",
        "recommendation": "Find an owner for each account or disable it, and require an active "
                          "owner for every new service account.",
        "owner": "Head of IT Operations",
    },
}


# ---------- figures shared by every deliverable ----------

def count_by_control(findings):
    """One row per control and one column per severity, plus totals."""
    table = pd.crosstab(findings["control_id"], findings["severity"])
    table = table.reindex(index=list(CONTROL_NAMES), columns=SEVERITY_ORDER, fill_value=0)
    table["Total"] = table.sum(axis=1)
    table.loc["Total"] = table.sum()
    return table


def count_flagged_accounts(findings):
    """Distinct accounts, since one account can appear in several findings."""
    return findings["account_id"].str.split("; ").explode().nunique()


def compute_key_figures(findings, data):
    """Scope and headline figures."""
    accounts = data["accounts"]
    active = int((accounts["status"] == "active").sum())
    flagged = int(count_flagged_accounts(findings))
    return {
        "Employees in scope": len(data["employees"]),
        "Applications in scope": len(data["applications"]),
        "Accounts in scope": len(accounts),
        "Active accounts tested": active,
        "Findings": len(findings),
        "Critical findings": int((findings["severity"] == "Critical").sum()),
        "Accounts with at least one finding": flagged,
        "Share of active accounts with a finding": f"{flagged / active:.1%}" if active else "n/a",
    }


def markdown_results_table(findings):
    """Results by control and severity, also displayed in the README."""
    lines = [
        "| Control | " + " | ".join(SEVERITY_ORDER) + " | Total |",
        "|---|" + "---:|" * (len(SEVERITY_ORDER) + 1),
    ]
    for control_id, row in count_by_control(findings).iterrows():
        name = f"{control_id} {CONTROL_NAMES[control_id]}" if control_id != "Total" else "Total"
        lines.append(f"| {name} | " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


# ---------- Excel ----------

def style_header(sheet, row, columns):
    """White bold text on a dark background."""
    for column in range(1, columns + 1):
        cell = sheet.cell(row=row, column=column)
        cell.fill = HEADER_FILL
        cell.font = Font(bold=True, color="FFFFFF")


def color_severity(cell, severity):
    """Apply the colour of a severity level to a cell."""
    background, text = SEVERITY_COLORS[severity]
    cell.fill = PatternFill("solid", fgColor=background)
    cell.font = Font(bold=True, color=text)


def write_findings_sheet(workbook, title, findings):
    """One row per finding, with filters, frozen header and severity colours."""
    sheet = workbook.create_sheet(title)
    columns = list(findings.columns)
    sheet.append(columns)
    style_header(sheet, 1, len(columns))
    for row in findings.itertuples(index=False):
        sheet.append(list(row))
    severity_column = columns.index("severity") + 1
    for row in range(2, len(findings) + 2):
        cell = sheet.cell(row=row, column=severity_column)
        color_severity(cell, cell.value)
    for index, column in enumerate(columns, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = COLUMN_WIDTHS[column]
    sheet.freeze_panes = "B2"
    sheet.auto_filter.ref = sheet.dimensions


def write_summary_sheet(workbook, findings, data, settings):
    """Key figures, then findings by control and severity."""
    sheet = workbook.create_sheet("Summary")
    sheet.append(["IT Access Review - Summary"])
    sheet["A1"].font = Font(bold=True, size=14)
    sheet.append([f"Audit date: {settings['audit_date']:%Y-%m-%d} - fictional data"])
    sheet.append([])
    for label, value in compute_key_figures(findings, data).items():
        sheet.append([label, value])
        sheet.cell(row=sheet.max_row, column=2).alignment = Alignment(horizontal="right")
    sheet.append([])

    sheet.append(["Control", *SEVERITY_ORDER, "Total"])
    header_row = sheet.max_row
    style_header(sheet, header_row, len(SEVERITY_ORDER) + 2)
    for index, severity in enumerate(SEVERITY_ORDER, start=2):
        color_severity(sheet.cell(row=header_row, column=index), severity)
    for control_id, row in count_by_control(findings).iterrows():
        name = f"{control_id} {CONTROL_NAMES[control_id]}" if control_id != "Total" else "Total"
        sheet.append([name, *(int(value) for value in row)])
    for cell in sheet[sheet.max_row]:
        cell.font = Font(bold=True)

    sheet.column_dimensions["A"].width = 42
    for index in range(2, len(SEVERITY_ORDER) + 3):
        sheet.column_dimensions[get_column_letter(index)].width = 12


def write_excel(findings, data, settings):
    """Create findings.xlsx: Summary, All findings and one sheet per control."""
    workbook = Workbook()
    workbook.remove(workbook.active)
    write_summary_sheet(workbook, findings, data, settings)
    write_findings_sheet(workbook, "All findings", findings)
    for control_id in CONTROL_NAMES:
        write_findings_sheet(
            workbook, control_id, findings[findings["control_id"] == control_id]
        )
    path = resolve_path(settings, "output") / "findings.xlsx"
    workbook.save(path)
    return path


# ---------- Markdown report ----------

def target_date(findings, settings):
    """Audit date plus the delay allowed for the highest severity found."""
    highest = next(s for s in SEVERITY_ORDER if (findings["severity"] == s).any())
    delay = pd.Timedelta(days=settings["remediation_days"][highest])
    return f"{settings['audit_date'] + delay:%Y-%m-%d}", highest


def describe_condition(control_id, findings):
    """The facts for one control: volume, severity, aggravating factors, example."""
    severities = findings["severity"].value_counts()
    split = ", ".join(f"{severities[s]} {s}" for s in SEVERITY_ORDER if s in severities)
    sentences = [f"{len(findings)} findings ({split})."]
    factors = findings.loc[findings["aggravating_factor"] != "", "aggravating_factor"]
    for factor, count in factors.value_counts().items():
        sentences.append(f"Aggravating factor \"{factor.lower()}\": {count}.")
    example = findings.iloc[0]
    sentences.append(
        f"Highest-ranked case: {example['finding_id']}, {example['application']}, "
        f"account {example['account_id']} ({example['evidence']})."
    )
    return " ".join(sentences)


def finding_section(control_id, findings, settings):
    """One audit finding, in the usual condition / criteria / risk structure."""
    thresholds = settings["thresholds"]
    texts = {
        key: text.format(
            grace=thresholds["mover_grace_days"], dormant=thresholds["dormant_days"]
        )
        for key, text in AUDIT_TEXTS[control_id].items()
    }
    due, highest = target_date(findings, settings)
    return "\n".join([
        f"### {control_id} - {CONTROL_NAMES[control_id]}",
        "",
        f"- **Condition:** {describe_condition(control_id, findings)}",
        f"- **Criteria:** {texts['criteria']}",
        f"- **Risk:** {texts['risk']}",
        f"- **Potential root cause (to be confirmed in interviews):** {texts['cause']}",
        f"- **Recommendation:** {texts['recommendation']}",
        f"- **Action owner (proposed):** {texts['owner']}",
        f"- **Target date (proposed):** {due}, based on the highest severity found ({highest})",
        "",
    ])


def executive_summary(findings, figures):
    """A few sentences a manager can read on their own."""
    totals = findings["control_id"].value_counts()
    critical = findings[findings["severity"] == "Critical"]["control_id"].value_counts()
    lines = [
        f"The review tested {figures['Active accounts tested']} active accounts across "
        f"{figures['Applications in scope']} applications and raised "
        f"**{figures['Findings']} findings**, of which "
        f"**{figures['Critical findings']} are Critical**. They concern "
        f"{figures['Accounts with at least one finding']} distinct accounts, "
        f"{figures['Share of active accounts with a finding']} of the active accounts.",
        "",
    ]
    if not critical.empty:
        lines += [
            "Critical findings by control: "
            + ", ".join(f"{CONTROL_NAMES[c].lower()} ({n})" for c, n in critical.items())
            + ". They should be handled first.",
            "",
        ]
    if not totals.empty:
        lines += [
            f"The largest volume comes from {CONTROL_NAMES[totals.index[0]].lower()} "
            f"({totals.iloc[0]} findings).",
            "",
        ]
    return "\n".join(lines)


def build_markdown_report(findings, data, settings):
    """Assemble the full audit report."""
    figures = compute_key_figures(findings, data)
    thresholds, scoring = settings["thresholds"], settings["scoring"]
    levels = scoring["severity_thresholds"]
    sections = [
        finding_section(control_id, findings[findings["control_id"] == control_id], settings)
        for control_id in CONTROL_NAMES
        if (findings["control_id"] == control_id).any()
    ]
    return "\n".join([
        "# IT Access Review - Audit Report",
        "",
        f"Audit date: {settings['audit_date']:%Y-%m-%d}",
        "",
        "> Fictional bank and generated data. No real company, person or system is described.",
        "",
        "## 1. Executive summary",
        "",
        executive_summary(findings, figures),
        markdown_results_table(findings),
        "",
        "## 2. Scope",
        "",
        *(f"- {label}: {value}" for label, value in figures.items() if "scope" in label),
        f"- Active accounts tested: {figures['Active accounts tested']} "
        "(disabled accounts are excluded)",
        "- Applications: " + ", ".join(data["applications"]["application"]),
        "",
        "## 3. Methodology",
        "",
        "HR data, accounts and access rights were compared on the full population, without "
        "sampling. Six automated controls were applied:",
        "",
        "- **C01:** personal accounts still active after the departure date.",
        "- **C02:** rights of the former department kept more than "
        f"{thresholds['mover_grace_days']} days after a transfer.",
        "- **C03:** incompatible rights held by one person, within or across applications, "
        "without a valid exception.",
        f"- **C04:** no login for more than {thresholds['dormant_days']} days, or never used and "
        f"created more than {thresholds['dormant_days']} days ago. Accounts reported in C01 are "
        "excluded.",
        "- **C05:** privileged accounts without MFA.",
        "- **C06:** personal accounts without a matching employee, and service accounts without "
        "an active owner.",
        "",
        "Risk score = control weight x application criticality, plus "
        f"{scoring['aggravating_bonus']} if an aggravating factor applies. "
        f"Critical: {levels['Critical']} or more. High: {levels['High']} or more. "
        f"Medium: {levels['Medium']} or more. Low: below {levels['Medium']}.",
        "",
        "## 4. Limitations",
        "",
        "- The data is generated, and its anomalies were injected on purpose. Volumes and rates "
        "say nothing about a real bank.",
        "- The review is a snapshot at the audit date. Rights removed earlier are not visible.",
        "- HR data is taken as correct. An error in a departure date changes the result.",
        "- A finding shows that an access exists, not that it was misused.",
        "- One account can appear under several controls, so findings and accounts differ.",
        "- Rights outside the role model are only tested through transfers (C02) and "
        "incompatible combinations (C03).",
        "- Root causes are hypotheses to be confirmed in interviews. Owners and dates are "
        "proposals to be agreed with management.",
        "",
        "## 5. Detailed findings",
        "",
        "The full list is in `findings.xlsx`.",
        "",
        *sections,
    ])


def write_markdown_report(findings, data, settings):
    """Save audit_report.md."""
    path = resolve_path(settings, "output") / "audit_report.md"
    path.write_text(
        build_markdown_report(findings, data, settings), encoding="utf-8", newline="\n"
    )
    return path
