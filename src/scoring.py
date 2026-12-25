"""Turn raw findings into prioritised findings.

risk_score = control weight (1-5) x application criticality (1-3)
             + a fixed bonus if an aggravating factor applies
"""

SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]

# Fields required for every finding, followed by the supporting fields.
OUTPUT_COLUMNS = [
    "finding_id", "control_id", "employee_id", "account_id", "application", "description",
    "evidence", "risk_score", "severity", "recommendation",
    "department", "aggravating_factor", "anomaly_key",
]


def highest_criticality(applications, criticality):
    """Criticality of the most sensitive application of a finding.

    A segregation of duties finding can name two applications: "App A; App B".
    """
    return max(criticality[name] for name in applications.split("; "))


def compute_score(control_id, criticality, has_aggravating_factor, scoring):
    """Apply the risk formula to one finding."""
    score = scoring["control_weights"][control_id] * criticality
    return score + scoring["aggravating_bonus"] if has_aggravating_factor else score


def to_severity(score, scoring):
    """Convert a score with the minimum scores set in settings.yaml."""
    for level in SEVERITY_ORDER[:-1]:
        if score >= scoring["severity_thresholds"][level]:
            return level
    return "Low"


def score_findings(findings, applications, settings):
    """Add score, severity and a finding_id, with the highest risks first."""
    scoring = settings["scoring"]
    criticality = applications.set_index("application")["criticality"].to_dict()
    scored = findings.copy()
    scored["risk_score"] = [
        compute_score(
            row.control_id, highest_criticality(row.application, criticality),
            bool(row.aggravating_factor), scoring,
        )
        for row in findings.itertuples()
    ]
    scored["severity"] = [to_severity(score, scoring) for score in scored["risk_score"]]
    scored = scored.sort_values(
        ["risk_score", "control_id", "anomaly_key"], ascending=[False, True, True]
    ).reset_index(drop=True)
    # Numbered inside each control: C01-001, C01-002...
    rank = scored.groupby("control_id").cumcount() + 1
    scored["finding_id"] = scored["control_id"] + "-" + rank.astype(str).str.zfill(3)
    return scored[OUTPUT_COLUMNS]
