"""Load the raw CSV into Teradata and run the SQL files in order.

Usage (from the project folder):
    python scripts/02_run_teradata.py --host YOUR-ENV.env.clearscape.teradata.com

It asks for the environment password and never stores it. If you prefer, set
the TD_PASSWORD environment variable for the current terminal only.

What it does:
  1. sql/01_create_raw_table.sql, then loads data/raw/hotels.csv (all 119,390 rows)
  2. sql/02_profile_raw.sql     profiling queries, nothing changed
  3. sql/03_clean.sql           builds hotel_bookings_clean
  4. sql/04_analysis.sql        the business questions (uses a volatile table)
  5. sql/05_export_for_tableau.sql

Every query marked "-- @export: name" in a SQL file is saved as a CSV:
  tableau_*  -> data/processed/tableau/
  the rest   -> data/processed/teradata_results/
A log of every statement, its time and row count goes to reports/teradata_run_log.txt.

All steps run in one database session, because the volatile table in step 4
exists only inside the session that created it.
"""

import argparse
import csv
import datetime as dt
import decimal
import getpass
import hashlib
import os
import re
import sys
import time

from config import PROJECT, RAW_CSV, RAW_ROWS, RAW_SHA256, REPORTS, SQL_DIR, TABLEAU_DIR, TERADATA_RESULTS

SQL_FILES = [
    "01_create_raw_table.sql",
    "02_profile_raw.sql",
    "03_clean.sql",
    "04_analysis.sql",
    "05_export_for_tableau.sql",
]
BATCH_SIZE = 10_000
EXPORT_MARK = re.compile(r"^\s*--\s*@export:\s*(\w+)")


def parse_sql_file(path):
    """Split a SQL file into (export_name or None, statement) pairs.

    Full-line comments are removed. A "-- @export: name" comment names the next
    statement. Statements end with a semicolon at the end of a line.
    """
    statements, lines, export_name = [], [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        mark = EXPORT_MARK.match(line)
        if mark:
            export_name = mark.group(1)
            continue
        if line.strip().startswith("--"):
            continue
        lines.append(line)
        if line.rstrip().endswith(";"):
            sql = "\n".join(lines).strip().rstrip(";").strip()
            if sql:
                statements.append((export_name, sql))
            lines, export_name = [], None
    leftover = "\n".join(lines).strip()
    if leftover:
        raise ValueError(f"{path.name}: text after the last semicolon: {leftover[:80]}")
    return statements


def to_text(value):
    if value is None:
        return ""
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return format(value, "f")
    if isinstance(value, float):
        return repr(value)
    return str(value).strip() if isinstance(value, str) else str(value)


def save_csv(name, cursor):
    folder = TABLEAU_DIR if name.startswith("tableau_") else TERADATA_RESULTS
    folder.mkdir(parents=True, exist_ok=True)
    columns = [d[0].lower() for d in cursor.description]
    rows = cursor.fetchall()
    with open(folder / f"{name}.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows([to_text(v) for v in row] for row in rows)
    return len(rows), folder / f"{name}.csv"


def load_raw_csv(cursor, log):
    digest = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    if digest != RAW_SHA256:
        sys.exit(f"{RAW_CSV} is not the file this project was built on (checksum differs). Stopping.")
    with open(RAW_CSV, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        rows = [[i] + row for i, row in enumerate(reader, start=1)]
    if len(rows) != RAW_ROWS or any(len(r) != len(header) + 1 for r in rows):
        sys.exit(f"Expected {RAW_ROWS} rows of {len(header)} columns. Stopping.")
    insert = f"INSERT INTO hotel_bookings_raw VALUES ({', '.join(['?'] * (len(header) + 1))})"
    start = time.time()
    for i in range(0, len(rows), BATCH_SIZE):
        cursor.executemany(insert, rows[i:i + BATCH_SIZE])
        print(f"  loaded {min(i + BATCH_SIZE, len(rows)):,} of {len(rows):,} rows", end="\r")
    print()
    cursor.execute("SELECT COUNT(*) FROM hotel_bookings_raw")
    loaded = cursor.fetchone()[0]
    log(f"LOAD hotel_bookings_raw: {loaded:,} rows in {time.time() - start:.1f}s (CSV has {len(rows):,})")
    if loaded != len(rows):
        sys.exit("Row count in Teradata does not match the CSV. Stopping.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", required=True, help="ClearScape environment host name")
    parser.add_argument("--user", default="demo_user", help="database user (ClearScape default: demo_user)")
    parser.add_argument("--start-at", type=int, default=1, choices=range(1, 6),
                        help="skip earlier SQL files, for example 3 to rebuild from the clean step "
                             "(the raw table must already be loaded)")
    args = parser.parse_args()

    try:
        import teradatasql
    except ImportError:
        sys.exit("The teradatasql package is missing. Run: pip install -r requirements.txt")

    password = os.environ.get("TD_PASSWORD") or getpass.getpass(f"Password for {args.user}@{args.host}: ")

    REPORTS.mkdir(exist_ok=True)
    log_lines = [f"Teradata run, {dt.datetime.now():%Y-%m-%d %H:%M}", f"Host: {args.host}", f"User: {args.user}", ""]

    def log(text):
        print(text)
        log_lines.append(text)

    with teradatasql.connect(host=args.host, user=args.user, password=password) as con:
        with con.cursor() as cur:
            cur.execute("SELECT InfoData FROM DBC.DBCInfoV WHERE InfoKey = 'VERSION'")
            log(f"Teradata version: {cur.fetchone()[0]}\n")

            for number, name in enumerate(SQL_FILES, start=1):
                if number < args.start_at:
                    continue
                log(f"== {name}")
                for export_name, sql in parse_sql_file(SQL_DIR / name):
                    first_line = sql.splitlines()[0][:70]
                    start = time.time()
                    try:
                        cur.execute(sql)
                    except teradatasql.OperationalError as error:
                        # Teradata has no DROP TABLE IF EXISTS. Error 3807 means
                        # "object does not exist", which is fine on a first run.
                        if sql.upper().startswith("DROP") and "[Error 3807]" in str(error):
                            log(f"   {first_line}  (table did not exist yet, skipped)")
                            continue
                        log(f"FAILED: {first_line}\n{error}")
                        save_log(log_lines)
                        sys.exit(1)
                    seconds = time.time() - start
                    if export_name:
                        count, path = save_csv(export_name, cur)
                        log(f"   {export_name}: {count:,} rows -> {path.relative_to(PROJECT)} ({seconds:.1f}s)")
                    else:
                        log(f"   {first_line}  ({seconds:.1f}s)")
                if name == "01_create_raw_table.sql":
                    load_raw_csv(cur, log)
                log("")

    log("Done. Next: python scripts/04_validate_results.py")
    save_log(log_lines)


def save_log(log_lines):
    """Add this run to the log, so a later partial run (--start-at) keeps the load record."""
    with open(REPORTS / "teradata_run_log.txt", "a", encoding="utf-8") as f:
        f.write("\n".join(log_lines) + "\n\n")


if __name__ == "__main__":
    main()
