# Hotel booking cancellations and revenue: Teradata SQL and Tableau

By Michael Mueller.

**[View the presentation (slides with speaker notes)](https://mmueller03.github.io/hotel-cancellations-teradata-tableau/)**

**Business question.** Two hotels in Portugal lose rooms to cancellations. Which booking channels cancel the most, which bring the most valuable nights, when in the year are nights worth the most, and how do repeat guests behave?

**Data.** 119,390 real bookings for a resort hotel and a city hotel, arrivals July 2015 to August 2017, from a published, open-access research dataset (Antonio, Almeida & Nunes, *Data in Brief*, 2019).

**Tools.** Teradata Vantage (on the free ClearScape Analytics Experience sandbox) for loading, cleaning and analysis in SQL. Python (pandas) for profiling and independent validation of every SQL result. Tableau Desktop Public Edition for the dashboard.

**Teradata features used.** MULTISET and NO PRIMARY INDEX tables for landing raw data, CREATE TABLE AS ... WITH DATA with a primary index, QUALIFY with ROW_NUMBER and RANK, a VOLATILE table with ON COMMIT PRESERVE ROWS, window frames (ROWS BETWEEN 12 PRECEDING AND 12 PRECEDING) for same-month-last-year, NULLIFZERO, the integer-to-DATE rule, and COLLECT STATISTICS.

## Project status

| Phase | What it covers | Where | Status |
|---|---|---|---|
| 1. Project setup | Question, audience, scope, definitions | `docs/01_project_brief.md` | Done |
| 2. Data setup | Source, licence, checksum, limits | `docs/02_data_sources.md`, `data/raw/` | Done |
| 3. Data profiling | Measure the raw data before changing anything, in Python and in Teradata | `scripts/01_profile_raw_data.py`, `sql/02_profile_raw.sql`, `reports/raw_data_profile.txt` | Done |
| 4. Data cleaning | Twelve numbered decisions, each with a reason | `docs/04_data_cleaning_log.md`, `sql/03_clean.sql` | Done |
| 5. Analysis and validation | Business questions in Teradata SQL; 36 checks against an independent Python validation | `sql/04_analysis.sql`, `scripts/03_build_answer_key.py`, `scripts/04_validate_results.py`, `reports/` | Done, all 36 checks pass on Teradata 20.00 |
| 6. Dashboard | Three Tableau dashboards, every number checked against the Python validation | `scripts/05_build_tableau_workbook.py`, `reports/hotel_cancellations_revenue.twbx`, `reports/screenshots/` | Done |
| 7. Findings and write-up | Each finding re-tested without the identical records and, for channels, within lead-time bands; slides and recommendations | `scripts/07_check_findings.py`, `reports/finding_checks.txt`, `scripts/06_build_slides.py`, `index.html` | Done |

The SQL ran on Teradata 20.00 (ClearScape) on 2026-12-02, and its results matched the independent Python validation on all 36 checks. The first run caught one Teradata quirk: a UNION takes its column width from the first SELECT, which cut a label short. That is fixed in `sql/02_profile_raw.sql`.

## Folder layout

```
README.md                  this file
requirements.txt           Python packages
docs/                      brief, data sources, data dictionary, cleaning log, dashboard build guide
sql/                       01 create raw table, 02 profile, 03 clean, 04 analysis, 05 export for Tableau
scripts/                   01 profile (Python), 02 run Teradata, 03 Python validation tables, 04 compare, 05 build the Tableau workbook,
                           06 build the slides, 07 re-test the findings
data/raw/                  the source file, exactly as downloaded (not committed to Git)
data/processed/
  teradata_results/        one CSV per SQL question
  answer_key/              the same tables built independently in Python, plus the finding checks
  tableau/                 the tables Tableau loads (the main table is inside the .twbx; script 02 rebuilds it)
reports/                   profile, run log, Python validation tables (answer_key.txt), validation report, finding checks, packaged Tableau workbook (.twbx), screenshots
slides/, index.html        the presentation (slide pictures and the page that shows them with speaker notes)
```

## How to reproduce

1. Download `hotels.csv` into `data/raw/` (steps in `docs/02_data_sources.md`).
2. `pip install -r requirements.txt`
3. `python scripts/01_profile_raw_data.py`
4. Create a free environment at https://clearscape.teradata.com and note its host name.
5. `python scripts/02_run_teradata.py --host YOUR-HOST` (asks for the environment password; loading takes a few minutes)
6. `python scripts/03_build_answer_key.py`
7. `python scripts/04_validate_results.py` must end with ALL CHECKS PASSED.
8. `python scripts/05_build_tableau_workbook.py` writes the workbook, then open `reports/hotel_cancellations_revenue.twbx` in Tableau.
9. `python scripts/07_check_findings.py` re-tests each finding without the identical records.
10. `python scripts/06_build_slides.py` draws the slides from the Python validation tables and writes `index.html` and the PDF (needs Playwright).

ClearScape environments stop after a period of inactivity. Start it again from the ClearScape page; the tables are kept.

## Dashboards

![Overview](reports/screenshots/overview.png)
![Cancellations](reports/screenshots/cancellations.png)
![Season and guests](reports/screenshots/season_and_guests.png)

## Findings (Teradata results, confirmed by independent Python validation)

ADR (average daily rate) here is room revenue divided by room nights, completed stays only. These are associations in historical data from two properties, not proof of cause.

- City Hotel cancels 41.8% of bookings, Resort Hotel 27.8%.
- Travel agents and tour operators bring most bookings and cancel the most (City 45%, Resort 31%). Direct bookings cancel 17 to 18% and have a higher ADR (City 116 against 107; Resort 118 against 95). The gap holds within the same lead-time band and without the identical records.
- City Hotel group bookings cancel 69% of the time, but only 34% without the identical records, so many group blocks look to be stored as repeated rows. 99.8% of Non Refund bookings were cancelled, mostly tour operator group bookings; this needs checking with the hotel before any deposit-policy change.
- About two-thirds of cancellations come more than 30 days before arrival (54% at the city hotel without the identical records); about 12% come in the last week. No-shows are in the overall rate but not in the timing analysis.
- In 2016, the resort's ADR by arrival month ranged from 46 in January to 177 in August; the city hotel from 77 to 120 (September).
- Repeat guests are 2 to 4% of bookings but cancel far less (City 22% against 42%; Resort 6% against 29%), and about two-thirds book direct or through a corporate channel. The data has no guest IDs, so this compares bookings, not customers over time.
- 27% of rows are identical. Removing them drops City Hotel's cancellation rate from 41.8% to 30.1%, so the dashboard shows both, and every finding above was checked both ways (`reports/finding_checks.txt`).

## Recommendations and success metrics

| Recommendation | Proposed action | Success metric |
|---|---|---|
| Grow direct bookings | Test a direct-booking incentive | Direct booking share, its cancellation rate, net revenue |
| Encourage repeat visits | Pilot a loyalty offer | Repeat booking share and its cancellation rate |
| Reduce group cancellation risk | Review group release deadlines and deposit terms; confirm how Non Refund is recorded | Group cancellation rate |
| Improve revenue planning | Build cancellation timing and seasonality into forecasts | Forecast accuracy; room nights lost to late cancellations |

Data: Antonio, Almeida & Nunes (2019), Hotel booking demand datasets, *Data in Brief* 22 (CC BY 4.0).
