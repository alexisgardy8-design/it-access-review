# IT Access Review

A Python tool that automates an IT audit of access rights in a fictional investment bank. It compares HR data with application accounts, detects risky access, ranks it by risk and writes an audit report.

All data is generated. No real bank, application or person is involved.

![Dashboard](docs/dashboard.png)

## The business problem

In a bank, people join, change jobs and leave all the time, and their access rights do not always follow. Someone who left can still log in. Someone who changed teams keeps old rights. One person ends up able to both create and approve a payment.

Auditors check this in an access review. Done by hand in spreadsheets, it is slow and often limited to a sample. This project tests every account with explicit rules and keeps the evidence for each finding.

## How it works

```mermaid
flowchart LR
    A[HR data] --> D[6 controls]
    B[Accounts and rights] --> D
    C[SoD rules, role model, settings] --> D
    D --> E[Risk scoring]
    E --> F[findings.xlsx]
    E --> G[audit_report.md]
    E --> H[Streamlit dashboard]
    I[Injected anomalies] -. end-to-end test .-> D
```

| File | Role |
|---|---|
| `config/` | Audit date, thresholds, weights, segregation of duties (SoD) rules, normal rights per department |
| `src/generate_data.py` | Builds a clean population of 1,000 employees, then injects anomalies and trap cases |
| `src/controls.py` | One function per control |
| `src/scoring.py` | Risk score and severity |
| `src/report.py` | Excel workbook and Markdown report |
| `src/config.py` | Loads the settings and the CSV files |
| `main.py` | Runs the whole pipeline |
| `app.py` | Dashboard |

## Controls

| Control | What is reported | Aggravating factor |
|---|---|---|
| C01 Leavers | Personal account still active after the departure date | Login after departure |
| C02 Movers | Rights of the former department kept more than 30 days after a transfer and not part of the new job | Privileged account |
| C03 Segregation of duties | One person holds two incompatible rights, within or across applications, without a valid exception | Expired exception |
| C04 Dormant accounts | No login for more than 90 days, or never used and created more than 90 days ago. Accounts already in C01 are excluded | Privileged account |
| C05 Privileged accounts | Privileged account without MFA | None |
| C06 Orphan accounts | Personal account without a matching employee, or service account without an active owner | Privileged account |

Only active accounts are tested. Limits are strict: exactly 30 or 90 days is not reported, and an exception is still valid on its expiry date.

### Risk score

```
risk_score = control weight (1-5) x application criticality (1-3) + 3 if an aggravating factor applies
```

| Control | C01 | C02 | C03 | C04 | C05 | C06 |
|---|---:|---:|---:|---:|---:|---:|
| Weight | 5 | 3 | 5 | 2 | 4 | 4 |

| Severity | Critical | High | Medium | Low |
|---|---|---|---|---|
| Score | 15 or more | 10 to 14 | 5 to 9 | below 5 |

Example: a leaver's account (5) on a criticality 3 application, used after departure (+3), scores 5 x 3 + 3 = 18, which is Critical. When an SoD conflict spans two applications, the more critical one counts.

The weights and limits are my own judgement, not an industry standard. They can be changed in `config/settings.yaml`.

## Results

On the generated data, at the audit date of 2026-11-30:

- Accounts in scope: 2854
- Active accounts tested: 2659
- Findings: 201
- Critical findings: 51
- Accounts with at least one finding: 197

| Control | Critical | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| C01 Leavers | 12 | 6 | 12 | 0 | 30 |
| C02 Movers | 0 | 0 | 40 | 0 | 40 |
| C03 Segregation of duties | 36 | 0 | 0 | 0 | 36 |
| C04 Dormant accounts | 0 | 0 | 40 | 24 | 64 |
| C05 Privileged accounts without MFA | 0 | 14 | 0 | 0 | 14 |
| C06 Orphan accounts | 3 | 12 | 2 | 0 | 17 |
| Total | 51 | 32 | 94 | 24 | 201 |

Deliverables: [audit report](output/audit_report.md) and [Excel workbook](output/findings.xlsx).

## Installation

Python 3.11 or later is required.

```bash
git clone <repository-url>
cd it-access-review
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python main.py                   # generates data/ and output/
pytest                           # runs the tests
streamlit run app.py             # opens the dashboard
```

## Tests

- **Controls:** positive, negative and boundary cases on small hand-written data.
- **End to end:** the generator records each anomaly in `expected_findings.csv` when it injects it, without calling the controls. The test then checks that the controls find exactly those anomalies.
- **Trap cases:** situations close to an anomaly, such as a last login exactly 90 days ago or a valid SoD exception, are listed in `trap_cases.csv` and must not be reported.
- **Figures:** this README, the report and the Excel file must show the same numbers.

The end-to-end test proves that the rules are implemented as specified. It does not measure performance on real data, where source files are incomplete and rules have unwritten exceptions.

## Links to reference frameworks

| Control | ISO/IEC 27001:2022 Annex A | COBIT 2019 (to be verified) | DORA |
|---|---|---|---|
| C01 | A.5.18 Access rights; A.6.5 Responsibilities after termination or change of employment | DSS05.04 | RTS Art. 21, point (e)(iii): withdrawal of access rights |
| C02 | A.5.18 Access rights; A.6.5 | DSS05.04 | RTS Art. 21, points (a) and (e)(iii): least privilege, withdrawal of access rights |
| C03 | A.5.3 Segregation of duties | DSS06.03 | RTS Art. 21, point (b): segregation of duties |
| C04 | A.5.18 Access rights | DSS05.04 | RTS Art. 20(2)(b): account lifecycle; Art. 21, point (e)(iv): regular update of access rights |
| C05 | A.8.2 Privileged access rights; A.8.5 Secure authentication | DSS05.04 | DORA Art. 9(4)(d); RTS Art. 21, point (f)(ii): strong authentication |
| C06 | A.5.16 Identity management | DSS05.04 | RTS Art. 20(2)(a): unique identity; Art. 21, point (c): accountability |

"DORA" is Regulation (EU) 2022/2554. "RTS" is Delegated Regulation (EU) 2024/1774, which details it.

How these references were checked:

- **DORA and RTS:** read on Springlex, a site that reproduces the Official Journal: [DORA Art. 9](https://www.springlex.eu/en/packages/dora/dora-regulation/article-9/), [RTS Art. 20](https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-20/), [RTS Art. 21](https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-21/).
- **ISO/IEC 27001:** numbers and titles were checked on public [Annex A summaries](https://www.isms.online/iso-27001/annex-a/), because the standard itself is not free.
- **COBIT 2019: to be verified.** These practice numbers appear in secondary sources, but I could not check them in the ISACA publication.

The table shows which requirement each control relates to. It is not a compliance assessment.

## Limitations

- The data is generated and its anomalies are injected, so volumes and rates say nothing about a real bank.
- The review is a snapshot. It does not show rights that were removed before the audit date.
- HR data is assumed to be correct. A wrong departure date gives a wrong result.
- Rights outside the role model are only detected through transfers (C02) and incompatible combinations (C03).
- C05 treats service accounts like personal ones, although they usually need credential vaulting instead of MFA.
- A finding shows that an access exists, not that it was misused.

## Possible next steps

- Report any right outside the role model, whatever its origin.
- Check who approved each right, and flag self-approvals.
- Compare two reviews to follow remediation over time.
- Add data quality checks before the controls run.
