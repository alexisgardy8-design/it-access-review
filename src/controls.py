"""Access review controls: one function per control.

Each control receives the data dictionary and the settings, and returns a list
of findings. Only active accounts are tested. Scores are added in scoring.py.
"""

import pandas as pd

NO_DEPARTMENT = "Unassigned"


# ---------- helpers ----------

def format_date(value):
    """Dates are written as YYYY-MM-DD in every deliverable."""
    return "never" if pd.isna(value) else value.strftime("%Y-%m-%d")


def active_accounts(data):
    """Active accounts, with the HR data of the holder when there is one."""
    accounts = data["accounts"]
    accounts = accounts[accounts["status"] == "active"]
    hr_columns = [
        "employee_id", "department", "previous_department", "transfer_date", "termination_date",
    ]
    return accounts.merge(data["employees"][hr_columns], on="employee_id", how="left")


def has_left(termination_date, audit_date):
    """True when the departure is strictly before the audit date."""
    return termination_date < audit_date


def make_finding(control_id, account, description, evidence, recommendation,
                 aggravating_factor="", anomaly_key=None):
    """Build one finding from an account row."""
    employee_id, department = account["employee_id"], account["department"]
    return {
        "control_id": control_id,
        "employee_id": "" if pd.isna(employee_id) else employee_id,
        "account_id": account["account_id"],
        "application": account["application"],
        "description": description,
        "evidence": evidence,
        "recommendation": recommendation,
        "department": NO_DEPARTMENT if pd.isna(department) else department,
        "aggravating_factor": aggravating_factor,
        "anomaly_key": anomaly_key or account["account_id"],
    }


# ---------- controls ----------

def check_leavers(data, settings):
    """C01: personal account still active after the employee left."""
    accounts = active_accounts(data)
    leavers = accounts[
        (accounts["account_type"] == "personal")
        & has_left(accounts["termination_date"], settings["audit_date"])
    ]
    findings = []
    for _, account in leavers.iterrows():
        used_after = account["last_login"] > account["termination_date"]
        findings.append(make_finding(
            "C01", account,
            "Personal account still active after the employee's departure",
            f"Departure: {format_date(account['termination_date'])}; "
            f"last login: {format_date(account['last_login'])}",
            "Disable the account now"
            + (" and investigate the logins made after departure" if used_after else ""),
            "Login after departure" if used_after else "",
        ))
    return findings


def check_movers(data, settings):
    """C02: rights of the former department kept after the grace period.

    A right is a leftover when it was granted before the transfer, belongs to
    the former department and is not part of the new one.
    """
    accounts = active_accounts(data)
    days_since_transfer = (settings["audit_date"] - accounts["transfer_date"]).dt.days
    movers = accounts[
        (accounts["account_type"] == "personal")
        & (days_since_transfer > settings["thresholds"]["mover_grace_days"])
    ]
    role_model = set(data["role_model"].itertuples(index=False, name=None))
    rights = movers.merge(data["entitlements"], on="account_id")

    findings = []
    for _, group in rights.groupby("account_id"):
        account = group.iloc[0]
        leftover = sorted(
            right["role"] for _, right in group.iterrows()
            if right["granted_date"] <= right["transfer_date"]
            and (right["previous_department"], right["application"], right["role"]) in role_model
            and (right["department"], right["application"], right["role"]) not in role_model
        )
        if leftover:
            findings.append(make_finding(
                "C02", account,
                "Rights of the former department kept after an internal transfer",
                f"Moved from {account['previous_department']} to {account['department']} on "
                f"{format_date(account['transfer_date'])}; leftover roles: {', '.join(leftover)}",
                "Remove the leftover roles or have the new manager formally approve them",
                "Privileged account" if account["is_privileged"] else "",
            ))
    return findings


def check_segregation_of_duties(data, settings):
    """C03: one person holds two incompatible rights, in one or two applications.

    A valid exception removes the finding. An expired one is an aggravating factor.
    """
    accounts = active_accounts(data)
    rights = accounts.merge(data["entitlements"], on="account_id")
    rights = rights[rights["employee_id"].notna()]
    exceptions = data["sod_exceptions"]

    findings = []
    for _, rule in data["sod_rules"].iterrows():
        side_a = rights[
            (rights["application"] == rule["application_a"]) & (rights["role"] == rule["role_a"])
        ].drop_duplicates("employee_id")
        side_b = rights[
            (rights["application"] == rule["application_b"]) & (rights["role"] == rule["role_b"])
        ].drop_duplicates("employee_id").set_index("employee_id")

        for _, first in side_a.iterrows():
            employee_id = first["employee_id"]
            if employee_id not in side_b.index:
                continue
            second = side_b.loc[employee_id]
            expiry_dates = exceptions.loc[
                (exceptions["employee_id"] == employee_id)
                & (exceptions["rule_id"] == rule["rule_id"]),
                "expiry_date",
            ]
            # An exception is still valid on its expiry date.
            if (expiry_dates >= settings["audit_date"]).any():
                continue
            expired = not expiry_dates.empty

            finding = make_finding(
                "C03", first,
                f"Incompatible rights held by one person: {rule['description'].lower()}",
                f"{rule['rule_id']}: {rule['role_a']} ({rule['application_a']}) and "
                f"{rule['role_b']} ({rule['application_b']}); exception: "
                + (f"expired on {format_date(expiry_dates.max())}" if expired else "none"),
                "Remove one of the two rights, or approve a time-limited exception "
                "with a compensating control",
                "Expired exception" if expired else "",
                anomaly_key=f"{employee_id}|{rule['rule_id']}",
            )
            # Two accounts or two applications are listed when the rule spans both.
            for field in ("account_id", "application"):
                if first[field] != second[field]:
                    finding[field] = f"{first[field]}; {second[field]}"
            findings.append(finding)
    return findings


def check_dormant_accounts(data, settings):
    """C04: no login for too long, or never used since creation.

    Accounts already reported by C01 are excluded, to avoid double counting.
    """
    accounts = active_accounts(data)
    already_reported = {f["account_id"] for f in check_leavers(data, settings)}
    accounts = accounts[~accounts["account_id"].isin(already_reported)]
    # A never used account is measured from its creation date.
    reference_date = accounts["last_login"].fillna(accounts["created_date"])
    accounts = accounts.assign(inactive_days=(settings["audit_date"] - reference_date).dt.days)
    dormant = accounts[accounts["inactive_days"] > settings["thresholds"]["dormant_days"]]

    findings = []
    for _, account in dormant.iterrows():
        findings.append(make_finding(
            "C04", account,
            "Account never used since creation" if pd.isna(account["last_login"])
            else "Active account without a recent login",
            f"Created: {format_date(account['created_date'])}; "
            f"last login: {format_date(account['last_login'])}; "
            f"inactive for {account['inactive_days']} days",
            "Confirm the business need with the line manager, otherwise disable the account",
            "Privileged account" if account["is_privileged"] else "",
        ))
    return findings


def check_privileged_accounts(data, settings):
    """C05: privileged account without multi-factor authentication."""
    accounts = active_accounts(data)
    exposed = accounts[accounts["is_privileged"] & ~accounts["mfa_enabled"]]
    return [
        make_finding(
            "C05", account,
            "Privileged account without multi-factor authentication",
            f"Account type: {account['account_type']}; privileged: yes; MFA enabled: no; "
            f"last login: {format_date(account['last_login'])}",
            "Enforce MFA, or vault and rotate the credentials if it is a service account",
        )
        for _, account in exposed.iterrows()
    ]


def check_orphan_accounts(data, settings):
    """C06: personal account without a known employee, or service account
    without an active owner."""
    accounts = active_accounts(data)
    employees = data["employees"]
    known = set(employees["employee_id"])
    gone = set(employees.loc[
        has_left(employees["termination_date"], settings["audit_date"]), "employee_id"
    ])

    findings = []
    for _, account in accounts.iterrows():
        personal = account["account_type"] == "personal"
        holder = account["employee_id"] if personal else account["owner_id"]
        if pd.isna(holder):
            problem = "no employee recorded" if personal else "no owner recorded"
        elif holder not in known:
            problem = f"{holder} does not exist in HR data"
        elif holder in gone and not personal:  # personal accounts of leavers belong to C01
            problem = f"owner {holder} has left the bank"
        else:
            continue
        findings.append(make_finding(
            "C06", account,
            "Personal account without a matching employee" if personal
            else "Service account without an active owner",
            f"Account type: {account['account_type']}; {problem}",
            "Identify the holder, otherwise disable the account" if personal
            else "Assign an active owner, otherwise disable the account",
            "Privileged account" if account["is_privileged"] else "",
        ))
    return findings


CONTROLS = {
    "C01": check_leavers,
    "C02": check_movers,
    "C03": check_segregation_of_duties,
    "C04": check_dormant_accounts,
    "C05": check_privileged_accounts,
    "C06": check_orphan_accounts,
}

FINDING_FIELDS = [
    "control_id", "employee_id", "account_id", "application", "description", "evidence",
    "recommendation", "department", "aggravating_factor", "anomaly_key",
]


def run_all_controls(data, settings):
    """Run the six controls and return one table of findings."""
    findings = [f for control in CONTROLS.values() for f in control(data, settings)]
    return pd.DataFrame(findings, columns=FINDING_FIELDS)
