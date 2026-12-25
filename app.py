"""Streamlit dashboard. Run with: streamlit run app.py"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.config import load_data, load_settings, resolve_path
from src.controls import run_all_controls
from src.report import CONTROL_NAMES, count_by_control, count_flagged_accounts
from src.scoring import SEVERITY_ORDER, score_findings

SEVERITY_CHART_COLORS = {
    "Critical": "#dc3c3d", "High": "#f18a59", "Medium": "#fbb315", "Low": "#9c9c9c",
}


@st.cache_data
def load_findings():
    """Run the same controls and scoring as main.py on the CSV files."""
    settings = load_settings()
    data = load_data(settings)
    return score_findings(run_all_controls(data, settings), data["applications"], settings)


def filter_findings(findings, departments, applications, severities):
    """Keep the rows that match every filter. An empty filter means no restriction."""
    selected = pd.Series(True, index=findings.index)
    if departments:
        selected &= findings["department"].isin(departments)
    if applications:
        # A finding can name two applications: "App A; App B".
        selected &= findings["application"].apply(
            lambda names: any(name in applications for name in names.split("; "))
        )
    if severities:
        selected &= findings["severity"].isin(severities)
    return findings[selected]


def style_chart(figure):
    """Shared layout of both charts."""
    figure.update_layout(
        height=330, bargap=0.45, margin={"l": 0, "r": 30, "t": 10, "b": 0},
        legend={"orientation": "h", "y": 1.12, "x": 0, "traceorder": "normal"},
    )
    figure.update_yaxes(autorange="reversed", title=None)
    figure.update_xaxes(title="Findings", rangemode="tozero")
    return figure


def chart_by_control(findings):
    """Stacked bars: one bar per control, split by severity."""
    counts = count_by_control(findings).drop(index="Total")
    labels = [f"{control_id} {CONTROL_NAMES[control_id]}" for control_id in counts.index]
    figure = go.Figure()
    for severity in SEVERITY_ORDER:
        figure.add_bar(
            y=labels, x=counts[severity], name=severity, orientation="h",
            marker={"color": SEVERITY_CHART_COLORS[severity]},
            hovertemplate="%{y}<br>" + severity + ": %{x}<extra></extra>",
        )
    figure.update_layout(barmode="stack")
    return style_chart(figure)


def chart_by_severity(findings):
    """One bar per severity level, with its value."""
    counts = findings["severity"].value_counts().reindex(SEVERITY_ORDER, fill_value=0)
    figure = go.Figure(go.Bar(
        y=counts.index, x=counts, orientation="h", text=counts, textposition="outside",
        cliponaxis=False, marker={"color": [SEVERITY_CHART_COLORS[s] for s in counts.index]},
        hovertemplate="%{y}: %{x}<extra></extra>",
    ))
    return style_chart(figure)


def main():
    st.set_page_config(page_title="IT Access Review", layout="wide")
    settings = load_settings()
    st.title("IT Access Review")
    st.caption(f"Audit date: {settings['audit_date']:%Y-%m-%d}. Fictional bank, generated data.")

    if not (resolve_path(settings, "data") / "accounts.csv").exists():
        st.error("No data found. Run `python main.py` first.")
        st.stop()
    findings = load_findings()

    filters = st.columns(3)
    departments = filters[0].multiselect(
        "Department", sorted(findings["department"].unique()), placeholder="All departments"
    )
    applications = filters[1].multiselect(
        "Application", sorted(findings["application"].str.split("; ").explode().unique()),
        placeholder="All applications",
    )
    severities = filters[2].multiselect("Severity", SEVERITY_ORDER, placeholder="All severities")
    selection = filter_findings(findings, departments, applications, severities)

    if selection.empty:
        st.info("No finding matches these filters.")
        st.stop()

    figures = st.columns(4)
    figures[0].metric("Findings", len(selection))
    figures[1].metric("Critical", int((selection["severity"] == "Critical").sum()))
    figures[2].metric("High", int((selection["severity"] == "High").sum()))
    figures[3].metric("Accounts concerned", int(count_flagged_accounts(selection)))

    left, right = st.columns([3, 2])
    left.subheader("Findings by control")
    left.plotly_chart(chart_by_control(selection), key="by_control")
    right.subheader("Findings by severity")
    right.plotly_chart(chart_by_severity(selection), key="by_severity")

    st.subheader("Detailed findings")
    st.dataframe(selection.drop(columns="anomaly_key"), hide_index=True)
    st.download_button(
        "Download as CSV", selection.to_csv(index=False).encode("utf-8"),
        file_name="findings.csv", mime="text/csv",
    )


if __name__ == "__main__":
    main()
