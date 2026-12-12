"""Phase 3: profile the raw file before anything is changed.

Reads data/raw/hotels.csv exactly as downloaded (every value as text, so the
words "NULL" and "NA" are seen as they are) and writes reports/raw_data_profile.txt.
Nothing is changed or saved except the report.

Usage: python scripts/01_profile_raw_data.py
"""

import hashlib

import pandas as pd

from config import MONTHS, RAW_CSV, RAW_ROWS, RAW_SHA256, REPORTS


def main():
    out = []
    say = out.append

    digest = hashlib.sha256(RAW_CSV.read_bytes()).hexdigest()
    raw = pd.read_csv(RAW_CSV, dtype=str, keep_default_na=False)

    say("RAW DATA PROFILE: data/raw/hotels.csv")
    say("Nothing in the file is changed by this script.\n")
    say(f"SHA-256 checksum   {digest}")
    say(f"Matches expected   {'yes' if digest == RAW_SHA256 else 'NO'}")
    say(f"Rows               {len(raw):,} (expected {RAW_ROWS:,})")
    say(f"Columns            {raw.shape[1]}")
    say(f"Bookings by hotel  " + ", ".join(f"{k} {v:,}" for k, v in raw['hotel'].value_counts().items()))

    say("\n1. MISSING VALUES")
    say("No cell is empty. Instead the file writes missing values as text:")
    for col in raw.columns:
        n_null, n_na = (raw[col] == "NULL").sum(), (raw[col] == "NA").sum()
        if n_null or n_na:
            word, n = ("NULL", n_null) if n_null else ("NA", n_na)
            say(f"   {col:<10} '{word}' in {n:>7,} rows ({n / len(raw):.1%})")

    say("\n2. DUPLICATES")
    copies = raw.duplicated().sum()
    say(f"   Rows identical to an earlier row in all 32 columns: {copies:,} ({copies / len(raw):.1%})")
    say("   The file has no booking ID, so a true double entry cannot be told apart from")
    say("   several identical rooms booked together (for example a tour group).")

    num = raw.copy()
    int_cols = ["is_canceled", "lead_time", "arrival_date_year", "arrival_date_day_of_month",
                "stays_in_weekend_nights", "stays_in_week_nights", "adults", "babies",
                "is_repeated_guest", "previous_cancellations", "previous_bookings_not_canceled",
                "booking_changes", "days_in_waiting_list", "required_car_parking_spaces",
                "total_of_special_requests"]
    for col in int_cols:
        num[col] = num[col].astype(int)
    num["children"] = pd.to_numeric(num["children"].replace("NA", None))
    num["adr"] = num["adr"].astype(float)
    guests = num["adults"] + num["children"].fillna(0) + num["babies"]
    nights = num["stays_in_weekend_nights"] + num["stays_in_week_nights"]

    say("\n3. RANGES")
    for col in ["lead_time", "stays_in_weekend_nights", "stays_in_week_nights", "adults", "children",
                "babies", "adr", "days_in_waiting_list", "previous_cancellations"]:
        s = num[col]
        say(f"   {col:<26} min {s.min():>8g}   median {s.median():>8g}   max {s.max():>8g}")

    say("\n4. VALUES THAT NEED A DECISION")
    checks = {
        "zero guests (adults + children + babies = 0)": (guests == 0).sum(),
        "zero nights (weekend + week nights = 0)": (nights == 0).sum(),
        "negative ADR": (num["adr"] < 0).sum(),
        "ADR above 1,000": (num["adr"] > 1000).sum(),
        "ADR of zero on a completed stay with nights": ((num["adr"] == 0) & (raw["reservation_status"] == "Check-Out") & (nights > 0)).sum(),
        "is_canceled disagrees with reservation_status": (((raw["is_canceled"] == "1") & (raw["reservation_status"] == "Check-Out"))
                                                          | ((raw["is_canceled"] == "0") & (raw["reservation_status"] != "Check-Out"))).sum(),
        "market_segment or distribution_channel is Undefined": ((raw["market_segment"] == "Undefined") | (raw["distribution_channel"] == "Undefined")).sum(),
        "meal is Undefined": (raw["meal"] == "Undefined").sum(),
    }
    for name, n in checks.items():
        say(f"   {name:<55} {n:>6,}")
    big = num[num["adr"] > 1000].iloc[0]
    say(f"   The ADR above 1,000 is {big['adr']:,.2f} on a {big['hotel']} booking with status {big['reservation_status']}.")
    neg = num[num["adr"] < 0].iloc[0]
    say(f"   The negative ADR is {neg['adr']:.2f} on a {neg['hotel']} booking with status {neg['reservation_status']}.")

    say("\n5. CATEGORIES")
    for col in ["hotel", "reservation_status", "distribution_channel", "market_segment", "deposit_type",
                "customer_type", "meal", "is_repeated_guest"]:
        counts = raw[col].value_counts()
        say(f"   {col}: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    say(f"   country: {raw['country'].nunique()} values (including NULL); top 5: "
        + ", ".join(f"{k} {v:,}" for k, v in raw['country'].value_counts().head(5).items()))

    say("\n6. DATES COVERED")
    month_num = raw["arrival_date_month"].map({m: i for i, m in enumerate(MONTHS, start=1)})
    ym = raw["arrival_date_year"] + "-" + month_num.astype(str).str.zfill(2)
    say(f"   Arrivals from {ym.min()} to {ym.max()}, {ym.nunique()} months")
    for hotel, g in ym.groupby(raw["hotel"]):
        say(f"   {hotel}: {g.nunique()} distinct months")
    say("   2015 has July to December only and 2017 has January to August only.")
    say("   Only 2016 is a full calendar year.")
    say(f"   reservation_status_date runs from {raw['reservation_status_date'].min()} "
        f"to {raw['reservation_status_date'].max()}")

    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "raw_data_profile.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))


if __name__ == "__main__":
    main()
