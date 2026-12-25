"""Load the settings file and the CSV inputs. Shared by every other module."""

from pathlib import Path

import pandas as pd
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATE_COLUMNS = {
    "employees": ["transfer_date", "hire_date", "termination_date"],
    "applications": [],
    "accounts": ["created_date", "last_login"],
    "entitlements": ["granted_date"],
    "sod_exceptions": ["expiry_date"],
}


def load_settings(path=PROJECT_ROOT / "config" / "settings.yaml"):
    """Read settings.yaml and convert the audit date to a pandas Timestamp."""
    with open(path, encoding="utf-8") as file:
        settings = yaml.safe_load(file)
    settings["audit_date"] = pd.Timestamp(settings["audit_date"])
    return settings


def resolve_path(settings, name):
    """Return the absolute path of an entry of the 'paths' section."""
    return PROJECT_ROOT / settings["paths"][name]


def load_data(settings):
    """Load the source CSV files and the two rule files into a dictionary."""
    data_dir = resolve_path(settings, "data")
    data = {
        name: pd.read_csv(data_dir / f"{name}.csv", parse_dates=dates)
        for name, dates in DATE_COLUMNS.items()
    }
    data["sod_rules"] = pd.read_csv(resolve_path(settings, "sod_rules"))
    data["role_model"] = pd.read_csv(resolve_path(settings, "role_model"))
    return data
