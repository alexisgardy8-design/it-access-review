"""Generate a fictional bank: employees, accounts, access rights and anomalies.

Method: build a clean population first, then inject anomalies and trap cases
on employees that nothing else has touched. Every injected anomaly is written
to expected_findings.csv at injection time. This module never calls the
controls, so the expected results stay independent from what they verify.
"""

import random

import pandas as pd

from src.config import load_settings, resolve_path

# application: (description, criticality from 1 to 3)
APPLICATIONS = {
    "Trade Capture": ("Entry and validation of trades", 3),
    "Settlement": ("Settlement of validated trades", 3),
    "Payments": ("Creation and approval of outgoing payments", 3),
    "General Ledger": ("Accounting entries and closing", 3),
    "Software Delivery": ("Source code and production deployments", 3),
    "Risk Limits": ("Trading limits by desk and by trader", 2),
    "HR Records": ("Employee files", 2),
    "Reporting Portal": ("Read-only management reports", 1),
}

# Share of the workforce in each department.
DEPARTMENT_WEIGHTS = {
    "Front Office": 16, "Middle Office": 11, "Back Office": 14, "Treasury": 6,
    "Risk": 10, "Finance": 11, "Financial Control": 7, "HR": 5,
    "IT Development": 12, "IT Operations": 8,
}

PRIVILEGED_ROLES = {"APP_ADMIN", "PROD_DEPLOY"}

# Moves whose leftover rights do not conflict with the new job...
SAFE_MOVES = [
    ("HR", "Finance"), ("Finance", "Treasury"),
    ("Risk", "Middle Office"), ("Middle Office", "Back Office"),
]
# ...and moves whose leftover rights also break a segregation of duties rule.
CONFLICTING_MOVES = [
    ("Front Office", "Middle Office", "SOD-01"),
    ("Back Office", "Treasury", "SOD-03"),
    ("Finance", "Financial Control", "SOD-04"),
]

FIRST_NAMES = [
    "Adele", "Bruno", "Carla", "Dario", "Elena", "Felix", "Greta", "Hugo",
    "Ines", "Jonas", "Katia", "Leo", "Mona", "Nils", "Olga", "Pablo",
    "Rania", "Sami", "Tessa", "Umar", "Vera", "Wim", "Yara", "Zeno",
]
LAST_NAMES = [
    "Abadie", "Brandt", "Castel", "Duval", "Ekman", "Ferrand", "Galli",
    "Hoffer", "Ivanov", "Jansen", "Keller", "Lindt", "Moreau", "Novak",
    "Olsen", "Perrin", "Quintana", "Rossi", "Sorel", "Tanaka", "Urban",
    "Vidal", "Weber", "Zeller",
]


class BankGenerator:
    """Holds the tables under construction as simple lists of dictionaries."""

    def __init__(self, settings, role_model, sod_rules):
        self.config = settings["generation"]
        self.anomalies = self.config["anomalies"]
        self.thresholds = settings["thresholds"]
        self.audit_date = settings["audit_date"]
        self.random = random.Random(settings["random_seed"])
        self.sod_rules = sod_rules.to_dict("records")
        self.role_model = {}  # department -> list of (application, role)
        for row in role_model.itertuples():
            self.role_model.setdefault(row.department, []).append((row.application, row.role))
        self.employees, self.accounts, self.entitlements = [], [], []
        self.exceptions, self.expected, self.traps = [], [], []
        self.available = []  # employees not used by any scenario yet

    # ---------- helpers ----------

    def days_ago(self, days):
        """Date located a number of days before the audit date."""
        return self.audit_date - pd.Timedelta(days=days)

    def expect(self, control_id, anomaly_key):
        """Record an anomaly that the controls must find."""
        self.expected.append({"control_id": control_id, "anomaly_key": anomaly_key})

    def trap(self, control_id, anomaly_key, reason):
        """Record a trap case that the controls must NOT report."""
        self.traps.append(
            {"control_id": control_id, "anomaly_key": anomaly_key, "reason": reason}
        )

    def take(self, department=None):
        """Reserve a random untouched employee, so that scenarios never overlap."""
        candidates = [
            e for e in self.available if department in (None, e["department"])
        ]
        employee = self.random.choice(candidates)
        self.available.remove(employee)
        return employee

    def accounts_of(self, employee):
        """All accounts of one employee."""
        return [a for a in self.accounts if a["employee_id"] == employee["employee_id"]]

    def add_account(self, application, employee_id=None, owner_id=None, created=None):
        """Create an active account. An owner_id or no employee means a service account."""
        created = created or self.days_ago(self.random.randint(400, 1500))
        age = (self.audit_date - created).days  # an account cannot be used before it exists
        account = {
            "account_id": f"A{len(self.accounts) + 1:05d}",
            "application": application,
            "employee_id": employee_id,
            "account_type": "personal" if employee_id else "service",
            "owner_id": owner_id,
            "status": "active",
            "created_date": created,
            "last_login": self.days_ago(self.random.randint(0, min(60, age))),
            "is_privileged": False,
            "mfa_enabled": self.random.random() < 0.7,
        }
        self.accounts.append(account)
        return account

    def add_role(self, account, role, granted, approver_id):
        """Grant a role. Privileged roles make the account privileged, with MFA."""
        self.entitlements.append({
            "account_id": account["account_id"],
            "role": role,
            "granted_date": granted,
            "approver_id": approver_id,
        })
        if role in PRIVILEGED_ROLES:
            account["is_privileged"] = True
            account["mfa_enabled"] = True

    def grant(self, employee, application, role, granted):
        """Grant a role to an employee, opening the account if it does not exist."""
        account = next(
            (a for a in self.accounts_of(employee) if a["application"] == application), None
        )
        if account is None:
            account = self.add_account(
                application, employee_id=employee["employee_id"], created=granted
            )
        self.add_role(account, role, granted, employee["manager_id"])
        return account

    # ---------- clean population ----------

    def create_employees(self):
        """Create the workforce. The first employee of a department manages it."""
        departments = list(DEPARTMENT_WEIGHTS)
        draws = self.random.choices(
            departments,
            weights=DEPARTMENT_WEIGHTS.values(),
            k=self.config["employees"] - len(departments),
        )
        managers = {d: f"E{i + 1:04d}" for i, d in enumerate(departments)}
        for index, department in enumerate(departments + draws):
            employee_id = f"E{index + 1:04d}"
            is_manager = index < len(departments)
            employee = {
                "employee_id": employee_id,
                "name": f"{self.random.choice(FIRST_NAMES)} {self.random.choice(LAST_NAMES)}",
                "department": department,
                "previous_department": None,
                "transfer_date": None,
                "manager_id": None if is_manager else managers[department],
                "hire_date": self.days_ago(self.random.randint(700, 4500)),
                "termination_date": None,
                "status": "active",
            }
            self.employees.append(employee)
            if not is_manager:
                self.available.append(employee)

    def create_standard_access(self):
        """Give each employee the rights that role_model.csv defines for the department."""
        for employee in self.employees:
            granted = employee["hire_date"] + pd.Timedelta(days=self.random.randint(0, 5))
            for application, role in self.role_model[employee["department"]]:
                # Only one IT Operations employee out of four administers applications.
                if role == "APP_ADMIN" and self.random.random() > 0.25:
                    continue
                self.grant(employee, application, role, granted)

    def terminate(self, employee, departure, disable_accounts):
        """Record a departure, with or without the expected account closure."""
        employee["termination_date"] = departure
        employee["status"] = "terminated"
        for account in self.accounts_of(employee):
            account["last_login"] = departure - pd.Timedelta(days=self.random.randint(0, 20))
            if disable_accounts:
                account["status"] = "disabled"

    def transfer(self, employee, new_department, days_ago):
        """Move an employee and grant the new rights. Old rights are left in place."""
        old_rights = self.role_model[employee["department"]]
        new_rights = self.role_model[new_department]
        moved_on = self.days_ago(days_ago)
        employee["previous_department"] = employee["department"]
        employee["department"] = new_department
        employee["transfer_date"] = moved_on
        employee["manager_id"] = next(
            e["employee_id"] for e in self.employees
            if e["department"] == new_department and e["manager_id"] is None
        )
        for application, role in new_rights:
            if (application, role) not in old_rights:
                self.grant(employee, application, role, moved_on)
        # Accounts that still carry a right outside the new job.
        leftover = {app for app, role in old_rights if (app, role) not in new_rights}
        return [a for a in self.accounts_of(employee) if a["application"] in leftover]

    def remove_old_rights(self, employee):
        """What a well-managed transfer looks like: old rights are removed."""
        allowed = self.role_model[employee["department"]]
        for account in self.accounts_of(employee):
            self.entitlements = [
                e for e in self.entitlements
                if e["account_id"] != account["account_id"]
                or (account["application"], e["role"]) in allowed
            ]
            if not any(e["account_id"] == account["account_id"] for e in self.entitlements):
                account["status"] = "disabled"

    def create_healthy_events(self):
        """Departures and transfers that were handled correctly."""
        for number in range(self.config["healthy_leavers"]):
            employee = self.take()
            self.terminate(employee, self.days_ago(self.random.randint(5, 600)), True)
            if number < self.config["traps_per_type"]:
                for account in self.accounts_of(employee):
                    self.trap("C01", account["account_id"], "leaver account already disabled")
        for number in range(self.config["healthy_movers"]):
            old, new = SAFE_MOVES[number % len(SAFE_MOVES)]
            employee = self.take(old)
            self.transfer(employee, new, self.random.randint(40, 600))
            self.remove_old_rights(employee)

    def create_service_accounts(self):
        """Technical accounts, each owned by an active IT Operations employee."""
        for _ in range(self.config["service_accounts"]):
            owner = self.take("IT Operations") if self.random.random() < 0.3 else self.employees[9]
            account = self.add_account(
                self.random.choice(list(APPLICATIONS)), owner_id=owner["employee_id"]
            )
            self.add_role(account, "BATCH_READ", account["created_date"], owner["employee_id"])

    # ---------- anomalies ----------

    def inject_leavers(self):
        """C01: the employee left but the accounts are still active."""
        total = self.anomalies["leavers"]
        with_login = self.anomalies["leavers_with_login_after_departure"]
        for number in range(total):
            employee = self.take()
            # The first ones left long ago: also dormant, but C04 must skip them.
            days = self.random.randint(20, 90) if number < with_login else 150 + number
            self.terminate(employee, self.days_ago(days), disable_accounts=False)
            for account in self.accounts_of(employee):
                if number < with_login:
                    account["last_login"] = self.days_ago(self.random.randint(1, days - 1))
                self.expect("C01", account["account_id"])

    def inject_movers(self):
        """C02 (and C03 for conflicting moves): old rights kept after a transfer."""
        moves = [(old, new, None) for old, new in SAFE_MOVES] + CONFLICTING_MOVES
        grace = self.thresholds["mover_grace_days"]
        for old, new, broken_rule in moves:
            for number in range(self.anomalies["movers_per_department_pair"]):
                employee = self.take(old)
                # The first case of each pair sits just above the limit.
                days = grace + 1 if number == 0 else self.random.randint(grace + 5, 400)
                for account in self.transfer(employee, new, days):
                    self.expect("C02", account["account_id"])
                if broken_rule:
                    self.expect("C03", f"{employee['employee_id']}|{broken_rule}")

    def add_conflict(self, rule):
        """Give the second right of a rule to someone who already holds the first."""
        first_right = (rule["application_a"], rule["role_a"])
        department = next(d for d, rights in self.role_model.items() if first_right in rights)
        employee = self.take(department)
        granted = self.days_ago(self.random.randint(30, 300))
        self.grant(employee, rule["application_b"], rule["role_b"], granted)
        return employee

    def add_exception(self, employee, rule, expiry):
        """Record a segregation of duties exception."""
        self.exceptions.append({
            "employee_id": employee["employee_id"],
            "rule_id": rule["rule_id"],
            "approved_by": self.employees[4]["employee_id"],  # head of Risk
            "expiry_date": expiry,
        })

    def inject_sod_conflicts(self):
        """C03: no exception, expired exception, or valid exception (trap)."""
        for rule in self.sod_rules:
            for _ in range(self.anomalies["sod_conflicts_per_rule"]):
                employee = self.add_conflict(rule)
                self.expect("C03", f"{employee['employee_id']}|{rule['rule_id']}")
            for _ in range(self.anomalies["sod_expired_exceptions_per_rule"]):
                employee = self.add_conflict(rule)
                self.add_exception(employee, rule, self.days_ago(self.random.randint(1, 120)))
                self.expect("C03", f"{employee['employee_id']}|{rule['rule_id']}")
            employee = self.add_conflict(rule)
            # Negative days: the exception expires on or after the audit date.
            days_left = 0 if rule["rule_id"] == "SOD-01" else self.random.randint(10, 200)
            self.add_exception(employee, rule, self.days_ago(-days_left))
            self.trap(
                "C03", f"{employee['employee_id']}|{rule['rule_id']}", "valid SoD exception"
            )

    def take_privileged_account(self):
        """Reserve an IT Operations employee and return one privileged account."""
        employee = self.take("IT Operations")
        return next(a for a in self.accounts_of(employee) if a["is_privileged"])

    def inject_dormant_accounts(self):
        """C04: accounts without a login for too long, or never used."""
        limit = self.thresholds["dormant_days"]
        for number in range(self.anomalies["dormant_accounts"]):
            account = self.random.choice(self.accounts_of(self.take()))
            days = limit + 1 if number == 0 else self.random.randint(limit + 1, 500)
            account["last_login"] = self.days_ago(days)
            self.expect("C04", account["account_id"])
        for _ in range(self.anomalies["dormant_privileged_accounts"]):
            account = self.take_privileged_account()
            account["last_login"] = self.days_ago(self.random.randint(limit + 1, 300))
            self.expect("C04", account["account_id"])
        for _ in range(self.anomalies["never_used_accounts"]):
            account = self.random.choice(self.accounts_of(self.take()))
            account["last_login"] = None
            self.expect("C04", account["account_id"])

    def inject_privileged_without_mfa(self):
        """C05: administration accounts protected by a password only."""
        for _ in range(self.anomalies["privileged_without_mfa"]):
            account = self.take_privileged_account()
            account["mfa_enabled"] = False
            self.expect("C05", account["account_id"])

    def inject_orphan_accounts(self):
        """C06: unknown employee, or service account without an active owner."""
        for number in range(self.anomalies["orphan_personal_accounts"]):
            account = self.add_account(
                self.random.choice(list(APPLICATIONS)), employee_id=f"E9{number + 1:03d}"
            )
            self.add_role(account, "READ_ONLY", account["created_date"], None)
            self.expect("C06", account["account_id"])
        leavers = [e for e in self.employees if e["status"] == "terminated"]
        for number in range(self.anomalies["orphan_service_accounts"]):
            # In turn: owner has left, owner is missing, owner is unknown.
            owner_id = [leavers[number]["employee_id"], None, f"E8{number + 1:03d}"][number % 3]
            account = self.add_account(
                self.random.choice(list(APPLICATIONS)), owner_id=owner_id
            )
            self.add_role(account, "BATCH_READ", account["created_date"], None)
            if number < 3:
                account["is_privileged"] = True
                account["mfa_enabled"] = True
            self.expect("C06", account["account_id"])

    # ---------- trap cases ----------

    def add_traps(self):
        """Situations close to an anomaly that must not be reported."""
        dormant_days = self.thresholds["dormant_days"]
        grace = self.thresholds["mover_grace_days"]
        for number in range(self.config["traps_per_type"]):
            # Departure planned after the audit date (or on the day itself).
            employee = self.take()
            employee["termination_date"] = self.days_ago(-15 * number)
            for account in self.accounts_of(employee):
                self.trap("C01", account["account_id"], "departure not effective yet")

            account = self.random.choice(self.accounts_of(self.take()))
            account["last_login"] = self.days_ago(dormant_days)
            self.trap("C04", account["account_id"], "last login exactly at the limit")

            # Hired 20 days ago: every account is new and none has been used.
            employee = self.take()
            employee["hire_date"] = self.days_ago(20)
            for account in self.accounts_of(employee):
                account["created_date"] = employee["hire_date"]
                account["last_login"] = None
                for entitlement in self.entitlements:
                    if entitlement["account_id"] == account["account_id"]:
                        entitlement["granted_date"] = employee["hire_date"]
                self.trap("C04", account["account_id"], "new account not used yet")

            old, new = SAFE_MOVES[number % len(SAFE_MOVES)]
            days = grace if number == 0 else self.random.randint(5, grace - 1)
            for account in self.transfer(self.take(old), new, days):
                self.trap("C02", account["account_id"], "transfer within the grace period")

    def build(self):
        """Run every step in a fixed order and return the tables."""
        self.create_employees()
        self.create_standard_access()
        # Scarce privileged accounts are reserved before the random picks.
        self.inject_privileged_without_mfa()
        self.inject_dormant_accounts()
        self.create_healthy_events()
        self.inject_leavers()
        self.inject_movers()
        self.inject_sod_conflicts()
        self.create_service_accounts()
        self.inject_orphan_accounts()
        self.add_traps()
        applications = [
            {"application": name, "description": text, "criticality": level}
            for name, (text, level) in APPLICATIONS.items()
        ]
        return {
            "employees": pd.DataFrame(self.employees),
            "applications": pd.DataFrame(applications),
            "accounts": pd.DataFrame(self.accounts),
            "entitlements": pd.DataFrame(self.entitlements),
            "sod_exceptions": pd.DataFrame(self.exceptions),
            "expected_findings": pd.DataFrame(self.expected),
            "trap_cases": pd.DataFrame(self.traps),
        }


def generate_data(settings):
    """Build all tables in memory."""
    role_model = pd.read_csv(resolve_path(settings, "role_model"))
    sod_rules = pd.read_csv(resolve_path(settings, "sod_rules"))
    return BankGenerator(settings, role_model, sod_rules).build()


def write_data(tables, settings):
    """Save each table as a CSV file."""
    data_dir = resolve_path(settings, "data")
    data_dir.mkdir(exist_ok=True)
    for name, table in tables.items():
        table.to_csv(
            data_dir / f"{name}.csv", index=False, date_format="%Y-%m-%d", lineterminator="\n"
        )


if __name__ == "__main__":
    current_settings = load_settings()
    write_data(generate_data(current_settings), current_settings)
