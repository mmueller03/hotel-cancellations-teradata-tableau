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


def slide(kicker, title, body, notes):
    SLIDES.append({"n": len(SLIDES) + 1, "kicker": kicker, "title": title, "body": body, "notes": notes.strip()})


c, r = overview["City Hotel"], overview["Resort Hotel"]
total_bookings = int(f(c, "bookings") + f(r, "bookings"))

slide("", "Hotel cancellations and revenue", f"""
<div class='cover'>
  <p class='kick'>Portfolio project &middot; Teradata SQL &middot; Tableau &middot; Python</p>
  <h1>Why two hotels lose bookings, and where their most valuable nights come from</h1>
  <p class='sub'>{total_bookings:,} real bookings &middot; a city hotel and a resort hotel in Portugal &middot; arrivals July 2015 to August 2017</p>
  <div class='strip'><span style='background:{CITY}'></span><span style='background:{RESORT}'></span></div>
</div>""", """
This project looks at real booking data from two hotels in Portugal, a city hotel and a resort hotel.
There are about 119,000 bookings, with arrivals from July 2015 to August 2017.

The question a hotel revenue manager would ask is simple:
we lose a lot of rooms to cancellations, so where do they come from,
and which bookings bring the most valuable nights?

I did the loading, cleaning and analysis in Teradata SQL,
checked every result against a separate Python calculation,
and built the dashboards in Tableau.
""")

ta_c, ta_r = channel[("City Hotel", "TA/TO")], channel[("Resort Hotel", "TA/TO")]
dr_c, dr_r = channel[("City Hotel", "Direct")], channel[("Resort Hotel", "Direct")]
rp_r, ft_r = repeat[("Resort Hotel", "Repeat guest")], repeat[("Resort Hotel", "First-time guest")]
slide("The answer", "Cancellations come from agents and groups; direct and repeat guests are the better bet", f"""
<div class='cards'>
  <div class='card'><div class='big'>{pct(f(ta_c, 'cancellation_rate'))}</div>
    <p>of City Hotel bookings through <b>travel agents and tour operators</b> are cancelled, against {pct(f(dr_c, 'cancellation_rate'))} for direct bookings.</p></div>
  <div class='card'><div class='big'>{f(dr_r, 'revenue_per_room_night'):.0f} <small>vs</small> {f(ta_r, 'revenue_per_room_night'):.0f}</div>
    <p>Revenue per room night at the resort for <b>direct</b> bookings against agent bookings. Direct nights are worth more at both hotels.</p></div>
  <div class='card'><div class='big'>{pct(f(rp_r, 'cancellation_rate'))}</div>
    <p>of <b>repeat guests</b> at the resort cancel, against {pct(f(ft_r, 'cancellation_rate'))} of first-time guests.</p></div>
</div>
<p class='take'><b>Recommendation:</b> win more direct and repeat bookings, tighten the terms on group blocks at the city hotel,
and plan for cancellations by how far ahead they happen.</p>""", """
Here is the short answer before the detail.

Most cancellations come from bookings made through travel agents and tour operators.
At the city hotel, 45% of those bookings are cancelled. Direct bookings cancel at about 18%.

Direct bookings are also worth more per night. At the resort, a direct booking earns about 118 per room night,
against about 95 for an agent booking.

And repeat guests hardly cancel at all. At the resort only 6% of repeat guests cancel, against 29% of first-time guests.

So my recommendation is to grow direct and repeat bookings, tighten the rules on group bookings at the city hotel,
and plan for cancellations using how far ahead they usually happen.
The rest of the slides show the evidence for each of these.
""")

steps = [
    ("1", "Profile", "Measured all 119,390 raw rows in Python and in Teradata before changing anything."),
    ("2", "Clean", "Twelve numbered decisions, each with a reason. 181 rows left out."),
    ("3", "Analyse", "Teradata SQL: QUALIFY, volatile tables, window frames for same month last year."),
    ("4", "Check", "36 checks against a separate Python answer key. All pass."),
    ("5", "Show", "Three Tableau dashboards. Every number checked again against the answer key."),
]
slide("Approach", "Every number was worked out twice, in two different tools", "<div class='steps'>" + "".join(
    f"<div class='step'><div class='num'>{n}</div><h3>{t}</h3><p>{escape(d)}</p></div>" for n, t, d in steps
) + "</div><p class='take'>Teradata Vantage on the free ClearScape sandbox &middot; Python (pandas) &middot; Tableau Desktop</p>", """
The work followed five steps.

First, I profiled the raw data. I measured all 119,390 rows, in Python and in Teradata,
before changing anything, so I knew what problems were there.

Second, I cleaned the data. I wrote down twelve numbered decisions, each with a reason.
In the end 181 rows were left out, for example bookings with no guests at all.

Third, I did the analysis in Teradata SQL. This used Teradata features like QUALIFY,
volatile tables, and window frames to compare a month with the same month last year.

Fourth, and this is the part I care most about, I built the same tables again in Python, separately,
and compared them. There are 36 checks, and all of them pass.

Fifth, I built three Tableau dashboards, and checked every number on them against the Python answer key too.
""")

kpi_rows = [
    ("Bookings", lambda x: f"{f(x, 'bookings'):,.0f}"),
    ("Cancellation rate", lambda x: pct(f(x, "cancellation_rate"))),
    ("Revenue per room night", lambda x: f"{f(x, 'revenue_per_room_night'):.0f}"),
    ("Room nights sold", lambda x: f"{f(x, 'room_nights_sold'):,.0f}"),
]
slide("Headline numbers", "The city hotel is twice the size, and cancels far more often", "<div class='kpis'>" + "".join(
    f"<div class='kpi'><h3>{t}</h3><div class='pair'><div><span class='who' style='color:{CITY}'>&#9632;</span> City Hotel<b>{fn(c)}</b></div>"
    f"<div><span class='who' style='color:{RESORT}'>&#9632;</span> Resort Hotel<b>{fn(r)}</b></div></div></div>"
    for t, fn in kpi_rows) + "</div><p class='take'>Revenue only counts stays that happened. The data has no room count, so RevPAR can't be worked out; "
    "revenue per room night is the closest honest measure.</p>", """
These are the headline numbers for each hotel.

The city hotel has about 79,000 bookings, almost twice the resort's 40,000.
But it cancels much more often: almost 42% of its bookings are cancelled, against about 28% at the resort.

The city hotel earns a little more per room night, about 107 against 97.
The resort has fewer bookings but longer stays, so the two hotels sell a similar number of room nights.

One note on the measure. Hotels usually use RevPAR, revenue per available room.
This data has no count of rooms, so I can't work that out honestly.
Revenue per room night sold is the closest measure the data supports, and it only counts stays that actually happened.
""")

chan_order = ["TA/TO", "Direct", "Corporate", "GDS"]
def chan_groups(field, scale=1.0):
    out = []
    for ch in chan_order:
        bars = [(h.split()[0], f(channel[(h, ch)], field) * scale, col)
                for h, col in (("City Hotel", CITY), ("Resort Hotel", RESORT)) if (h, ch) in channel]
        out.append((ch, bars))
    return out
ta_share_c = f(ta_c, "bookings") / f(c, "bookings")
ta_share_r = f(ta_r, "bookings") / f(r, "bookings")
slide("Finding 1", "Travel agents bring most bookings, and cancel the most", f"""
{legend()}
<div class='two'>
  <div><h3>Cancellation rate</h3>{hbars(chan_groups('cancellation_rate'), 0.5, lambda v: pct(v), width=680, label_w=170)}</div>
  <div><h3>Revenue per room night</h3>{hbars(chan_groups('revenue_per_room_night'), 140, lambda v: f'{v:.0f}', width=680, label_w=170)}</div>
</div>
<p class='take'>Agents and tour operators bring {ta_share_c * 100:.0f}% of City Hotel bookings and {ta_share_r * 100:.0f}% of Resort Hotel bookings.
GDS is the airline-style booking system; only the city hotel uses it.</p>""", """
This is the first finding. On the left is the cancellation rate by booking channel, and on the right is revenue per room night.

Travel agents and tour operators bring most of the bookings: 87% at the city hotel and 72% at the resort.
They also cancel the most: 45% at the city hotel and 31% at the resort.

Direct bookings cancel at only 17 to 18%. And they earn more per night:
116 against 107 at the city hotel, and 118 against 95 at the resort.

So a direct booking is both more likely to turn into a real stay, and worth more when it does.
Agents still matter because they bring the volume, but every booking moved from an agent to direct is worth more to the hotel.
""")

seg_order = ["Groups", "Offline TA/TO", "Online TA", "Aviation", "Corporate", "Direct", "Complementary"]
seg_bars = [(None, [(s, f(segment[("City Hotel", s)], "cancellation_rate"), CITY)]) for s in seg_order]
groups_c = segment[("City Hotel", "Groups")]
slide("Finding 2", "Group blocks at the city hotel cancel more than two times in three", f"""
<div class='two wide-left'>
  <div><h3>City Hotel cancellation rate by market segment</h3>{hbars(seg_bars, 0.8, pct, width=820, label_w=190, bar_h=40, gap=14, group_gap=0)}</div>
  <div class='aside'>
    <div class='big'>{f(groups_c, 'bookings'):,.0f}</div><p>group bookings at the city hotel, and {pct(f(groups_c, 'cancellation_rate'))} of them were cancelled.</p>
    <div class='big'>99.8%</div><p>of City Hotel bookings marked <b>Non Refund</b> were cancelled. Most are group blocks from tour operators,
    so I treat this as a question about how the data was recorded, not proof that deposits cause cancellations.</p>
  </div>
</div>""", """
The second finding is about groups.

At the city hotel there are almost 14,000 group bookings, and 69% of them were cancelled.
That is the highest cancellation rate of any segment, well above online travel agents at 38% and direct bookings at 17%.

There is a strange result in the data here too.
Bookings marked "Non Refund", where the guest paid a deposit they can't get back, were cancelled almost every time.
That doesn't make sense if you take it at face value.
When I looked closer, most of these are group blocks from tour operators.
So I'm treating it as a question about how the hotel recorded these bookings,
not as proof that asking for a deposit makes people cancel. That is something I would ask the hotel about before acting on it.
""")

bands = ["0-7 days", "8-30 days", "31-90 days", "Over 90 days"]
def tgroup(h, col):
    rs = [x for x in timing if x["hotel"] == h]
    return (h, col, [(b, f(x, "cancelled_bookings", "cancellations")) for b, x in zip(bands, rs)])
tc, tr = tgroup("City Hotel", CITY), tgroup("Resort Hotel", RESORT)
def share_early(g):
    vals = [v for _, v in g[2]]
    return (vals[2] + vals[3]) / sum(vals), vals[0] / sum(vals)
ec, lc = share_early(tc)
er, lr = share_early(tr)
slide("Finding 3", "Two in three cancellations come more than a month ahead, which leaves time to resell the room", f"""
<div class='two wide-left'>
  <div><h3>Cancelled bookings, by how long before arrival they were cancelled</h3>{vbars([tc, tr], 13000, lambda v: f'{v:,.0f}', width=880, height=480, bar_w=86)}</div>
  <div class='aside'>
    <div class='big'>{ec * 100:.0f}% <small>and</small> {er * 100:.0f}%</div><p>of cancellations at the city hotel and the resort came more than 30 days before arrival.</p>
    <div class='big'>{lc * 100:.0f}%</div><p>came in the last week, when a room is hardest to sell again.</p>
  </div>
</div>""", """
The third finding is about when cancellations happen.

This chart counts cancelled bookings by how long before arrival they were cancelled.
At both hotels, about two in three cancellations come more than 30 days before the guest was due to arrive.
The biggest group at the city hotel is more than 90 days ahead.

That is good news for the hotel. A room released three months ahead can usually be sold again.
The harder ones are the last-minute cancellations, in the last week before arrival.
Those are about 12% of cancellations at both hotels.

So the hotel shouldn't treat every cancellation the same.
Early cancellations are mainly a forecasting question: expect them and keep selling.
Last-week cancellations are the real cost, and that is where deposits or stricter rules would matter most.
""")

months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
mc = [f(x, "revenue_per_room_night") for x in monthly if x["hotel"] == "City Hotel"]
mr = [f(x, "revenue_per_room_night") for x in monthly if x["hotel"] == "Resort Hotel"]
assert len(mc) == len(mr) == 12, (len(mc), len(mr))
slide("Finding 4", "In 2016 a resort night in August was worth almost four times a night in January", f"""
<h3>Revenue per room night by arrival month, 2016 (the only full year in the data)</h3>
{lines([("Resort Hotel", RESORT, mr), ("City Hotel", CITY, mc)], months, 200, width=1300, height=470)}
<p class='take'>Resort: {max(mr):.0f} in August against {min(mr):.0f} in January. City: {max(mc):.0f} at its September peak against {min(mc):.0f} in January,
a much flatter year.</p>""", """
The fourth finding is about the season.

This chart shows revenue per room night for each month of 2016, which is the only full year in the data.

The resort is very seasonal. In August a night was worth about 177, and in January about 46.
That is almost four times as much in summer.

The city hotel is much flatter. Its best month was September at about 120, and its lowest January at about 77.

For the resort, this means summer nights are where most of the money is.
A cancellation in August costs far more than one in January,
so that is where the hotel should be strictest about cancellations, and where overbooking a little might pay off.
""")

def rgroup(h, col):
    return (h, col, [("First-time", f(repeat[(h, "First-time guest")], "cancellation_rate")),
                     ("Repeat", f(repeat[(h, "Repeat guest")], "cancellation_rate"))])
rc_c = repeat[("City Hotel", "Repeat guest")]
slide("Finding 5", "Repeat guests are few, but they cancel far less and book direct", f"""
<div class='two wide-left'>
  <div><h3>Cancellation rate, first-time against repeat guests</h3>{vbars([rgroup('City Hotel', CITY), rgroup('Resort Hotel', RESORT)], 0.5, pct, width=860, height=470, bar_w=130)}</div>
  <div class='aside'>
    <div class='big'>{f(rc_c, 'share_of_bookings') * 100:.1f}% <small>and</small> {f(rp_r, 'share_of_bookings') * 100:.1f}%</div><p>of bookings at the city hotel and the resort come from repeat guests.</p>
    <div class='big'>{f(rc_c, 'share_booked_direct_or_corporate') * 100:.0f}% <small>and</small> {f(rp_r, 'share_booked_direct_or_corporate') * 100:.0f}%</div><p>of repeat guests book direct or through a company, against
    {f(repeat[('City Hotel', 'First-time guest')], 'share_booked_direct_or_corporate') * 100:.0f}% and {f(repeat[('Resort Hotel', 'First-time guest')], 'share_booked_direct_or_corporate') * 100:.0f}% of first-time guests.</p>
  </div>
</div>""", """
The fifth finding is about repeat guests.

Repeat guests are a small group, only 2 to 4% of bookings.
But they behave very differently.
At the city hotel they cancel 22% of the time, against 42% for first-time guests.
At the resort it's 6% against 29%.

They also book differently. About two thirds of repeat guests book direct or through their company,
compared with only 11% of first-time guests at the city hotel.

This links back to the first finding. Direct bookings cancel less and earn more,
and repeat guests are the people most likely to book direct.
So a simple loyalty offer, for example a better rate for booking direct on your next stay, works on both problems at once.
""")

dc, drs = dups["City Hotel"], dups["Resort Hotel"]
def dgroup(h, col, d):
    return (h, col, [("With copies", f(d, "cancellation_rate_all_rows")), ("Without", f(d, "cancellation_rate_without_copies"))])
slide("Data check", "27% of the rows are exact copies, and they change the cancellation rate", f"""
<div class='two wide-left'>
  <div><h3>Cancellation rate with and without the identical rows</h3>{vbars([dgroup('City Hotel', CITY, dc), dgroup('Resort Hotel', RESORT, drs)], 0.5, pct, width=860, height=470, bar_w=130)}</div>
  <div class='aside'>
    <div class='big'>31,994</div><p>rows are identical to another row in every column.</p>
    <p>The data has no booking ID, so I can't tell a copy from two real, identical bookings, for example a tour operator booking ten rooms the same way.
    I kept them, flagged them, and added a switch to the dashboard so anyone can see both answers.</p>
  </div>
</div>""", """
This slide is about a data problem I found while profiling, and it matters.

About 27% of the rows, almost 32,000, are exact copies of another row in every column.
If you remove them, the city hotel's cancellation rate drops from almost 42% to 30%.
That's a big change to a headline number.

The problem is that the data has no booking ID.
So I can't tell whether a row is a mistake or a real booking that looks the same as another one,
for example a tour operator booking ten identical rooms.

I didn't want to quietly pick one answer. So I kept the rows, flagged them,
and added a switch to the Tableau dashboard that shows the numbers with or without them.
The main findings hold either way: agents and groups still cancel the most, and repeat guests the least.
""")

slide("Dashboard", "Three Tableau dashboards, every number checked against the answer key",
      "<img class='shot' src='../reports/screenshots/overview.png' alt='Tableau overview dashboard' />"
      "<p class='take'>Overview shown. The other two cover who cancels and how early, and the season and repeat guests. "
      "The packaged workbook is in <code>reports/hotel_cancellations_revenue.twbx</code>.</p>", """
This is the overview dashboard in Tableau.

Across the top are the headline numbers for each hotel. Below are the cancellation rate and the revenue per room night by booking channel.

There are two more dashboards.
One shows which market segments cancel and how early, with a heat map of cancellation rate by how far ahead people book and the deposit type.
The other shows the season by month and compares repeat guests with first-time guests.

The switch in the top right corner turns the identical rows on or off.
Every number on these dashboards was checked against the Python answer key before I called them done.
""")

recs = [
    ("Win more direct and repeat bookings", f"A better rate or a perk for booking direct, and for returning guests.",
     f"Direct bookings cancel {pct(f(dr_c, 'cancellation_rate'))} against {pct(f(ta_c, 'cancellation_rate'))} through agents at the city hotel, and earn more per night."),
    ("Tighten the terms on group blocks", "Earlier release dates for unsold group rooms at the city hotel, and a check on how Non Refund bookings are recorded.",
     f"City Hotel groups cancel {pct(f(groups_c, 'cancellation_rate'))} of the time."),
    ("Plan for cancellations by lead time and season", "Forecast early cancellations and keep selling; protect August at the resort most.",
     f"About two in three cancellations come over a month ahead; a resort night in August is worth almost four times January."),
]
slide("Recommendations", "Three changes, each tied to the evidence", "<div class='recs'>" + "".join(
    f"<div class='rec'><div class='num'>{i}</div><div><h3>{escape(t)}</h3><p>{escape(d)}</p><p class='ev'>Evidence: {escape(e)}</p></div></div>"
    for i, (t, d, e) in enumerate(recs, 1)) + "</div>"
    "<p class='take'>To measure it: the monthly cancellation rate by channel, and the share of bookings from repeat guests.</p>", """
To finish, here are three recommendations, each tied to the evidence.

One. Win more direct and repeat bookings. A better rate or a small perk for booking direct, and for guests who come back.
Direct bookings cancel much less and are worth more per night, and repeat guests are the ones most likely to book direct.

Two. Tighten the terms on group bookings at the city hotel. Groups cancel 69% of the time there.
Releasing unsold group rooms earlier would give the hotel more time to sell them.
And the hotel should check how it records Non Refund bookings, because that data doesn't look right.

Three. Plan for cancellations by lead time and season.
Most cancellations come more than a month ahead, so the hotel can forecast them and keep selling.
The last-week cancellations and the resort's summer months are where to be strictest.

To see whether this works, I would track the monthly cancellation rate by channel and the share of bookings from repeat guests.
""")

limits = [
    "No room count, so no RevPAR or occupancy rate.",
    "The money is in the hotels' own currency, which the source doesn't name (most likely euros).",
    "Only 2016 is a full year; 2015 and 2017 are part years.",
    "No booking ID, so identical rows can't be proven to be copies.",
]
features = ["QUALIFY with ROW_NUMBER and RANK", "Volatile tables (ON COMMIT PRESERVE ROWS)",
            "Window frames for same month last year", "CREATE TABLE AS with a primary index",
            "NULLIFZERO and FLOAT casts for safe rates", "COLLECT STATISTICS"]
slide("Limits and tools", "What this data can't tell us, and how it was built", f"""
<div class='two'>
  <div><h3>Limits</h3><ul>{''.join(f'<li>{escape(x)}</li>' for x in limits)}</ul></div>
  <div><h3>Teradata SQL used</h3><ul>{''.join(f'<li>{escape(x)}</li>' for x in features)}</ul></div>
</div>
<p class='take'>Data: Antonio, Almeida &amp; Nunes (2019), Hotel booking demand datasets, <i>Data in Brief</i> 22 (CC BY 4.0).</p>""", """
Last, the limits, because they matter for how far you can take these results.

There's no room count, so I can't work out RevPAR or occupancy.
The money is in the hotels' own currency, which the source doesn't name, though it's most likely euros.
Only 2016 is a full year.
And there's no booking ID, so the identical rows can't be proven to be copies.

On the right are the Teradata features I used.
The main ones are QUALIFY, to filter on a ranking without a subquery,
volatile tables to reuse monthly totals within a session,
and window frames to compare each month with the same month a year earlier.

The full SQL, the cleaning log, and the Python checks are in the GitHub repository.
""")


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
    data = json.dumps([{k: s[k] for k in ("n", "kicker", "title", "notes")} for s in SLIDES], ensure_ascii=False)
    html = (ROOT / "scripts" / "slides_template.html").read_text(encoding="utf-8").replace("/*SLIDES*/[]", data)
    (ROOT / "index.html").write_text(html, encoding="utf-8")
    print("Wrote index.html")


if __name__ == "__main__":
    render()
    write_index()
