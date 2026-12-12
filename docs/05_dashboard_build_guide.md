# Dashboard build guide: hotel cancellations and revenue (Tableau)

**The question.** For two hotels in Portugal, which booking channels cancel the most, which bring the most valuable nights, when in the year are nights worth the most, and how do repeat guests behave?

**The data.** 119,209 bookings, arrivals July 2015 to August 2017, analysed in Teradata SQL and checked against Python. Free and public (see `02_data_sources.md`).

**The tool.** Tableau Desktop Public Edition, free from https://www.tableau.com/products/public/download. It saves workbooks on your computer (File, Save As, `.twbx`). Do not publish to Tableau Public until you have decided to: anything published there can be seen by anyone.

Budget 4 to 5 hours. You build it yourself, so you can explain every click in an interview.

## Before you build

Phases 1 to 5 are done once `reports/validation_report.txt` says ALL CHECKS PASSED. Read these first, in this order:

1. `docs/01_project_brief.md`: the question and the definitions
2. `docs/04_data_cleaning_log.md`: what was found and what was done about it
3. `sql/04_analysis.sql`: the SQL behind every number (each query has a plain-English comment)
4. `reports/answer_key.txt`: the numbers your dashboard must match

## Five things to know about this data before you build

Each is a point an interviewer may probe.

1. **Revenue counts only stays that happened.** A cancelled booking earns nothing here. So revenue per room night describes nights actually sold, and you must never average the `adr` column across all rows to get it.
2. **Rates are built from totals.** Cancellation rate = cancelled bookings / bookings. Revenue per room night = total revenue / total room nights. Averaging a rate that was already worked out per row or per month gives a different, wrong answer.
3. **27% of rows are identical copies.** Most are group and tour-operator bookings. You will add a switch so a viewer can see the numbers with and without them (City Hotel cancellations: 41.8% with, 30.1% without).
4. **Non-refundable deposits cancel 99% of the time.** This is an oddity of the data, not proof that deposits cause cancellations. Show it with a note.
5. **There is no room count,** so no occupancy or RevPAR. Say "revenue per room night" and explain why in the notes.

## Step 1. Connect to the data (10 minutes)

1. Open Tableau, Connect, To a File, Text file, and choose `data/processed/tableau/tableau_fact_bookings.csv`.
2. On the Data Source page, check the types (the small icon above each column): `arrival_date`, `arrival_month_start` and `reservation_status_date` are Date; `adr` and `stay_revenue` are Number (decimal); IDs and counts are Number (whole). `country` and the room types are String.
3. Change `booking_id`, `arrival_year`, `arrival_month_num`, `is_canceled`, `is_repeated_guest`, `got_reserved_room` and `is_exact_copy` to Dimension if Tableau made them Measures you would not want summed by accident. (`is_canceled` you will still SUM inside calculations.)
4. Rename fields if you like (right-click, Rename). The formulas below use the CSV names.

## Step 2. Calculated fields (30 minutes)

Analysis, Create Calculated Field, one at a time.

```
Bookings
COUNT([booking_id])

Cancelled Bookings
SUM([is_canceled])

Cancellation Rate
SUM([is_canceled]) / COUNT([booking_id])

Room Nights Sold
SUM([room_nights_sold])

Revenue
SUM([stay_revenue])

Revenue per Room Night
SUM([stay_revenue]) / SUM([room_nights_sold])

Avg Lead Time
AVG([lead_time])

Guest Type
IF [is_repeated_guest] = 1 THEN "Repeat guest" ELSE "First-time guest" END
```

Format Cancellation Rate as a percentage with 1 decimal, and Revenue per Room Night as a number with 2 decimals.

**The duplicate switch.** Create a parameter: right-click in the Data pane, Create Parameter, name it `Include identical rows`, type Boolean, current value True, aliases "Yes" and "No". Right-click it, Show Parameter. Then a calculated field:

```
Row Filter
[Include identical rows] OR [is_exact_copy] = 0
```

Drag `Row Filter` to Filters on every sheet, keep True, and right-click it, Apply to Worksheets, All Using This Data Source.

**Check now.** Make a quick table: `hotel` on Rows, the measures above as text. With the switch on Yes it must match section 1 of `reports/answer_key.txt` (City Hotel 79,163 bookings, 41.8% cancelled, 106.98 per room night). With No, the cancellation rates must match section 9.

## Step 3. The sheets (2 hours)

Build each as its own worksheet. Put `hotel` on Color everywhere, with the same two colours on every sheet.

| Sheet | How to build it | Check against answer key |
|---|---|---|
| KPI cards | One sheet per number (Bookings, Cancellation Rate, Room Nights Sold, Revenue, Revenue per Room Night), measure on Text, `hotel` on Columns | Section 1 |
| Cancel rate by channel | `distribution_channel` on Rows, Cancellation Rate on Columns, `hotel` on Color, side by side. Sort descending. Add Bookings to Label so tiny channels (GDS, Undefined) are seen as tiny. | Section 2 |
| Value by channel | Same layout with Revenue per Room Night | Section 2 |
| Channel trade-off | Scatter: Cancellation Rate on Columns, Revenue per Room Night on Rows, `market_segment` on Detail and Label, `hotel` on Color, Bookings on Size. The best segments sit top left: they pay more and cancel less. | Section 3 |
| Lead time and deposit | Heat map: `lead_time_band` on Columns (sort by `lead_time_band_order`: right-click, Sort, Field, `lead_time_band_order`, Minimum), `deposit_type` on Rows, Cancellation Rate on Color and Label. Filter `hotel` with a dropdown. | Section 4 |
| When people cancel | Filter `reservation_status` to Canceled only. Create a field `Cancel Window` (below), put it on Columns, Bookings on Rows. | Section 5 |
| Monthly revenue per room night | `arrival_month_start` on Columns as a continuous Month (right-click, Month with year, green pill), Revenue per Room Night on Rows, `hotel` on Color. Lines. | Section 6 (2016 peak and low) |
| Monthly cancellations | Same, with Cancellation Rate | |
| Repeat guests | `Guest Type` and `hotel` on Rows; Measure Names on Columns; Measure Values as text: share of bookings, Cancellation Rate, Avg Lead Time, Revenue per Room Night | Section 7 |
| Top countries | `country` on Rows, Revenue on Columns, `hotel` as a filter, Top 3 by Revenue (on the country filter, Top tab, By field, Top 3, Revenue) | Section 8 |

```
Cancel Window
IF [days_cancelled_before_arrival] <= 7 THEN "0-7 days before"
ELSEIF [days_cancelled_before_arrival] <= 30 THEN "8-30 days before"
ELSEIF [days_cancelled_before_arrival] <= 90 THEN "31-90 days before"
ELSE "More than 90 days before" END
```

Share of bookings in the repeat guest table: add Bookings, then right-click it, Quick Table Calculation, Percent of Total, and Compute Using `Guest Type`.

## Step 4. Three dashboards (1 hour)

Size: Fixed, 1366 x 768 (fits a laptop and a Tableau Public page).

1. **Overview.** Title with the question. KPI cards across the top. Cancel rate by channel and Value by channel underneath. The duplicate switch top right. A text box: "Revenue counts only stays that happened. No room count is available, so RevPAR cannot be shown."
2. **Cancellations.** Channel trade-off scatter, Lead time and deposit heat map, When people cancel. A note under the heat map: "Non Refund bookings cancel 99% of the time in this data. Most are group blocks from tour operators. Treat it as a data question, not a cause."
3. **Season and guests.** The two monthly lines, the Repeat guests table and Top countries. Add a dashboard action (Dashboard, Actions, Add Action, Filter) so clicking a hotel on one chart filters the others.

On every dashboard, a footer: *Data: Antonio, Almeida & Nunes (2019), Hotel booking demand datasets, Data in Brief 22. Analysis in Teradata SQL, validated in Python.*

## Step 5. Check and save (30 minutes)

1. Go through `reports/answer_key.txt` section by section and tick off each number on the dashboards. Fix any that differ before going on. A difference almost always means a filter or an averaged rate.
2. Flip the duplicate switch and check section 9.
3. File, Save As, `reports/hotel_cancellations_revenue.twbx`. The `.twbx` packs the data in with the workbook.
4. Take one screenshot of each dashboard into `reports/screenshots/`.

## What to say in an interview

- "I loaded 119,000 bookings into Teradata and did the cleaning and analysis in SQL, with QUALIFY to pick top-ranked rows and a volatile table for monthly totals."
- "Before building anything I rebuilt every number in Python and compared them, 36 checks in all."
- "27% of rows were exact copies with no booking ID to tell why. I kept them, flagged them, and gave the dashboard a switch, because City Hotel's cancellation rate moves from 42% to 30% depending on that choice. That's a question for the data owner, not something to hide."
