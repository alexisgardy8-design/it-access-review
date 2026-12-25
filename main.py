"""Run the full pipeline: generate the data, test it, score it and report."""

from src.config import load_data, load_settings, resolve_path
from src.controls import run_all_controls
from src.generate_data import generate_data, write_data
from src.report import markdown_results_table, write_excel, write_markdown_report
from src.scoring import score_findings


def main():
    settings = load_settings()
    resolve_path(settings, "output").mkdir(exist_ok=True)

    write_data(generate_data(settings), settings)
    data = load_data(settings)
    findings = score_findings(run_all_controls(data, settings), data["applications"], settings)

    print(markdown_results_table(findings))
    print(f"\nWritten: {write_excel(findings, data, settings)}")
    print(f"Written: {write_markdown_report(findings, data, settings)}")


if __name__ == "__main__":
    main()
