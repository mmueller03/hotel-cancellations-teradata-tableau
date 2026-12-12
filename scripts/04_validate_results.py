"""Phase 5b: check the Teradata results before anything goes into Tableau.

Three kinds of check:
  1. Reconcile to the source: Teradata's profile of the raw table must match a
     profile of the CSV made here in pandas.
  2. Match the answer key: every Teradata result table must match the table
     scripts/03_build_answer_key.py built in pandas, row for row.
  3. Check the Tableau tables: row counts, unique IDs, totals that tie back to
     the headline numbers, and rules that must hold on every row.

Writes reports/validation_report.txt. Exits with an error if any check fails.

Usage: python scripts/04_validate_results.py
       (run 02_run_teradata.py and 03_build_answer_key.py first)
"""

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

from config import ANSWER_KEY_DIR, RAW_CSV, RAW_ROWS, REPORTS, TABLEAU_DIR, TERADATA_RESULTS

KEYS = {
    "q1_hotel_overview": ["hotel"],
    "q2_cancel_by_channel": ["hotel", "distribution_channel"],
    "q2_cancel_by_segment": ["hotel", "market_segment"],
    "q2_cancel_by_lead_time_and_deposit": ["hotel", "lead_time_band", "deposit_type"],
    "q2_cancel_timing": ["hotel", "cancel_window"],
    "q3_monthly": ["hotel", "arrival_month_start"],
    "q3_peak_month_per_year": ["hotel", "arrival_year"],
    "q3_low_month_per_year": ["hotel", "arrival_year"],
    "q4_repeat_guests": ["hotel", "guest_type"],
    "q4_cancel_by_past_cancellations": ["hotel", "previous_cancellations_group"],
    "q5_top_countries": ["hotel", "country"],
    "q6_duplicate_sensitivity": ["hotel"],
    "tableau_excluded_rows": ["reason"],
}

results = []


def check(section, description, passed):
    results.append((section, description, bool(passed)))


def decimals(text):
    return len(text.split(".")[1]) if "." in text else 0


def same_value(td_text, key_text):
    """Teradata rounds to the decimals it shows; allow one unit in the last place."""
    if td_text == "" or key_text == "":
        return td_text == "" and key_text == ""
    try:
        td, key = float(td_text), float(key_text)
    except ValueError:
        return td_text.strip() == key_text.strip()
    places = decimals(td_text)
    return math.isclose(td, key, abs_tol=(10 ** -places if places else 0) + 1e-6)


def compare_to_key(name, td_folder):
    td = pd.read_csv(td_folder / f"{name}.csv", dtype=str, keep_default_na=False)
    key = pd.read_csv(ANSWER_KEY_DIR / f"{name}.csv", dtype=str, keep_default_na=False)
    keys = KEYS[name]
    for col in keys:  # 2016 vs 2016.0 and similar
        for df in (td, key):
            df[col] = df[col].str.replace(r"\.0$", "", regex=True)
    shared = [c for c in td.columns if c in key.columns and c not in keys]
    merged = td.merge(key, on=keys, how="outer", suffixes=("_td", "_key"), indicator=True)
    unmatched = (merged["_merge"] != "both").sum()
    bad = []
    for col in shared:
        for _, row in merged[merged["_merge"] == "both"].iterrows():
            if not same_value(row[f"{col}_td"], row[f"{col}_key"]):
                bad.append(f"{col} at {tuple(row[k] for k in keys)}: Teradata {row[f'{col}_td']}, key {row[f'{col}_key']}")
    detail = f"{len(td)} rows, {len(shared)} measures"
    if unmatched:
        detail += f"; {unmatched} rows found on one side only"
    if bad:
        detail += f"; {len(bad)} values differ, first: {bad[0]}"
    check("2. Teradata results match the Python answer key", f"{name} ({detail})", not unmatched and not bad)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", type=Path, default=TERADATA_RESULTS.parent,
                        help="folder holding teradata_results/ and tableau/ (default data/processed)")
    args = parser.parse_args()
    td_folder, tab_folder = args.results / "teradata_results", args.results / "tableau"
    if not td_folder.exists():
        sys.exit(f"No Teradata results in {td_folder}. Run scripts/02_run_teradata.py first.")
    if not ANSWER_KEY_DIR.exists():
        sys.exit("No answer key. Run scripts/03_build_answer_key.py first.")

    raw = pd.read_csv(RAW_CSV, dtype=str, keep_default_na=False)
    read = lambda name, folder=td_folder: pd.read_csv(folder / f"{name}.csv", keep_default_na=False)

    # 1. Reconcile Teradata's view of the raw table to the CSV
    s = "1. Teradata raw table reconciles to the CSV"
    rc = read("profile_row_counts")
    check(s, f"Row count equals the CSV ({RAW_ROWS:,})", rc["row_count"].sum() == RAW_ROWS == len(raw))
    check(s, "Row count per hotel equals the CSV",
          dict(zip(rc["hotel"], rc["row_count"])) == raw["hotel"].value_counts().to_dict())
    check(s, "source_row runs 1 to 119,390 with no gaps", rc["first_source_row"].min() == 1 and rc["last_source_row"].max() == RAW_ROWS)
    mm = read("profile_missing_markers").set_index("column_name")["missing_rows"].to_dict()
    expected = {"agent": (raw["agent"] == "NULL").sum(), "company": (raw["company"] == "NULL").sum(),
                "country": (raw["country"] == "NULL").sum(), "children": (raw["children"] == "NA").sum()}
    check(s, "Counts of 'NULL' and 'NA' text match the CSV in all 4 columns", mm == {k: int(v) for k, v in expected.items()})
    dup = int(read("profile_exact_duplicates")["duplicate_copies"].iloc[0])
    check(s, f"Exact-copy count matches pandas ({int(raw.duplicated().sum()):,})", dup == raw.duplicated().sum())
    months = read("profile_arrival_months")
    check(s, "26 arrival months for each hotel (July 2015 to August 2017)", months.groupby("hotel").size().eq(26).all())
    check(s, "Bookings by arrival month add up to the CSV", months["bookings"].sum() == RAW_ROWS)

    # 2. Every result table against the answer key
    for name in KEYS:
        folder = tab_folder if name.startswith("tableau_") else td_folder
        compare_to_key(name, folder)

    # 3. The Tableau tables
    s = "3. Tableau tables"
    f = pd.read_csv(tab_folder / "tableau_fact_bookings.csv", keep_default_na=False, na_values=[""])
    q1 = read("q1_hotel_overview").set_index("hotel")
    excluded = read("tableau_excluded_rows", tab_folder)["bookings"].sum()
    check(s, f"fact_bookings has {RAW_ROWS - excluded:,} rows (all rows less the {excluded} excluded)", len(f) == RAW_ROWS - excluded)
    check(s, "booking_id is unique", f["booking_id"].is_unique)
    check(s, "Bookings per hotel equal the headline table", f.groupby("hotel").size().eq(q1["bookings"]).all())
    check(s, "Room nights sold per hotel equal the headline table", f.groupby("hotel")["room_nights_sold"].sum().eq(q1["room_nights_sold"]).all())
    rev = f.groupby("hotel")["stay_revenue"].sum()
    check(s, "Revenue per hotel equals the headline table (to the cent)", ((rev - q1["revenue"]).abs() < 0.005).all())
    check(s, "Revenue and room nights appear only on stays that checked out",
          ((f["reservation_status"] != "Check-Out") & ((f["stay_revenue"] != 0) | (f["room_nights_sold"] != 0))).sum() == 0)
    check(s, "Revenue equals ADR x nights on every completed stay",
          ((f["reservation_status"] == "Check-Out") & ((f["adr"] * f["total_nights"] - f["stay_revenue"]).abs() > 0.005)).sum() == 0)
    check(s, "is_canceled is 1 exactly when the status is Canceled or No-Show",
          (f["is_canceled"] == (f["reservation_status"] != "Check-Out").astype(int)).all())
    check(s, "Total nights equal weekend plus week nights", (f["total_nights"] == f["weekend_nights"] + f["week_nights"]).all())
    check(s, "Every booking has at least one guest and an ADR of zero or more", ((f["total_guests"] > 0) & (f["adr"] >= 0)).all())
    dates = pd.to_datetime(f["arrival_date"])
    check(s, "Arrival dates fall between 2015-07-01 and 2017-08-31",
          dates.min() >= pd.Timestamp("2015-07-01") and dates.max() <= pd.Timestamp("2017-08-31"))
    check(s, "arrival_month_start is the first day of the arrival month",
          (pd.to_datetime(f["arrival_month_start"]) == dates.dt.to_period("M").dt.to_timestamp()).all())
    check(s, "Cancellation lead time is never negative", (f["days_cancelled_before_arrival"].dropna() >= 0).all())
    bands = pd.cut(f["lead_time"], [-1, 7, 30, 90, 180, 365, 10_000], labels=False) + 1
    check(s, "lead_time_band_order agrees with lead_time on every row", (bands == f["lead_time_band_order"]).all())
    required = ["hotel", "arrival_date", "distribution_channel", "market_segment", "deposit_type",
                "customer_type", "reservation_status", "lead_time", "adr"]
    check(s, "No blanks in the columns the dashboard filters or sums on", f[required].notna().all().all())
    check(s, f"Exact copies flagged in the fact table equal the cleaned count",
          f["is_exact_copy"].sum() == read("q6_duplicate_sensitivity")["bookings_all_rows"].sum()
          - read("q6_duplicate_sensitivity")["bookings_without_copies"].sum())

    # Report
    lines = ["VALIDATION REPORT", ""]
    section = None
    for sec, desc, ok in results:
        if sec != section:
            lines += ([""] if section else []) + [sec]
            section = sec
        lines.append(f"   [{'PASS' if ok else 'FAIL'}] {desc}")
    failed = sum(not ok for _, _, ok in results)
    lines += ["", f"{len(results)} checks, {len(results) - failed} passed, {failed} failed",
              "ALL CHECKS PASSED" if not failed else "SOME CHECKS FAILED. Do not build the dashboard until they pass."]
    text = "\n".join(lines) + "\n"
    if args.results == TERADATA_RESULTS.parent:
        (REPORTS / "validation_report.txt").write_text(text, encoding="utf-8")
    print(text)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
