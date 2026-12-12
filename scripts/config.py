"""Paths shared by every script. Run the scripts from the project folder or any other folder."""

from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent

RAW_CSV = PROJECT / "data" / "raw" / "hotels.csv"
RAW_SHA256 = "7c2ae42a7353905ea136e5c2287f17c92c5435826598bfbb8491c6f0c7b1fc06"
RAW_ROWS = 119_390

SQL_DIR = PROJECT / "sql"
TERADATA_RESULTS = PROJECT / "data" / "processed" / "teradata_results"
TABLEAU_DIR = PROJECT / "data" / "processed" / "tableau"
ANSWER_KEY_DIR = PROJECT / "data" / "processed" / "answer_key"
REPORTS = PROJECT / "reports"

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]
