"""Build the presentation: slide pictures (slides/slide-NN.png) and the web page (index.html).

Every number comes from the Python answer key in data/processed/answer_key/, the same
numbers the Teradata results were checked against. Run from the project folder:

    python scripts/06_build_slides.py

Needs Playwright with a Chromium-based browser (it falls back to Microsoft Edge).
"""
from __future__ import annotations

import csv
import json
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEY = ROOT / "data" / "processed" / "answer_key"
OUT = ROOT / "slides"

CITY, RESORT = "#1f5a8c", "#c8581a"   # same hotel colours as the Tableau workbook
INK, MUTED, FAINT, LINE = "#1a1a1a", "#404040", "#595959", "#d9dde2"
NAVY = "#13324d"
AUTHOR = "Michael Mueller"
W, H = 1600, 900


def rows(name: str) -> list[dict]:
    with open(KEY / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pct(x: float) -> str:
    return f"{x * 100:.1f}%"


# ---------- numbers from the answer key ----------
overview = {r["hotel"]: r for r in rows("q1_hotel_overview.csv")}
channel = {(r["hotel"], r["distribution_channel"]): r for r in rows("q2_cancel_by_channel.csv")}
segment = {(r["hotel"], r["market_segment"]): r for r in rows("q2_cancel_by_segment.csv")}
timing = rows("q2_cancel_timing.csv")
monthly = [r for r in rows("q3_monthly.csv") if r["arrival_month_start"].startswith("2016-")]
repeat = {(r["hotel"], r["guest_type"]): r for r in rows("q4_repeat_guests.csv")}
dups = {r["hotel"]: r for r in rows("q6_duplicate_sensitivity.csv")}


def f(r: dict, *names: str) -> float:
    for n in names:
        if n in r and r[n] != "":
            return float(r[n])
    raise KeyError(f"none of {names} in {list(r)}")


# ---------- small SVG chart helpers ----------
def hbars(items, vmax, fmt, width=620, label_w=150, bar_h=30, gap=12, group_gap=22):
    """items: list of groups; each group is (group label, [(series label, value, colour)])."""
    y, parts = 0, []
    plot_w = width - label_w - 80
    for gi, (glabel, bars) in enumerate(items):
        if gi:
            y += group_gap
        top = y
        for slabel, v, col in bars:
            w = max(2, plot_w * v / vmax)
            parts.append(f"<rect x='{label_w}' y='{y}' width='{w:.1f}' height='{bar_h}' rx='4' fill='{col}' />")
            parts.append(f"<text x='{label_w + w + 8:.1f}' y='{y + bar_h * 0.68}' class='val'>{escape(fmt(v))}</text>")
            if slabel:
                parts.append(f"<text x='{label_w - 12}' y='{y + bar_h * 0.68}' class='lab' text-anchor='end'>{escape(slabel)}</text>")
            y += bar_h + gap
        if glabel:
            mid = (top + y - gap) / 2
            parts.append(f"<text x='0' y='{mid + 6}' class='grp'>{escape(glabel)}</text>")
    parts.insert(0, f"<line x1='{label_w}' x2='{label_w}' y1='-6' y2='{y - gap + 6}' stroke='{LINE}' stroke-width='1.5' />")
    return f"<svg width='{width}' height='{y}' viewBox='0 -6 {width} {y + 6}' class='chart'>{''.join(parts)}</svg>"


def vbars(groups, vmax, fmt, width=640, height=360, bar_w=92, inner=14, group_gap=50):
    """groups: list of (group label, colour, [(bar label, value)])."""
    n_bars = sum(len(b) for _, _, b in groups)
    total = n_bars * bar_w + (n_bars - len(groups)) * inner + (len(groups) - 1) * group_gap
    x = (width - total) / 2
    base, plot_h, parts = height - 70, height - 120, []
    for gi, (glabel, col, bars) in enumerate(groups):
        if gi:
            x += group_gap - inner
        start = x
        for blabel, v in bars:
            h = plot_h * v / vmax
            parts.append(f"<rect x='{x:.1f}' y='{base - h:.1f}' width='{bar_w}' height='{h:.1f}' rx='4' fill='{col}' />")
            parts.append(f"<text x='{x + bar_w / 2:.1f}' y='{base - h - 10:.1f}' class='val' text-anchor='middle'>{escape(fmt(v))}</text>")
            parts.append(f"<text x='{x + bar_w / 2:.1f}' y='{base + 26}' class='lab' text-anchor='middle'>{escape(blabel)}</text>")
            x += bar_w + inner
        parts.append(f"<text x='{(start + x - inner) / 2:.1f}' y='{base + 58}' class='grp' text-anchor='middle'>{escape(glabel)}</text>")
    parts.insert(0, f"<line x1='0' x2='{width}' y1='{base}' y2='{base}' stroke='{LINE}' stroke-width='1.5' />")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


def lines(series, labels, vmax, width=1000, height=430):
    """series: list of (name, colour, values). Lines are named at their right end."""
    left, right, top, bottom = 60, 150, 20, 50
    pw, ph = width - left - right, height - top - bottom
    step = pw / (len(labels) - 1)
    parts = []
    for t in range(0, int(vmax) + 1, 50):
        y = top + ph * (1 - t / vmax)
        parts.append(f"<line x1='{left}' x2='{left + pw}' y1='{y:.1f}' y2='{y:.1f}' stroke='{LINE}' stroke-width='1' />")
        parts.append(f"<text x='{left - 12}' y='{y + 6:.1f}' class='lab' text-anchor='end'>{t}</text>")
    for i, m in enumerate(labels):
        parts.append(f"<text x='{left + i * step:.1f}' y='{height - 14}' class='lab' text-anchor='middle'>{m}</text>")
    for name, col, vals in series:
        pts = [(left + i * step, top + ph * (1 - v / vmax)) for i, v in enumerate(vals)]
        parts.append(f"<polyline points='{' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)}' fill='none' stroke='{col}' stroke-width='4' stroke-linejoin='round' />")
        for (x, y), v in zip(pts, vals):
            parts.append(f"<circle cx='{x:.1f}' cy='{y:.1f}' r='6' fill='{col}' stroke='#fff' stroke-width='2' />")
        hi = max(range(len(vals)), key=vals.__getitem__)
        lo = min(range(len(vals)), key=vals.__getitem__)
        for k in (hi, lo):
            x, y = pts[k]
            dy = -16 if k == hi else 30
            parts.append(f"<text x='{x:.1f}' y='{y + dy:.1f}' class='val' text-anchor='middle'>{vals[k]:.0f}</text>")
        x, y = pts[-1]
        parts.append(f"<text x='{x + 14:.1f}' y='{y + 6:.1f}' class='grp'>{escape(name)}</text>")
    return f"<svg width='{width}' height='{height}' class='chart'>{''.join(parts)}</svg>"


def legend():
    return (f"<div class='legend'><span><i style='background:{CITY}'></i>City Hotel</span>"
            f"<span><i style='background:{RESORT}'></i>Resort Hotel</span></div>")


# ---------- the slides ----------
SLIDES: list[dict] = []
checks = {(r["finding"], r["hotel"], r["measure"]): r for r in rows("finding_checks.csv")}


def chk(finding, hotel, measure, scenario):
    return checks[(finding, hotel, measure)][scenario]


ALL, NODUP = "all rows", "without identical rows"


def slide(kicker, title, body, notes, alt):
    SLIDES.append({"n": len(SLIDES) + 1, "kicker": kicker, "title": title, "body": body,
                   "notes": " ".join(notes.split()) if "\n\n" not in notes else "\n\n".join(
                       " ".join(p.split()) for p in notes.strip().split("\n\n")),
                   "alt": alt})


c, r = overview["City Hotel"], overview["Resort Hotel"]
total_bookings = int(f(c, "bookings") + f(r, "bookings"))

# 1 ---------------------------------------------------------------
slide("", "Hotel Booking Cancellations and Revenue Analysis", f"""
<div class='cover'>
  <p class='kick'>Portfolio project &middot; {AUTHOR}</p>
  <h1>Hotel Booking Cancellations and Revenue Analysis</h1>
  <p class='sub'>{total_bookings:,} historical bookings from a city hotel and a resort hotel in Portugal, arrivals July 2015 to August 2017</p>
  <p class='sub'>Teradata SQL &middot; independent Python validation &middot; Tableau</p>
  <div class='strip'><span style='background:{CITY}'></span><span style='background:{RESORT}'></span></div>
</div>""", """
This project analyzes 119,209 historical bookings from a city hotel and a resort hotel in Portugal,
with arrivals from July 2015 to August 2017. The goal is to find where cancellations come from,
which bookings bring the highest nightly revenue, and how guest behavior differs.

I built the analysis in Teradata SQL, validated every result independently in Python,
and presented it in three Tableau dashboards.
""", "Title slide: Hotel Booking Cancellations and Revenue Analysis by Michael Mueller. "
     "119,209 bookings, two hotels in Portugal, 2015 to 2017. Teradata SQL, Python validation, Tableau.")

# 2 ---------------------------------------------------------------
ta_c, ta_r = channel[("City Hotel", "TA/TO")], channel[("Resort Hotel", "TA/TO")]
dr_c, dr_r = channel[("City Hotel", "Direct")], channel[("Resort Hotel", "Direct")]
rp_c, rp_r = repeat[("City Hotel", "Repeat guest")], repeat[("Resort Hotel", "Repeat guest")]
ft_c, ft_r = repeat[("City Hotel", "First-time guest")], repeat[("Resort Hotel", "First-time guest")]
slide("Executive summary", "Direct and repeat bookings offer the clearest opportunity to reduce cancellations", f"""
<div class='cards'>
  <div class='card'><div class='big'>{pct(f(ta_c, 'cancellation_rate'))} <small>vs</small> {pct(f(dr_c, 'cancellation_rate'))}</div>
    <p>Cancellation rate at the city hotel for <b>travel agent and tour operator</b> bookings, against <b>direct</b> bookings.</p></div>
  <div class='card'><div class='big'>{f(dr_r, 'revenue_per_room_night'):.0f} <small>vs</small> {f(ta_r, 'revenue_per_room_night'):.0f}</div>
    <p>Resort <b>ADR</b> for direct bookings against agent bookings. Direct bookings have the higher ADR at both hotels.</p></div>
  <div class='card'><div class='big'>{pct(f(rp_r, 'cancellation_rate'))} <small>vs</small> {pct(f(ft_r, 'cancellation_rate'))}</div>
    <p>Cancellation rate at the resort for <b>repeat guests</b>, against first-time guests.</p></div>
</div>
<p class='take'><b>Proposed actions:</b> test direct-booking and loyalty incentives, review group-block terms at the city hotel,
and build cancellation timing and seasonality into forecasts.</p>""", """
Bookings through travel agents and tour operators cancel most often: 45% at the city hotel, against 18% for direct bookings.
Direct bookings also have the higher average daily rate at both hotels. At the resort it is 118 against 95.

Repeat guests cancel far less than first-time guests: 6% against 29% at the resort.

These patterns still hold when the identical records are removed.
They are associations, not proof of cause, so the recommendations are framed as tests with success measures.
""", "Executive summary. City hotel agent bookings cancel 45.1% against 18.2% for direct. "
     "Resort ADR is 118 for direct against 95 for agents. Resort repeat guests cancel 6.2% against 28.8% for first-time guests.")

# 3 ---------------------------------------------------------------
steps = [
    ("01", "Data profiling", "Examined 119,390 source records for quality issues."),
    ("02", "Data cleaning", "Documented 12 cleaning decisions; kept 119,209 records for analysis."),
    ("03", "SQL analysis", "Calculated business metrics in Teradata SQL."),
    ("04", "Independent validation", "Reproduced results in Python; all 36 checks passed."),
    ("05", "Visualization", "Built three Tableau dashboards."),
]
slide("Methodology", "Data preparation, analysis and validation", "<div class='steps'>" + "".join(
    f"<div class='step'><div class='num'>{n}</div><h3>{t}</h3><p>{escape(d)}</p></div>" for n, t, d in steps
) + "</div><p class='take'>Teradata Vantage (ClearScape Analytics Experience) &middot; Python (pandas) &middot; Tableau Desktop</p>", """
I profiled all 119,390 source records before changing anything.
Twelve documented cleaning decisions left 119,209 bookings for analysis.

The business metrics were calculated in Teradata SQL, then reproduced independently in Python.
All 36 validation checks passed, and the Tableau dashboards were checked against the same results.
""", "Methodology: profiling 119,390 records, 12 cleaning decisions keeping 119,209, Teradata SQL analysis, "
     "independent Python validation with 36 checks passed, three Tableau dashboards.")

# 4 ---------------------------------------------------------------
dc, drs = dups["City Hotel"], dups["Resort Hotel"]


def dgroup(h, col, d):
    return (h, col, [("With", f(d, "cancellation_rate_all_rows")),
                     ("Without", f(d, "cancellation_rate_without_copies"))])


def p0(v):
    return f"{float(v) * 100:.0f}%"


def p1(v):
    return f"{float(v) * 100:.1f}%"


sens = [
    ("Agents cancel more than direct (city)",
     f"{p1(chk('1 Channels', 'City Hotel', 'cancel rate TA/TO', ALL))} vs {p1(chk('1 Channels', 'City Hotel', 'cancel rate Direct', ALL))}",
     f"{p1(chk('1 Channels', 'City Hotel', 'cancel rate TA/TO', NODUP))} vs {p1(chk('1 Channels', 'City Hotel', 'cancel rate Direct', NODUP))}", "Yes"),
    ("City group bookings cancel most",
     f"{p1(chk('2 Groups', 'City Hotel', 'cancel rate Groups', ALL))}, highest",
     f"{p1(chk('2 Groups', 'City Hotel', 'cancel rate Groups', NODUP))}, not highest", "No"),
    ("Cancelled 30+ days ahead (city)",
     p0(chk('3 Timing', 'City Hotel', 'share cancelled more than 30 days ahead', ALL)),
     p0(chk('3 Timing', 'City Hotel', 'share cancelled more than 30 days ahead', NODUP)), "Mostly"),
    ("Resort August ADR vs January",
     f"{float(chk('4 Season 2016', 'Resort Hotel', 'peak ADR / low ADR', ALL)):.1f}x",
     f"{float(chk('4 Season 2016', 'Resort Hotel', 'peak ADR / low ADR', NODUP)):.1f}x", "Yes"),
    ("Repeat vs first-time cancel (resort)",
     f"{p1(chk('5 Repeat guests', 'Resort Hotel', 'cancel rate repeat', ALL))} vs {p1(chk('5 Repeat guests', 'Resort Hotel', 'cancel rate first-time', ALL))}",
     f"{p1(chk('5 Repeat guests', 'Resort Hotel', 'cancel rate repeat', NODUP))} vs {p1(chk('5 Repeat guests', 'Resort Hotel', 'cancel rate first-time', NODUP))}", "Yes"),
]
slide("Data quality", "27% of records are identical, so every finding was tested both ways", f"""
<div class='two wide-left'>
  <div><h3>Cancellation rate, with and without them</h3>{vbars([dgroup('City Hotel', CITY, dc), dgroup('Resort Hotel', RESORT, drs)], 0.5, pct, width=620, height=470, bar_w=110, inner=10, group_gap=40)}</div>
  <div><h3>Does each finding hold without the identical records?</h3>
  <table class='tbl'><tr><th>Finding</th><th>All records</th><th>Identical removed</th><th>Holds?</th></tr>
  {''.join(f"<tr><td>{escape(a)}</td><td>{escape(b)}</td><td>{escape(cc)}</td><td class='{'no' if d == 'No' else 'yes'}'>{d}</td></tr>" for a, b, cc, d in sens)}
  </table></div>
</div>
<p class='take'>31,994 records match another record in every field. With no booking ID they can't be confirmed as duplicates,
so both versions are kept and the Tableau dashboards have a switch to compare them.</p>""", """
About 27% of records, 31,994 rows, match another record in every field.
The data has no booking ID, so they can't be confirmed as duplicates.
A tour operator booking several identical rooms would look exactly the same.

The choice matters. The city hotel's cancellation rate is 41.8% with these records and 30.1% without them.
So I kept both versions, added a switch to the dashboards, and tested each main finding both ways.

Four of the five findings hold. The exception is group bookings:
their cancellation rate halves without the identical records,
which suggests many group blocks are stored as repeated rows.
""", "Data quality: 31,994 identical records. City cancellation rate 41.8% with them, 30.1% without; resort 27.8% and 23.5%. "
     "Table: channel, timing, seasonality and repeat-guest findings hold without them; the group-booking finding does not.")

# 5 ---------------------------------------------------------------
kpi_rows = [
    ("Bookings", lambda x: f"{f(x, 'bookings'):,.0f}"),
    ("Cancellation rate", lambda x: pct(f(x, "cancellation_rate"))),
    ("ADR", lambda x: f"{f(x, 'revenue_per_room_night'):.0f}"),
    ("Room nights sold", lambda x: f"{f(x, 'room_nights_sold'):,.0f}"),
]
slide("Hotel performance", "The city hotel receives nearly twice as many bookings and cancels more often", "<div class='kpis'>" + "".join(
    f"<div class='kpi'><h3>{t}</h3><div class='pair'><div><span class='who' style='color:{CITY}'>&#9632;</span> City Hotel<b>{fn(c)}</b></div>"
    f"<div><span class='who' style='color:{RESORT}'>&#9632;</span> Resort Hotel<b>{fn(r)}</b></div></div></div>"
    for t, fn in kpi_rows) + "</div><p class='take'>ADR (average daily rate) = room revenue &divide; room nights, completed stays only. "
    "The data has no room count, so RevPAR and occupancy can't be calculated.</p>", """
The city hotel has 79,163 bookings, nearly twice the resort's 40,046, and cancels more often: 41.8% against 27.8%.

The city hotel's ADR is higher, 107 against 97.
The resort's guests stay longer, so the two hotels sell a similar number of room nights.

ADR here is room revenue divided by room nights from completed stays.
The data has no room count, so RevPAR and occupancy can't be calculated.
""", "Hotel performance: City Hotel 79,163 bookings, 41.8% cancelled, ADR 107, 134,468 room nights. "
     "Resort Hotel 40,046 bookings, 27.8% cancelled, ADR 97, 119,814 room nights.")

# 6 ---------------------------------------------------------------
chan_order = ["TA/TO", "Direct", "Corporate", "GDS"]


def chan_groups(field):
    out = []
    for ch in chan_order:
        bars = [(h.split()[0], f(channel[(h, ch)], field), col)
                for h, col in (("City Hotel", CITY), ("Resort Hotel", RESORT)) if (h, ch) in channel]
        out.append((ch, bars))
    return out


mix = {(m["hotel"], m["lead_time_band"]): m for m in rows("finding_checks_channel_by_lead_time.csv")}
mx = mix[("City Hotel", "91-180 days")]
ta_share_c = f(ta_c, "bookings") / f(c, "bookings")
ta_share_r = f(ta_r, "bookings") / f(r, "bookings")
slide("Booking channels", "Direct bookings cancel less and have a higher ADR than agent bookings", f"""
{legend()}
<div class='two'>
  <div><h3>Cancellation rate</h3>{hbars(chan_groups('cancellation_rate'), 0.5, pct, width=680, label_w=170)}</div>
  <div><h3>ADR</h3>{hbars(chan_groups('revenue_per_room_night'), 140, lambda v: f'{v:.0f}', width=680, label_w=170)}</div>
</div>
<p class='take'>Agents bring {ta_share_c * 100:.0f}% of city and {ta_share_r * 100:.0f}% of resort bookings. The gap holds within the same lead-time band:
city No Deposit bookings made 91-180 days ahead cancel at {pct(f(mx, 'ta_cancel_rate'))} through agents against {pct(f(mx, 'direct_cancel_rate'))} direct.</p>""", """
Travel agents and tour operators bring most of the volume: 87% of city bookings and 72% of resort bookings.
They also cancel most: 45% at the city hotel and 31% at the resort, against 17 to 18% for direct bookings.
Direct bookings have the higher ADR at both hotels.

Agent bookings tend to be made further ahead, so I compared channels within the same lead-time band.
The gap remains in every band from 8 days to a year at both hotels.

These findings support more investment in direct booking, while keeping the agent relationships that bring most of the volume.
They don't prove that moving a given booking to direct would change its outcome.
""", "Booking channels: cancellation rate and ADR by channel for both hotels. TA/TO cancels 45.1% (city) and 31.5% (resort); "
     "direct 18.2% and 16.9%. Direct ADR 116 and 118; TA/TO 107 and 95.")

# 7 ---------------------------------------------------------------
seg_order = ["Groups", "Offline TA/TO", "Online TA", "Aviation", "Corporate", "Direct", "Complementary"]
seg_bars = [(None, [(s, f(segment[("City Hotel", s)], "cancellation_rate"), CITY)]) for s in seg_order]
groups_c = segment[("City Hotel", "Groups")]
slide("Group bookings", "City hotel group bookings have a 69% cancellation rate, but the figure depends on identical records", f"""
<div class='two wide-left'>
  <div><h3>City Hotel cancellation rate by market segment</h3>{hbars(seg_bars, 0.8, pct, width=820, label_w=190, bar_h=40, gap=14, group_gap=0)}</div>
  <div class='aside'>
    <div class='big'>{p1(chk('2 Groups', 'City Hotel', 'cancel rate Groups', NODUP))}</div><p>group cancellation rate with the identical records removed, below online travel agents.</p>
    <div class='big'>99.8%</div><p>of city bookings marked <b>Non Refund</b> were cancelled. These were concentrated in tour operator group bookings,
    so booking practices or data recording may explain the result.</p>
  </div>
</div>""", """
City hotel group bookings had a 69% cancellation rate, the highest of any market segment.
Without the identical records, it falls to 34%, below online travel agents.
That points to group blocks being stored as repeated rows, so the true group rate is somewhere in that range.

Nearly all reservations classified as Non Refund were also cancelled.
These were concentrated in tour operator group bookings, suggesting that booking practices or data recording affect the result.
Both points need confirming with the hotel before any change to deposit policy.
""", "Group bookings: City Hotel cancellation rate by segment, Groups highest at 68.9%, falling to 33.9% without identical records. "
     "99.8% of Non Refund bookings were cancelled, concentrated in tour operator group bookings.")

# 8 ---------------------------------------------------------------
bands = ["0-7 days", "8-30 days", "31-90 days", "Over 90 days"]


def tgroup(h, col):
    rs = [x for x in timing if x["hotel"] == h]
    return (h, col, [(b, f(x, "cancellations")) for b, x in zip(bands, rs)])


tc, tr = tgroup("City Hotel", CITY), tgroup("Resort Hotel", RESORT)


def share_early(g):
    vals = [v for _, v in g[2]]
    return (vals[2] + vals[3]) / sum(vals), vals[0] / sum(vals)


ec, lc = share_early(tc)
er, lr = share_early(tr)
ns_c, ns_r = int(f(c, "no_shows")), int(f(r, "no_shows"))
slide("Cancellation timing", "About two-thirds of cancellations happen more than 30 days before arrival", f"""
<div class='two wide-left'>
  <div><h3>Cancelled bookings, by days between cancellation and arrival</h3>{vbars([tc, tr], 13000, lambda v: f'{v:,.0f}', width=880, height=480, bar_w=86)}</div>
  <div class='aside'>
    <div class='big'>{ec * 100:.0f}% <small>and</small> {er * 100:.0f}%</div><p>of cancellations at the city hotel and the resort came more than 30 days before arrival.</p>
    <div class='big'>{lc * 100:.0f}%</div><p>came within 7 days of arrival, at both hotels.</p>
  </div>
</div>
<p class='take'>Cancelled bookings only. No-shows ({ns_c:,} city, {ns_r:,} resort) count in the overall cancellation rate but have no cancellation date.</p>""", """
At both hotels, about two-thirds of cancellations happen more than 30 days before arrival.
About 12% happen in the final week.

Earlier cancellations give the hotel more time to recover the booking through inventory management and targeted promotions.
Late cancellations may carry more revenue risk, because there is less time to resell the room.
The data has no rebooking or occupancy information, so it can't show how many released rooms were actually resold.

This chart counts cancelled bookings only. No-shows are part of the overall cancellation rate, but have no cancellation date.
""", "Cancellation timing: cancelled bookings by days before arrival. City 3,854 / 6,727 / 9,534 / 12,049; "
     "resort 1,263 / 2,639 / 3,433 / 3,494 for 0-7, 8-30, 31-90 and over 90 days.")

# 9 ---------------------------------------------------------------
months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
mc = [f(x, "revenue_per_room_night") for x in monthly if x["hotel"] == "City Hotel"]
mr = [f(x, "revenue_per_room_night") for x in monthly if x["hotel"] == "Resort Hotel"]
assert len(mc) == len(mr) == 12, (len(mc), len(mr))
slide("Seasonality", "Resort ADR peaks in August at nearly four times January", f"""
<h3>ADR by arrival month, 2016 (the only full year; each stay counted in the month it began)</h3>
{lines([("Resort Hotel", RESORT, mr), ("City Hotel", CITY, mc)], months, 200, width=1300, height=470)}
<p class='take'>Resort: {max(mr):.0f} in August against {min(mr):.0f} in January. City: {max(mc):.0f} in September against {min(mc):.0f} in January,
much less seasonal variation.</p>""", """
In 2016, the only full year in the data, the resort's ADR ranged from 46 in January to 177 in August, nearly four times as much.
The city hotel has much less seasonal variation: 77 in January and 120 at its September peak.

Revenue is grouped by the month each stay began, not split across calendar nights.

For the resort, summer bookings carry far more value per night,
so cancellation policies and demand forecasts should account for them.
""", "Seasonality: 2016 ADR by arrival month. Resort from 46 in January to 177 in August; city from 77 in January to 120 in September.")

# 10 --------------------------------------------------------------
def rgroup(h, col):
    return (h, col, [("First-time", f(repeat[(h, "First-time guest")], "cancellation_rate")),
                     ("Repeat", f(repeat[(h, "Repeat guest")], "cancellation_rate"))])


dcs = lambda x: f(x, "share_booked_direct_or_corporate") * 100
slide("Repeat guests", "Repeat guests have much lower cancellation rates", f"""
<div class='two wide-left'>
  <div><h3>Cancellation rate, first-time against repeat guests</h3>{vbars([rgroup('City Hotel', CITY), rgroup('Resort Hotel', RESORT)], 0.5, pct, width=860, height=470, bar_w=130)}</div>
  <div class='aside'>
    <div class='big'>{f(rp_c, 'share_of_bookings') * 100:.1f}% <small>and</small> {f(rp_r, 'share_of_bookings') * 100:.1f}%</div><p>of bookings at the city hotel and the resort are from repeat guests.</p>
    <div class='big'>{dcs(rp_c):.0f}% <small>and</small> {dcs(rp_r):.0f}%</div><p>of repeat-guest bookings came direct or through a corporate channel,
    against {dcs(ft_c):.0f}% and {dcs(ft_r):.0f}% for first-time guests.</p>
  </div>
</div>
<p class='take'>The data flags each booking as a repeat guest or not; it has no guest IDs, so this compares bookings, not individual customers over time.</p>""", """
Repeat guests make up only 2 to 4% of bookings, but cancel far less:
22% against 42% at the city hotel, and 6% against 29% at the resort.

They also book differently. About two-thirds of repeat-guest bookings come direct or through a corporate channel,
against 11% of first-time bookings at the city hotel.

The data flags each booking as a repeat guest or not, but has no guest IDs,
so this compares bookings rather than following customers over time.
A loyalty incentive is worth testing, measured by the repeat-booking share and its cancellation rate.
""", "Repeat guests: city cancellation 42.3% first-time against 22.2% repeat; resort 28.8% against 6.2%. "
     "Repeat guests are 2.5% and 4.4% of bookings; 69% and 64% book direct or corporate.")

# 11 --------------------------------------------------------------
uses = ["Compare hotel performance and booking channels",
        "Identify high-risk market segments and lead times",
        "Explore seasonal revenue by month",
        "Compare repeat and first-time guests",
        "Switch the identical records on or off"]
slide("Tableau dashboards", "Interactive Tableau dashboards", f"""
<div class='two dash'>
  <img class='shot' src='../reports/screenshots/overview.png' alt='' />
  <div><h3>What a manager can do</h3><ul>{''.join(f'<li>{escape(x)}</li>' for x in uses)}</ul></div>
</div>
<p class='take'>Three dashboards: overview, cancellations, and season and guests. Workbook: <code>reports/hotel_cancellations_revenue.twbx</code></p>""", """
There are three dashboards: an overview, a cancellations view, and a season and guests view.

A manager can compare hotels and booking channels, find the market segments and lead times with the most cancellations,
explore revenue by month, and compare repeat with first-time guests.
The switch in the corner shows every number with or without the identical records.
""", "Tableau overview dashboard: headline numbers by hotel, cancellation rate and ADR by booking channel, and a switch for identical records.")

# 12 --------------------------------------------------------------
recs = [
    ("Grow direct bookings", "Test a direct-booking incentive, such as a better rate or perk.", "Direct booking share, its cancellation rate, net revenue"),
    ("Encourage repeat visits", "Pilot a loyalty offer for returning guests.", "Repeat booking share and its cancellation rate"),
    ("Reduce group cancellation risk", "Review group release deadlines and deposit terms at the city hotel; confirm how Non Refund is recorded.", "Group cancellation rate"),
    ("Improve revenue planning", "Build cancellation timing and seasonality into demand forecasts.", "Forecast accuracy; room nights lost to late cancellations"),
]
illus_bookings = f(ta_c, "bookings") * 0.01
illus_nights = illus_bookings * f(c, "avg_nights_per_stay")
illus_rev = illus_nights * f(ta_c, "revenue_per_room_night")
slide("Recommendations", "Business recommendations and success metrics", f"""
<table class='tbl recs'><tr><th>Recommendation</th><th>Proposed action</th><th>Success metric</th></tr>
{''.join(f"<tr><td><b>{escape(a)}</b></td><td>{escape(b)}</td><td>{escape(m)}</td></tr>" for a, b, m in recs)}
</table>
<p class='take'><b>Illustrative scenario, not a measured result:</b> each 1-point drop in the city hotel's agent cancellation rate
would mean about {illus_bookings:,.0f} more completed stays, {illus_nights:,.0f} room nights and {illus_rev / 1000:,.0f} thousand in revenue over the 26 months,
if those rooms would not otherwise have been resold.</p>""", """
I recommend four actions, each with a way to measure it.

First, test a direct-booking incentive, and track the direct share, its cancellation rate and net revenue.
Second, pilot a loyalty offer for returning guests, and track the repeat-booking share.
Third, review group release deadlines and deposit terms at the city hotel, and confirm how Non Refund bookings are recorded.
Fourth, build cancellation timing and seasonality into demand forecasts.

As a sense of scale: each one-point drop in the city hotel's agent cancellation rate would mean about 690 more completed stays,
roughly 214 thousand in revenue over the period. That assumes the rooms would not otherwise have been resold, so it is an upper bound.
""", "Recommendations table: grow direct bookings, encourage repeat visits, reduce group cancellation risk, improve revenue planning, "
     "each with a proposed action and success metric. Illustrative scenario for a one-point drop in agent cancellations.")

# 13 --------------------------------------------------------------
limits = [
    "Historical, exploratory analysis of two properties; not a picture of today's market.",
    "No room count, so no RevPAR or occupancy.",
    "Currency not named in the source (most likely euros).",
    "Only 2016 is a full year; 2015 and 2017 are partial years.",
    "No booking or guest IDs, so identical records can't be confirmed as duplicates.",
    "Findings are associations, not proof of cause.",
]
features = ["QUALIFY with ROW_NUMBER and RANK", "Volatile tables (ON COMMIT PRESERVE ROWS)",
            "Window frames for same month last year", "CREATE TABLE AS with a primary index",
            "NULLIFZERO and FLOAT casts for safe rates", "COLLECT STATISTICS"]
slide("Appendix", "Appendix: technical implementation and limitations", f"""
<div class='two'>
  <div><h3>Limitations</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in limits)}</ul></div>
  <div><h3>Teradata SQL features used</h3><ul class='sm'>{''.join(f'<li>{escape(x)}</li>' for x in features)}</ul></div>
</div>
<p class='take'>Data: Antonio, Almeida &amp; Nunes (2019), Hotel booking demand datasets, <i>Data in Brief</i> 22 (CC BY 4.0).</p>""", """
This is a historical, exploratory analysis of two properties, and the results shouldn't be read as current industry conditions.
The data has no room count, no booking or guest IDs, and names no currency. Only 2016 is a full year.

The Teradata work used QUALIFY to filter on a ranking without a subquery, volatile tables to reuse monthly totals,
and window frames to compare each month with the same month a year earlier.
The SQL, cleaning log and validation scripts are in the GitHub repository.
""", "Appendix: limitations of the data, and the Teradata SQL features used.")


# ---------- render ----------
CSS = f"""
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: #888; font-family: 'Segoe UI', Arial, sans-serif; color: {INK}; }}
.slide {{ width: {W}px; height: {H}px; background: #fff; position: relative; overflow: hidden; margin: 0 0 20px; padding: 64px 80px 56px; }}
.slide::before {{ content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 14px; background: linear-gradient({CITY} 0 50%, {RESORT} 50% 100%); }}
.slide > .k {{ font-size: 18px; letter-spacing: .16em; text-transform: uppercase; font-weight: 700; color: {CITY}; margin: 0 0 10px; }}
.slide > h2 {{ font-size: 44px; line-height: 1.18; margin: 0 0 30px; font-weight: 700; color: {NAVY}; max-width: 1380px; }}
.slide .foot {{ position: absolute; right: 80px; bottom: 26px; font-size: 16px; color: {FAINT}; }}
h3 {{ font-size: 22px; margin: 0 0 18px; color: {INK}; font-weight: 600; }}
p, li {{ font-size: 24px; line-height: 1.5; color: {MUTED}; }}
b {{ color: {INK}; }}
.take {{ position: absolute; left: 80px; right: 80px; bottom: 60px; margin: 0; padding-top: 16px; border-top: 2px solid {LINE}; font-size: 21px; }}
.chart text {{ font-family: 'Segoe UI', Arial, sans-serif; }}
.chart .val {{ font-size: 20px; font-weight: 600; fill: {INK}; }}
.chart .lab {{ font-size: 18px; fill: {MUTED}; }}
.chart .grp {{ font-size: 20px; font-weight: 600; fill: {INK}; }}
.legend {{ position: absolute; right: 80px; top: 70px; display: flex; gap: 26px; font-size: 19px; color: {MUTED}; }}
.legend i {{ display: inline-block; width: 18px; height: 18px; border-radius: 4px; margin-right: 8px; vertical-align: -3px; }}
.two {{ display: grid; grid-template-columns: 1fr 1fr; gap: 60px; }}
.two.wide-left {{ grid-template-columns: auto 1fr; }}
.aside .big, .card .big {{ font-size: 52px; font-weight: 700; color: {NAVY}; line-height: 1.1; }}
.big small {{ font-size: 26px; color: {MUTED}; font-weight: 600; }}
.aside p {{ margin: 6px 0 30px; }}
.cover {{ padding-top: 130px; }}
.cover .kick {{ font-size: 22px; letter-spacing: .14em; text-transform: uppercase; font-weight: 700; color: {CITY}; }}
.cover h1 {{ font-size: 66px; line-height: 1.12; color: {NAVY}; margin: 10px 0 30px; max-width: 1300px; }}
.cover .sub {{ font-size: 26px; color: {MUTED}; }}
.strip {{ display: flex; gap: 10px; margin-top: 60px; }}
.strip span {{ width: 120px; height: 12px; border-radius: 6px; }}
.cards {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 36px; margin-top: 10px; }}
.card {{ border: 2px solid {LINE}; border-radius: 14px; padding: 40px 36px; min-height: 420px; }}
.card .big {{ font-size: 76px; }}
.card p {{ font-size: 27px; }}
.card p {{ margin: 14px 0 0; }}
.steps {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 22px; margin-top: 30px; }}
.step {{ border-top: 6px solid {CITY}; background: #f4f6f8; border-radius: 0 0 12px 12px; padding: 24px 22px 28px; min-height: 380px; }}
.step:nth-child(even) {{ border-top-color: {RESORT}; }}
.step .num, .rec .num {{ font-size: 40px; font-weight: 700; color: {NAVY}; }}
.step h3 {{ font-size: 28px; margin: 6px 0 12px; }}
.step p {{ margin: 0; font-size: 24px; }}
.kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 28px; margin-top: 20px; }}
.kpi {{ border: 2px solid {LINE}; border-radius: 14px; padding: 32px 30px 40px; }}
.kpi h3 {{ font-size: 25px; }}
.kpi .pair div {{ font-size: 20px; color: {MUTED}; margin-top: 18px; }}
.kpi .pair div {{ margin-top: 34px; }}
.kpi .pair b {{ display: block; font-size: 64px; color: {INK}; line-height: 1.15; }}
.recs {{ display: grid; gap: 24px; }}
.rec {{ display: grid; grid-template-columns: 70px 1fr; border: 2px solid {LINE}; border-radius: 14px; padding: 20px 28px; }}
.rec h3 {{ font-size: 26px; margin: 4px 0 4px; }}
.rec p {{ margin: 0; font-size: 23px; }}
.rec .ev {{ color: {CITY}; font-weight: 600; font-size: 20px; margin-top: 6px; }}
.shot {{ display: block; height: 560px; border: 2px solid {LINE}; border-radius: 8px; margin: -6px auto 0; }}
ul {{ margin: 0; padding-left: 30px; }} li {{ margin-bottom: 16px; font-size: 27px; }}
code {{ font-size: 19px; }}
.tbl {{ border-collapse: collapse; width: 100%; font-size: 21px; color: {MUTED}; }}
.tbl th {{ text-align: left; font-size: 19px; color: {INK}; border-bottom: 3px solid {NAVY}; padding: 10px 14px; }}
.tbl td {{ padding: 9px 12px; border-bottom: 1px solid {LINE}; vertical-align: top; line-height: 1.35; }}
.tbl td.yes {{ color: {INK}; font-weight: 700; }}
.tbl td.no {{ color: {RESORT}; font-weight: 700; }}
.tbl.recs td {{ font-size: 23px; padding: 18px 14px; }}
.tbl.recs th {{ font-size: 21px; }}
.dash {{ grid-template-columns: auto 1fr; gap: 44px; align-items: start; }}
.dash .shot {{ height: 520px; margin: 0; }}
.dash li {{ font-size: 25px; }}
ul.sm li {{ font-size: 24px; margin-bottom: 12px; }}
.cover .sub + .sub {{ margin-top: -6px; font-weight: 600; color: {CITY}; }}
.card .big {{ font-size: 50px; white-space: nowrap; }}
"""


def deck_html() -> str:
    body = "".join(
        f"<section class='slide' id='s{s['n']}'>"
        + (f"<p class='k'>{escape(s['kicker'])}</p><h2>{escape(s['title'])}</h2>" if s["kicker"] else "")
        + s["body"] + f"<div class='foot'>{s['n']} / {len(SLIDES)}</div></section>"
        for s in SLIDES)
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"


def render() -> None:
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    deck = OUT / "deck.html"
    deck.write_text(deck_html(), encoding="utf-8")
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch()
        except Exception:
            browser = p.chromium.launch(channel="msedge")
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1.2)
        page.goto(deck.as_uri())
        page.wait_for_load_state("networkidle")
        for s in SLIDES:
            page.locator(f"#s{s['n']}").screenshot(path=str(OUT / f"slide-{s['n']:02d}.png"))
        browser.close()
    print(f"Wrote {len(SLIDES)} slides to {OUT}")


def write_index() -> None:
    data = json.dumps([{k: s[k] for k in ("n", "kicker", "title", "notes", "alt")} for s in SLIDES], ensure_ascii=False)
    html = (ROOT / "scripts" / "slides_template.html").read_text(encoding="utf-8").replace("/*SLIDES*/[]", data)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print("Wrote index.html")


def write_pdf() -> None:
    from PIL import Image
    pages = [Image.open(OUT / f"slide-{s['n']:02d}.png").convert("RGB") for s in SLIDES]
    pages[0].save(OUT / "hotel_cancellations_revenue_slides.pdf", save_all=True, append_images=pages[1:], resolution=144)
    print("Wrote the PDF")


if __name__ == "__main__":
    render()
    write_pdf()
    write_index()
