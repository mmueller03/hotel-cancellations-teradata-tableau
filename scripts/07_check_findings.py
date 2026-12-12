"""Phase 7 check: do the five main findings hold up?

1. Sensitivity: each finding with all rows, and with the identical rows (is_exact_copy = 1) removed.
2. Mix check: is the direct-booking advantage just a lead-time or deposit effect? Compare channels
   inside the same lead-time band, for No Deposit bookings only.

Uses the same cleaning code as the Python validation (scripts/03_build_answer_key.py).
Writes reports/finding_checks.txt and data/processed/answer_key/finding_checks.csv.

Usage: python scripts/07_check_findings.py
"""

import importlib.util
from pathlib import Path

import pandas as pd

from config import ANSWER_KEY_DIR, REPORTS

spec = importlib.util.spec_from_file_location("key", Path(__file__).with_name("03_build_answer_key.py"))
key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(key)

HOTELS = ["City Hotel", "Resort Hotel"]
BANDS = ["0-7 days", "8-30 days", "31-90 days", "91-180 days", "181-365 days", "Over 1 year"]


def rate(g):
    return g["is_canceled"].mean() if len(g) else float("nan")


def adr(g):
    n = g["room_nights_sold"].sum()
    return g["stay_revenue"].sum() / n if n else float("nan")


def findings(a, scenario):
    rows = []

    def add(finding, hotel, measure, value):
        rows.append({"scenario": scenario, "finding": finding, "hotel": hotel, "measure": measure, "value": value})

    for h in HOTELS:
        x = a[a["hotel"] == h]
        ta, di = x[x["distribution_channel"] == "TA/TO"], x[x["distribution_channel"] == "Direct"]
        add("1 Channels", h, "cancel rate TA/TO", rate(ta))
        add("1 Channels", h, "cancel rate Direct", rate(di))
        add("1 Channels", h, "ADR TA/TO", adr(ta))
        add("1 Channels", h, "ADR Direct", adr(di))

        seg = x[x["market_segment"] != "Undefined"].groupby("market_segment").apply(rate, include_groups=False)
        add("2 Groups", h, "cancel rate Groups", seg["Groups"])
        add("2 Groups", h, "highest-cancelling segment", seg.idxmax())

        c = x[x["reservation_status"] == "Canceled"]
        days = c["days_cancelled_before_arrival"]
        add("3 Timing", h, "share cancelled more than 30 days ahead", (days > 30).mean())
        add("3 Timing", h, "share cancelled 0-7 days ahead", (days <= 7).mean())
        add("3 Timing", h, "no-shows (not in the timing chart)", int((x["reservation_status"] == "No-Show").sum()))

        y = x[x["arrival_year"] == 2016]
        by_month = y.groupby("arrival_month_num").apply(adr, include_groups=False)
        add("4 Season 2016", h, "peak month", int(by_month.idxmax()))
        add("4 Season 2016", h, "low month", int(by_month.idxmin()))
        add("4 Season 2016", h, "peak ADR / low ADR", by_month.max() / by_month.min())

        rep, first = x[x["is_repeated_guest"] == 1], x[x["is_repeated_guest"] == 0]
        add("5 Repeat guests", h, "cancel rate first-time", rate(first))
        add("5 Repeat guests", h, "cancel rate repeat", rate(rep))
        add("5 Repeat guests", h, "repeat share booked Direct only", (rep["distribution_channel"] == "Direct").mean())
        add("5 Repeat guests", h, "first-time share booked Direct only", (first["distribution_channel"] == "Direct").mean())
    return rows


def mix_check(a):
    """Cancellation rate, Direct against TA/TO, inside each lead-time band, No Deposit bookings only."""
    rows = []
    nd = a[a["deposit_type"] == "No Deposit"]
    for h in HOTELS:
        for b in BANDS:
            x = nd[(nd["hotel"] == h) & (nd["lead_time_band"] == b)]
            ta, di = x[x["distribution_channel"] == "TA/TO"], x[x["distribution_channel"] == "Direct"]
            rows.append({"hotel": h, "lead_time_band": b, "ta_bookings": len(ta), "ta_cancel_rate": rate(ta),
                         "direct_bookings": len(di), "direct_cancel_rate": rate(di)})
    return pd.DataFrame(rows)


def main():
    d = key.build_clean()
    a = d[d["in_analysis"] == 1]
    u = a[a["is_exact_copy"] == 0]
    f = pd.DataFrame(findings(a, "all rows") + findings(u, "without identical rows"))
    wide = f.pivot_table(index=["finding", "hotel", "measure"], columns="scenario", values="value", aggfunc="first").reset_index()
    wide.to_csv(ANSWER_KEY_DIR / "finding_checks.csv", index=False)
    mix = mix_check(a)
    mix.to_csv(ANSWER_KEY_DIR / "finding_checks_channel_by_lead_time.csv", index=False)

    def fmt(v):
        if isinstance(v, str):
            return v
        if isinstance(v, (int,)) or float(v).is_integer():
            return f"{int(v):,}"
        return f"{v:.1%}" if abs(v) <= 1 else f"{v:,.2f}"

    lines = ["FINDING CHECKS", "Each main finding with all rows and with the 31,994 identical rows removed.", ""]
    for (fi, h), g in wide.groupby(["finding", "hotel"], sort=True):
        lines.append(f"{fi}  {h}")
        for _, r in g.iterrows():
            lines.append(f"   {r['measure']:<42} {fmt(r['all rows']):>12} {fmt(r['without identical rows']):>12}")
        lines.append("")
    lines += ["CHANNEL MIX CHECK (No Deposit bookings only, all rows)",
              "Cancellation rate inside the same lead-time band. Bands with fewer than 100 bookings are marked *.", ""]
    for h, g in mix.groupby("hotel"):
        lines.append(h)
        for _, r in g.iterrows():
            star = "*" if min(r["ta_bookings"], r["direct_bookings"]) < 100 else " "
            lines.append(f"   {r['lead_time_band']:<14} TA/TO {r['ta_cancel_rate']:6.1%} ({r['ta_bookings']:>6,})   "
                         f"Direct {r['direct_cancel_rate']:6.1%} ({r['direct_bookings']:>5,}) {star}")
        lines.append("")
    (REPORTS / "finding_checks.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
