"""Phase 5a: the answer key, built in Python without any of the SQL.

The same cleaning rules (docs/04_data_cleaning_log.md) and the same definitions
(docs/01_project_brief.md) are written a second time in pandas. If Teradata and
pandas agree, the SQL is very unlikely to be wrong in the same way.

Writes:
  data/processed/answer_key/<name>.csv   one file per Teradata export, same columns
  reports/answer_key.txt                 the numbers to check the Tableau dashboard against

Usage: python scripts/03_build_answer_key.py
"""

import pandas as pd

from config import ANSWER_KEY_DIR, MONTHS, RAW_CSV, REPORTS


def build_clean():
    raw = pd.read_csv(RAW_CSV, dtype=str, keep_default_na=False)
    d = pd.DataFrame({"booking_id": range(1, len(raw) + 1)})
    d["hotel"] = raw["hotel"]
    d["is_exact_copy"] = raw.duplicated().astype(int)                              # C8
    for col in ["is_canceled", "lead_time", "adults", "babies", "is_repeated_guest",
                "previous_cancellations", "total_of_special_requests"]:
        d[col] = raw[col].astype(int)
    d["children"] = raw["children"].replace("NA", "0").astype(int)                  # C3
    d["country"] = raw["country"].replace("NULL", None)                             # C1
    for col in ["reservation_status", "distribution_channel", "market_segment", "deposit_type"]:
        d[col] = raw[col]
    d["adr"] = raw["adr"].astype(float).round(2)
    d["arrival_date"] = pd.to_datetime(dict(                                         # C2
        year=raw["arrival_date_year"].astype(int),
        month=raw["arrival_date_month"].map({m: i for i, m in enumerate(MONTHS, start=1)}),
        day=raw["arrival_date_day_of_month"].astype(int)))
    d["arrival_month_start"] = d["arrival_date"].dt.to_period("M").dt.to_timestamp()
    d["arrival_year"] = d["arrival_date"].dt.year
    d["arrival_month_num"] = d["arrival_date"].dt.month
    d["status_date"] = pd.to_datetime(raw["reservation_status_date"])
    d["total_nights"] = raw["stays_in_weekend_nights"].astype(int) + raw["stays_in_week_nights"].astype(int)
    checked_out = d["reservation_status"] == "Check-Out"                             # C11
    d["stays"] = checked_out.astype(int)
    d["room_nights_sold"] = d["total_nights"].where(checked_out, 0)
    d["stay_revenue"] = (d["adr"] * d["total_nights"]).where(checked_out, 0.0).round(2)
    d["days_cancelled_before_arrival"] = (d["arrival_date"] - d["status_date"]).dt.days.where(
        d["reservation_status"] == "Canceled")
    guests = d["adults"] + d["children"] + d["babies"]
    d["in_analysis"] = ((guests > 0) & (d["adr"] >= 0)).astype(int)                 # C4, C6
    d["flag_zero_guests"] = (guests == 0).astype(int)
    d["flag_negative_adr"] = (d["adr"] < 0).astype(int)
    d["lead_time_band_order"] = pd.cut(d["lead_time"], [-1, 7, 30, 90, 180, 365, 10_000], labels=False) + 1
    d["lead_time_band"] = d["lead_time_band_order"].map(
        {1: "0-7 days", 2: "8-30 days", 3: "31-90 days", 4: "91-180 days", 5: "181-365 days", 6: "Over 1 year"})
    return d


def summarise(g):
    """The standard set of measures for any group of bookings."""
    out = pd.Series({
        "bookings": len(g),
        "cancelled_bookings": g["is_canceled"].sum(),
        "room_nights_sold": g["room_nights_sold"].sum(),
        "revenue": g["stay_revenue"].sum(),
    })
    out["cancellation_rate"] = out["cancelled_bookings"] / out["bookings"]
    out["revenue_per_room_night"] = out["revenue"] / out["room_nights_sold"] if out["room_nights_sold"] else None
    return out


def main():
    d = build_clean()
    a = d[d["in_analysis"] == 1]
    keys = {}

    q1 = a.groupby("hotel").apply(summarise, include_groups=False)
    q1["no_shows"] = a[a["reservation_status"] == "No-Show"].groupby("hotel").size()
    q1["avg_lead_time_days"] = a.groupby("hotel")["lead_time"].mean()
    q1["avg_nights_per_stay"] = a.groupby("hotel")["room_nights_sold"].sum() / a.groupby("hotel")["stays"].sum()
    keys["q1_hotel_overview"] = q1.reset_index()

    keys["q2_cancel_by_channel"] = a.groupby(["hotel", "distribution_channel"]).apply(summarise, include_groups=False).reset_index()
    keys["q2_cancel_by_segment"] = a.groupby(["hotel", "market_segment"]).apply(summarise, include_groups=False).reset_index()
    keys["q2_cancel_by_lead_time_and_deposit"] = (
        a.groupby(["hotel", "lead_time_band", "deposit_type"]).apply(summarise, include_groups=False)
        .reset_index()[["hotel", "lead_time_band", "deposit_type", "bookings", "cancelled_bookings", "cancellation_rate"]])

    c = a[a["reservation_status"] == "Canceled"].copy()
    c["cancel_window"] = pd.cut(c["days_cancelled_before_arrival"], [-10_000, 7, 30, 90, 100_000],
                                labels=["0-7 days before", "8-30 days before", "31-90 days before", "More than 90 days before"])
    keys["q2_cancel_timing"] = (c.groupby(["hotel", "cancel_window"], observed=True)
                                .agg(cancellations=("booking_id", "size"), nights_released=("total_nights", "sum")).reset_index())

    m = a.groupby(["hotel", "arrival_month_start"]).apply(summarise, include_groups=False).reset_index()
    m["rprn_same_month_last_year"] = m.groupby("hotel")["revenue_per_room_night"].shift(12)
    keys["q3_monthly"] = m
    m16 = m[m["arrival_month_start"].dt.year == 2016].copy()
    m16["arrival_year"] = 2016
    m16["month"] = m16["arrival_month_start"].dt.month
    peak = m16.loc[m16.groupby("hotel")["revenue_per_room_night"].idxmax()]
    low = m16.loc[m16.groupby("hotel")["revenue_per_room_night"].idxmin()]
    keys["q3_peak_month_per_year"] = peak.rename(columns={"month": "peak_month_num", "revenue_per_room_night": "peak_revenue_per_room_night"})[
        ["hotel", "arrival_year", "peak_month_num", "peak_revenue_per_room_night", "room_nights_sold"]]
    keys["q3_low_month_per_year"] = low.rename(columns={"month": "low_month_num", "revenue_per_room_night": "low_revenue_per_room_night"})[
        ["hotel", "arrival_year", "low_month_num", "low_revenue_per_room_night", "room_nights_sold"]]

    a2 = a.assign(guest_type=a["is_repeated_guest"].map({1: "Repeat guest", 0: "First-time guest"}),
                  direct=a["distribution_channel"].isin(["Direct", "Corporate"]).astype(int))
    rg = a2.groupby(["hotel", "guest_type"]).apply(summarise, include_groups=False)
    grp = a2.groupby(["hotel", "guest_type"])
    rg["share_of_bookings"] = rg["bookings"] / rg.groupby(level="hotel")["bookings"].transform("sum")
    rg["avg_lead_time_days"] = grp["lead_time"].mean()
    rg["avg_nights_per_stay"] = grp["room_nights_sold"].sum() / grp["stays"].sum()
    rg["avg_special_requests"] = grp["total_of_special_requests"].mean()
    rg["share_booked_direct_or_corporate"] = grp["direct"].mean()
    keys["q4_repeat_guests"] = rg.reset_index()

    a3 = a.assign(previous_cancellations_group=a["previous_cancellations"].clip(upper=2).map({0: "0", 1: "1", 2: "2 or more"}))
    keys["q4_cancel_by_past_cancellations"] = (a3.groupby(["hotel", "previous_cancellations_group"])
                                               .apply(summarise, include_groups=False).reset_index()
                                               [["hotel", "previous_cancellations_group", "bookings", "cancellation_rate"]])

    ctry = (a.assign(country=a["country"].fillna("Unknown")).groupby(["hotel", "country"])
            .apply(summarise, include_groups=False).reset_index())
    ctry["revenue_rank"] = ctry.groupby("hotel")["revenue"].rank(ascending=False, method="min")
    keys["q5_top_countries"] = ctry[ctry["revenue_rank"] <= 3][["hotel", "country", "bookings", "revenue", "cancellation_rate", "revenue_rank"]]

    u = a[a["is_exact_copy"] == 0]
    q6 = pd.DataFrame({
        "bookings_all_rows": a.groupby("hotel").size(),
        "bookings_without_copies": u.groupby("hotel").size(),
        "cancellation_rate_all_rows": a.groupby("hotel")["is_canceled"].mean(),
        "cancellation_rate_without_copies": u.groupby("hotel")["is_canceled"].mean(),
        "rprn_all_rows": a.groupby("hotel")["stay_revenue"].sum() / a.groupby("hotel")["room_nights_sold"].sum(),
        "rprn_without_copies": u.groupby("hotel")["stay_revenue"].sum() / u.groupby("hotel")["room_nights_sold"].sum(),
    })
    keys["q6_duplicate_sensitivity"] = q6.reset_index()

    excluded = d[d["in_analysis"] == 0]
    keys["tableau_excluded_rows"] = pd.DataFrame({
        "reason": ["Negative ADR", "Zero guests"],
        "bookings": [int(excluded["flag_negative_adr"].sum()), int(excluded["flag_zero_guests"].sum())]})

    count_cols = ["bookings", "cancelled_bookings", "room_nights_sold", "no_shows", "cancellations",
                  "nights_released", "revenue_rank", "bookings_all_rows", "bookings_without_copies"]
    for name, df in keys.items():
        for col in count_cols:
            if col in df.columns:
                df[col] = df[col].astype(int)

    ANSWER_KEY_DIR.mkdir(parents=True, exist_ok=True)
    for name, df in keys.items():
        df.to_csv(ANSWER_KEY_DIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")

    write_text_key(a, d, keys)
    print(f"Answer key: {len(keys)} tables in {ANSWER_KEY_DIR}, summary in {REPORTS / 'answer_key.txt'}")


def write_text_key(a, d, k):
    out = []
    say = out.append
    money = lambda x: f"{x:,.0f}"
    say("ANSWER KEY")
    say("Every number on the Tableau dashboard should match this file.")
    say("Money is in the hotels' currency (the source paper does not name it; the hotels are in Portugal, so most likely euros).")
    say(f"Bookings in the analysis: {len(a):,} of {len(d):,} ({len(d) - len(a)} left out, see the cleaning log)")
    say("Arrivals July 2015 to August 2017. Only 2016 is a full year.\n")

    say("1. HEADLINE NUMBERS BY HOTEL (dashboard: Overview)")
    t = k["q1_hotel_overview"].set_index("hotel")
    all_ = a
    rows = []
    for h, r in t.iterrows():
        rows.append((h, r["bookings"], r["cancellation_rate"], r["no_shows"], r["room_nights_sold"], r["revenue"],
                     r["revenue_per_room_night"], r["avg_lead_time_days"], r["avg_nights_per_stay"]))
    rows.append(("Both hotels", len(all_), all_["is_canceled"].mean(), (all_["reservation_status"] == "No-Show").sum(),
                 all_["room_nights_sold"].sum(), all_["stay_revenue"].sum(),
                 all_["stay_revenue"].sum() / all_["room_nights_sold"].sum(), all_["lead_time"].mean(),
                 all_["room_nights_sold"].sum() / all_["stays"].sum()))
    say(f"   {'':<13}{'Bookings':>9}{'Cancel %':>10}{'No-shows':>10}{'Room nights':>13}{'Revenue':>13}{'Rev/room night':>16}{'Lead time':>11}{'Nights/stay':>13}")
    for h, b, cr, ns, rn, rev, rprn, lt, nps in rows:
        say(f"   {h:<13}{b:>9,}{cr:>10.1%}{ns:>10,}{rn:>13,}{money(rev):>13}{rprn:>16.2f}{lt:>11.1f}{nps:>13.2f}")

    def table(title, name, label_col):
        say(f"\n{title}")
        t = k[name]
        say(f"   {'Hotel':<14}{label_col.replace('_', ' ').capitalize():<20}{'Bookings':>9}{'Cancel %':>10}{'Room nights':>13}{'Rev/room night':>16}")
        for _, r in t.sort_values(["hotel", "bookings"], ascending=[True, False]).iterrows():
            rp = "" if pd.isna(r["revenue_per_room_night"]) else f"{r['revenue_per_room_night']:.2f}"
            say(f"   {r['hotel']:<14}{r[label_col]:<20}{r['bookings']:>9,}{r['cancellation_rate']:>10.1%}{r['room_nights_sold']:>13,}{rp:>16}")

    table("2. CANCELLATIONS AND VALUE BY DISTRIBUTION CHANNEL (dashboard: Cancellations)", "q2_cancel_by_channel", "distribution_channel")
    table("3. CANCELLATIONS AND VALUE BY MARKET SEGMENT", "q2_cancel_by_segment", "market_segment")

    say("\n4. CANCELLATION RATE BY DEPOSIT TYPE")
    for (h, dep), g in a.groupby(["hotel", "deposit_type"]):
        say(f"   {h:<14}{dep:<12}{len(g):>8,} bookings   {g['is_canceled'].mean():>6.1%} cancelled")

    say("\n5. WHEN CANCELLATIONS HAPPEN (cancelled bookings only, not no-shows)")
    for _, r in k["q2_cancel_timing"].iterrows():
        say(f"   {r['hotel']:<14}{r['cancel_window']:<26}{r['cancellations']:>7,} cancellations{r['nights_released']:>8,} nights released")

    say("\n6. SEASON (2016, the only full year; dashboard: Seasonality)")
    for name, word in [("q3_peak_month_per_year", "peak"), ("q3_low_month_per_year", "low")]:
        for _, r in k[name].iterrows():
            say(f"   {r['hotel']:<14}{word:<5} month {MONTHS[int(r[word + '_month_num']) - 1]:<10}"
                f" revenue per room night {r[word + '_revenue_per_room_night']:.2f}")

    say("\n7. REPEAT GUESTS (dashboard: Guests)")
    say(f"   {'Hotel':<14}{'Guest type':<18}{'Share':>7}{'Cancel %':>10}{'Lead time':>11}{'Nights/stay':>13}{'Rev/room night':>16}{'Direct/corp':>13}")
    for _, r in k["q4_repeat_guests"].iterrows():
        say(f"   {r['hotel']:<14}{r['guest_type']:<18}{r['share_of_bookings']:>7.1%}{r['cancellation_rate']:>10.1%}"
            f"{r['avg_lead_time_days']:>11.1f}{r['avg_nights_per_stay']:>13.2f}{r['revenue_per_room_night']:>16.2f}"
            f"{r['share_booked_direct_or_corporate']:>13.1%}")
    say("   By previous cancellations:")
    for _, r in k["q4_cancel_by_past_cancellations"].iterrows():
        say(f"   {r['hotel']:<14}{r['previous_cancellations_group']:<10}{r['bookings']:>8,} bookings{r['cancellation_rate']:>8.1%} cancelled")

    say("\n8. TOP 3 GUEST COUNTRIES BY REVENUE")
    for _, r in k["q5_top_countries"].sort_values(["hotel", "revenue_rank"]).iterrows():
        say(f"   {r['hotel']:<14}{int(r['revenue_rank'])}. {r['country']:<6}{money(r['revenue']):>12} revenue{r['cancellation_rate']:>8.1%} cancelled")

    say("\n9. EFFECT OF THE 31,994 IDENTICAL ROWS")
    for _, r in k["q6_duplicate_sensitivity"].iterrows():
        say(f"   {r['hotel']:<14}cancel rate {r['cancellation_rate_all_rows']:.1%} with them, {r['cancellation_rate_without_copies']:.1%} without; "
            f"revenue per room night {r['rprn_all_rows']:.2f} with, {r['rprn_without_copies']:.2f} without")

    (REPORTS / "answer_key.txt").write_text("\n".join(out) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
