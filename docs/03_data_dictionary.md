# Data dictionary

## Tables in Teradata

| Table | Kind | Rows | Built by | What it holds |
|---|---|---|---|---|
| `hotel_bookings_raw` | Permanent, MULTISET, no primary index | 119,390 | `sql/01_create_raw_table.sql` + loader | The CSV exactly as downloaded, every column as text, plus `source_row` |
| `hotel_bookings_clean` | Permanent, primary index on `booking_id` | 119,390 | `sql/03_clean.sql` | Typed columns, business columns and flags. Rows to leave out are flagged, not deleted. |
| `vt_monthly` | Volatile (lives only during the session) | 52 | `sql/04_analysis.sql` | Totals per hotel per arrival month, reused by three queries |

**Teradata words used here.** A *MULTISET* table can hold identical rows (a SET table would quietly drop them). The *primary index* decides how Teradata spreads rows across its parallel workers. A *volatile* table is a scratch table that disappears when you log off.

## `tableau/tableau_fact_bookings.csv`: the table Tableau loads

One row per booking in the analysis: 119,209 rows (all 119,390 less 181 left out, see the cleaning log).

| Column | Type | Meaning |
|---|---|---|
| booking_id | Whole number | Row number in the source CSV. Unique. |
| hotel | Text | City Hotel or Resort Hotel |
| arrival_date | Date | Planned arrival date |
| arrival_month_start | Date | First day of the arrival month. Use this for monthly charts. |
| arrival_year, arrival_month_num | Whole number | Parts of the arrival date |
| is_canceled | 0 or 1 | 1 if the guest cancelled or did not show up |
| reservation_status | Text | Check-Out (stayed), Canceled, or No-Show |
| reservation_status_date | Date | Date of the last status change: check-out date, or the day it was cancelled |
| days_cancelled_before_arrival | Whole number | For cancelled bookings only: days between cancelling and the planned arrival. Blank for others. |
| lead_time | Whole number | Days between booking and arrival |
| lead_time_band, lead_time_band_order | Text, whole number | Lead time grouped: 0-7 days up to Over 1 year. Sort the band by the order column. |
| distribution_channel | Text | How the booking reached the hotel. TA/TO = travel agent or tour operator. GDS = global distribution system, the booking network airlines and agents use. |
| market_segment | Text | Finer split: Online TA, Offline TA/TO, Groups, Direct, Corporate, Complementary (free rooms), Aviation (airline crews) |
| deposit_type | Text | No Deposit, Non Refund (paid in full, no refund), Refundable |
| customer_type | Text | Transient (individual), Transient-Party, Contract, Group |
| is_repeated_guest | 0 or 1 | 1 if the booker had stayed before |
| previous_cancellations | Whole number | Bookings this customer cancelled before |
| previous_bookings_not_canceled | Whole number | Bookings this customer kept before |
| country | Text | Guest's country, as a 3-letter ISO code (PRT = Portugal). Blank if unknown. |
| meal | Text | BB (bed and breakfast), HB (half board), FB (full board), SC (no meal) |
| reserved_room_type, assigned_room_type | Text | Room type letters. The hotels' room types are hidden in the source. |
| got_reserved_room | 0 or 1 | 1 if the room given matches the room booked |
| booking_changes | Whole number | Changes made to the booking before arrival or cancellation |
| special_requests | Whole number | Number of special requests (for example a high floor) |
| car_parking_spaces | Whole number | Parking spaces asked for |
| adults, children, babies, total_guests | Whole number | Guests on the booking |
| weekend_nights, week_nights, total_nights | Whole number | Nights booked. Weekend = Saturday and Sunday nights. |
| adr | Decimal | Average daily rate: average price per night on the booking |
| room_nights_sold | Whole number | Nights stayed. Equals total_nights when the guest checked out, otherwise 0. |
| stay_revenue | Decimal | ADR x nights when the guest checked out, otherwise 0 |
| is_exact_copy | 0 or 1 | 1 if this row is identical to an earlier row in all 32 source columns |

## `tableau/tableau_excluded_rows.csv`

The rows left out, with the reason. For the data notes on the dashboard.

## `teradata_results/*.csv`

One file per `@export` query in `sql/02_profile_raw.sql` and `sql/04_analysis.sql`. The column names say what each holds, and each query has a comment above it in the SQL. The matching Python answers are in `data/processed/answer_key/`, with the same file names and columns.

| File | Question |
|---|---|
| profile_* | What the raw table looks like before cleaning |
| q1_hotel_overview | Headline numbers per hotel |
| q2_cancel_by_channel, q2_cancel_by_segment | Cancellations and value by channel |
| q2_cancel_by_lead_time_and_deposit | Cancellation rate by lead time band and deposit type |
| q2_cancel_timing | How long before arrival cancellations happen |
| q3_monthly | Every month, with the same month a year earlier |
| q3_peak_month_per_year, q3_low_month_per_year | Best and worst month of 2016 |
| q4_repeat_guests, q4_cancel_by_past_cancellations | Repeat guests against first-time guests |
| q5_top_countries | Top 3 guest countries by revenue per hotel |
| q6_duplicate_sensitivity | Answers with and without the identical rows |
