# Hotel cancellations and revenue: Teradata SQL and Tableau

**[View the presentation (slides with speaker notes)](https://mmueller03.github.io/hotel-cancellations-teradata-tableau/)**

**Business question.** Two hotels in Portugal lose rooms to cancellations. Which booking channels cancel the most, which bring the most valuable nights, when in the year are nights worth the most, and how do repeat guests behave?

**Data.** 119,390 real bookings for a resort hotel and a city hotel, arrivals July 2015 to August 2017, from a published, open-access research dataset (Antonio, Almeida & Nunes, *Data in Brief*, 2019).

**Tools.** Teradata Vantage (on the free ClearScape Analytics Experience sandbox) for loading, cleaning and analysis in SQL. Python (pandas) for profiling and an independent answer key. Tableau Desktop Public Edition for the dashboard.

**Teradata features used.** MULTISET and NO PRIMARY INDEX tables for landing raw data, CREATE TABLE AS ... WITH DATA with a primary index, QUALIFY with ROW_NUMBER and RANK, a VOLATILE table with ON COMMIT PRESERVE ROWS, window frames (ROWS BETWEEN 12 PRECEDING AND 12 PRECEDING) for same-month-last-year, NULLIFZERO, the integer-to-DATE rule, and COLLECT STATISTICS.

## Project status

| Phase | What it covers | Where | Status |
|---|---|---|---|
| 1. Project setup | Question, audience, scope, definitions | `docs/01_project_brief.md` | Done |
| 2. Data setup | Source, licence, checksum, limits | `docs/02_data_sources.md`, `data/raw/` | Done |
| 3. Data profiling | Measure the raw data before changing anything, in Python and in Teradata | `scripts/01_profile_raw_data.py`, `sql/02_profile_raw.sql`, `reports/raw_data_profile.txt` | Done |
| 4. Data cleaning | Twelve numbered decisions, each with a reason | `docs/04_data_cleaning_log.md`, `sql/03_clean.sql` | Done |
| 5. Analysis and validation | Business questions in Teradata SQL; 36 checks against a separate Python answer key | `sql/04_analysis.sql`, `scripts/03_build_answer_key.py`, `scripts/04_validate_results.py`, `reports/` | Done, all 36 checks pass on Teradata 20.00 |
| 6. Dashboard | Three Tableau dashboards, every number checked against the answer key | `scripts/05_build_tableau_workbook.py`, `reports/hotel_cancellations_revenue.twbx`, `reports/screenshots/` | Done |
| 7. Findings and write-up | What the dashboard shows and what to do about it | `index.html` (slides), `scripts/06_build_slides.py`, this README | Done |

The SQL ran on Teradata 20.00 (ClearScape) on 2026-12-02, and its results matched the Python answer key on all 36 checks. The first run caught one Teradata quirk: a UNION takes its column width from the first SELECT, which cut a label short. That is fixed in `sql/02_profile_raw.sql`.

## Folder layout

```
README.md                  this file
requirements.txt           Python packages
docs/                      brief, data sources, data dictionary, cleaning log, dashboard build guide
sql/                       01 create raw table, 02 profile, 03 clean, 04 analysis, 05 export for Tableau
scripts/                   01 profile (Python), 02 run Teradata, 03 answer key, 04 validate, 05 build the Tableau workbook, 06 build the slides
data/raw/                  the source file, exactly as downloaded (not committed to Git)
data/processed/
  teradata_results/        one CSV per SQL question
  answer_key/              the same tables built in Python
  tableau/                 the tables Tableau loads (the main table is inside the .twbx; script 02 rebuilds it)
reports/                   profile, run log, answer key, validation report, packaged Tableau workbook (.twbx), screenshots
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
9. `python scripts/06_build_slides.py` draws the slides from the answer key and writes `index.html` (needs Playwright).

ClearScape environments stop after a period of inactivity. Start it again from the ClearScape page; the tables are kept.

## Dashboards

![Overview](reports/screenshots/overview.png)
![Cancellations](reports/screenshots/cancellations.png)
![Season and guests](reports/screenshots/season_and_guests.png)

## Findings (Teradata results, confirmed by the Python answer key)

- City Hotel cancels 41.8% of bookings, Resort Hotel 27.8%.
- Travel agents and tour operators bring most bookings and cancel the most (City 45%, Resort 31%). Direct bookings cancel 17 to 18% and earn more per night (City 116 against 107 for agents; Resort 118 against 95).
- Groups at City Hotel cancel 69% of the time.
- Repeat guests are 2 to 4% of bookings but cancel far less (City 22% against 42%; Resort 6% against 29%) and book mostly direct or corporate.
- In 2016 the resort earned the most per night in August (177) and the least in January (46), almost four times less. The city hotel's peak was September (120).
- 27% of rows are identical copies. Removing them drops City Hotel's cancellation rate from 41.8% to 30.1%, so the dashboard shows both.

## Recommendations

1. **Win more direct and repeat bookings.** Direct bookings cancel far less and earn more per night, and repeat guests mostly book direct.
2. **Tighten the terms on group blocks at the city hotel.** Groups cancel 69% of the time. Also check how Non Refund bookings are recorded: 99.8% of them were cancelled, which points to a recording question.
3. **Plan for cancellations by lead time and season.** About two in three cancellations come more than a month ahead, so forecast them and keep selling; the resort's August nights are worth almost four times January's.

Data: Antonio, Almeida & Nunes (2019), Hotel booking demand datasets, *Data in Brief* 22 (CC BY 4.0).
