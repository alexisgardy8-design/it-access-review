# IT Access Review - Audit Report

Audit date: 2026-11-30

> Fictional bank and generated data. No real company, person or system is described.

## 1. Executive summary

The review tested 2659 active accounts across 8 applications and raised **201 findings**, of which **51 are Critical**. They concern 197 distinct accounts, 7.4% of the active accounts.

Critical findings by control: segregation of duties (36), leavers (12), orphan accounts (3). They should be handled first.

The largest volume comes from dormant accounts (64 findings).

| Control | Critical | High | Medium | Low | Total |
|---|---:|---:|---:|---:|---:|
| C01 Leavers | 12 | 6 | 12 | 0 | 30 |
| C02 Movers | 0 | 0 | 40 | 0 | 40 |
| C03 Segregation of duties | 36 | 0 | 0 | 0 | 36 |
| C04 Dormant accounts | 0 | 0 | 40 | 24 | 64 |
| C05 Privileged accounts without MFA | 0 | 14 | 0 | 0 | 14 |
| C06 Orphan accounts | 3 | 12 | 2 | 0 | 17 |
| Total | 51 | 32 | 94 | 24 | 201 |

## 2. Scope

- Employees in scope: 1000
- Applications in scope: 8
- Accounts in scope: 2854
- Active accounts tested: 2659 (disabled accounts are excluded)
- Applications: Trade Capture, Settlement, Payments, General Ledger, Software Delivery, Risk Limits, HR Records, Reporting Portal

## 3. Methodology

HR data, accounts and access rights were compared on the full population, without sampling. Six automated controls were applied:

- **C01:** personal accounts still active after the departure date.
- **C02:** rights of the former department kept more than 30 days after a transfer.
- **C03:** incompatible rights held by one person, within or across applications, without a valid exception.
- **C04:** no login for more than 90 days, or never used and created more than 90 days ago. Accounts reported in C01 are excluded.
- **C05:** privileged accounts without MFA.
- **C06:** personal accounts without a matching employee, and service accounts without an active owner.

Risk score = control weight x application criticality, plus 3 if an aggravating factor applies. Critical: 15 or more. High: 10 or more. Medium: 5 or more. Low: below 5.

## 4. Limitations

- The data is generated, and its anomalies were injected on purpose. Volumes and rates say nothing about a real bank.
- The review is a snapshot at the audit date. Rights removed earlier are not visible.
- HR data is taken as correct. An error in a departure date changes the result.
- A finding shows that an access exists, not that it was misused.
- One account can appear under several controls, so findings and accounts differ.
- Rights outside the role model are only tested through transfers (C02) and incompatible combinations (C03).
- Root causes are hypotheses to be confirmed in interviews. Owners and dates are proposals to be agreed with management.

## 5. Detailed findings

The full list is in `findings.xlsx`.

### C01 - Leavers

- **Condition:** 30 findings (12 Critical, 6 High, 12 Medium). Aggravating factor "login after departure": 15. Highest-ranked case: C01-001, Trade Capture, account A00889 (Departure: 2026-09-23; last login: 2026-10-02).
- **Criteria:** Access must be removed once employment ends (ISO/IEC 27001:2022 A.5.18 and A.6.5).
- **Risk:** A former employee, or anyone who obtains the credentials, can still read data or enter transactions.
- **Potential root cause (to be confirmed in interviews):** Departures may not be sent from HR to IT in time, or accounts may be closed manually, application by application.
- **Recommendation:** Disable the accounts listed, investigate every login made after departure, and trigger account closure from the HR departure event.
- **Action owner (proposed):** Head of IT Operations, with HR
- **Target date (proposed):** 2026-12-15, based on the highest severity found (Critical)

### C02 - Movers

- **Condition:** 40 findings (40 Medium). Highest-ranked case: C02-001, General Ledger, account A00068 (Moved from Finance to Financial Control on 2025-12-15; leftover roles: JOURNAL_POST).
- **Criteria:** Rights must match the current job. Former rights must be removed within 30 days of a transfer (ISO/IEC 27001:2022 A.5.18).
- **Risk:** Rights accumulate over a career, beyond what the job requires, and can end up creating incompatible combinations.
- **Potential root cause (to be confirmed in interviews):** The transfer process may grant new rights without asking the former manager to remove the old ones.
- **Recommendation:** Remove the leftover roles and add a removal step, signed off by both managers, to the transfer process.
- **Action owner (proposed):** Heads of the receiving departments, with IT Operations
- **Target date (proposed):** 2027-02-28, based on the highest severity found (Medium)

### C03 - Segregation of duties

- **Condition:** 36 findings (36 Critical). Aggravating factor "expired exception": 6. Highest-ranked case: C03-001, General Ledger, account A00350 (SOD-04: JOURNAL_POST (General Ledger) and JOURNAL_APPROVE (General Ledger); exception: expired on 2026-11-29).
- **Criteria:** No one may hold two incompatible rights without a valid, approved exception (ISO/IEC 27001:2022 A.5.3).
- **Risk:** One person can start and complete a sensitive operation alone, which makes fraud or an undetected error possible.
- **Potential root cause (to be confirmed in interviews):** Requests may be approved one application at a time, without checking existing rights. Exceptions may not be tracked until they expire.
- **Recommendation:** Remove one of the two rights in each case. Where that is not possible, approve a time-limited exception with a compensating control. Check the rules before granting access.
- **Action owner (proposed):** Business application owners, with Risk
- **Target date (proposed):** 2026-12-15, based on the highest severity found (Critical)

### C04 - Dormant accounts

- **Condition:** 64 findings (40 Medium, 24 Low). Aggravating factor "privileged account": 7. Highest-ranked case: C04-001, Software Delivery, account A00605 (Created: 2016-04-22; last login: 2026-02-15; inactive for 288 days).
- **Criteria:** Accounts without a login for more than 90 days must be reviewed and disabled if no longer needed (ISO/IEC 27001:2022 A.5.18).
- **Risk:** An unused account can be compromised without its holder noticing.
- **Potential root cause (to be confirmed in interviews):** Inactivity may not be monitored, or access may be granted by default to people who do not need it.
- **Recommendation:** Confirm the need with line managers, disable the other accounts, and automate a regular inactivity review.
- **Action owner (proposed):** Business application owners
- **Target date (proposed):** 2027-02-28, based on the highest severity found (Medium)

### C05 - Privileged accounts without MFA

- **Condition:** 14 findings (14 High). Highest-ranked case: C05-001, Software Delivery, account A00095 (Account type: personal; privileged: yes; MFA enabled: no; last login: 2026-10-15).
- **Criteria:** Privileged access must be restricted and protected by strong authentication (ISO/IEC 27001:2022 A.8.2 and A.8.5).
- **Risk:** A single stolen password is enough to change data, settings or production code.
- **Potential root cause (to be confirmed in interviews):** MFA may have been rolled out to standard users first, or some applications may not support it.
- **Recommendation:** Enforce MFA on the accounts listed and block privileged access without it.
- **Action owner (proposed):** Head of IT Operations
- **Target date (proposed):** 2026-12-30, based on the highest severity found (High)

### C06 - Orphan accounts

- **Condition:** 17 findings (3 Critical, 12 High, 2 Medium). Aggravating factor "privileged account": 3. Highest-ranked case: C06-001, Software Delivery, account A02840 (Account type: service; owner E0029 has left the bank).
- **Criteria:** Every account must be linked to an identified person or an active owner (ISO/IEC 27001:2022 A.5.16).
- **Risk:** No one answers for the account: its use cannot be explained and its rights are never reviewed.
- **Potential root cause (to be confirmed in interviews):** Accounts may be created outside the standard process, or ownership may not be handed over when the owner leaves.
- **Recommendation:** Find an owner for each account or disable it, and require an active owner for every new service account.
- **Action owner (proposed):** Head of IT Operations
- **Target date (proposed):** 2026-12-15, based on the highest severity found (Critical)
