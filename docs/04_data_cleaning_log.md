# Data cleaning log

Every change between the raw file and the clean table is listed here, with what the profile showed, what was decided and why. The raw file and the raw Teradata table are never edited. The evidence is in `reports/raw_data_profile.txt` (Python) and the `profile_*` results from `sql/02_profile_raw.sql` (Teradata). Each rule in `sql/03_clean.sql` carries its decision number.

## What the profile found

| Check | Result |
|---|---|
| Rows and columns | 119,390 rows, 32 columns. Resort 40,060, City 79,330, the same as the source paper. |
| Empty cells | None. Missing values are written as the text "NULL" or "NA". |
| Missing values | company 94.3%, agent 13.7%, country 488 rows (0.4%), children 4 rows |
| Exact duplicate rows | 31,994 rows (26.8%) are identical to an earlier row in every column |
| Bookings with zero guests | 180 |
| Bookings with zero nights | 715 |
| Negative ADR | 1 row (-6.38, a completed stay) |
| ADR above 1,000 | 1 row (5,400, a cancelled booking) |
| ADR of zero on a completed stay | 1,066 rows, mostly the Complementary (free room) segment |
| is_canceled against reservation_status | Agree on every row. No-shows count as cancelled. |
| "Undefined" categories | market segment 2 rows, distribution channel 5 rows, meal 1,169 rows |
| Dates covered | Arrivals July 2015 to August 2017, all 26 months present for both hotels |
| Non Refund deposits | 99% of them are cancelled (see "Considered and left alone") |

## Decisions

| # | Issue | Decision | Rows affected | Why |
|---|---|---|---|---|
| C1 | Missing values are written as the text "NULL" | Turn them into real missing values (NULLIF) in country, agent and company | 488 / 16,340 / 112,593 | So a count of countries does not include a country called "NULL", and Tableau shows them as blank |
| C2 | The arrival date is split over three columns, with the month as a word | Build one real date, plus the first day of its month | All | Tableau and SQL date functions need a real date. Building it with Teradata's number-to-date rule avoids errors from gluing text together. |
| C3 | 4 rows have "NA" for children | Count as 0 children and flag the rows | 4 | The other guests on those rows are adults. 4 rows cannot move any result. |
| C4 | 180 bookings have no guests at all | Keep in the table, flag, leave out of every result | 180 | A booking for nobody is not a real stay. It is most likely a test or a data-entry error. |
| C5 | 715 bookings have zero nights | Keep | 715 | Likely same-day use of a room. They count as bookings for the cancellation rate, and add 0 nights and 0 revenue on their own. |
| C6 | One completed stay has a negative ADR (-6.38) | Keep in the table, flag, leave out of every result | 1 | A price cannot be negative. Probably a refund entered as a rate. |
| C7 | One cancelled booking has an ADR of 5,400 | Keep | 1 | It is cancelled, so it earns no revenue and cannot move any revenue number. It would only matter for an average of booked prices, which the dashboard does not show. |
| C8 | 31,994 rows are exact copies of another row | Keep them, flag them (`is_exact_copy`), and report every main answer with and without them | 31,994 | There is no booking ID, so the file cannot tell a double entry from several identical rooms booked together. Most copies are Groups and Offline travel agent bookings, which is what block bookings look like. Dropping them would assume they are errors. The flag lets a reader see the difference: City Hotel cancellations are 41.8% with them and 30.1% without (see q6). |
| C9 | "Undefined" market segment and channel | Keep as their own category | 5 | Too few to matter. Merging them into another category would be a guess. |
| C10 | "Undefined" meal | Treat as SC (no meal) | 1,169 | The source paper says Undefined and SC both mean no meal package |
| C11 | ADR is a price per night, not the money earned | Revenue = ADR x nights, only when the guest checked out. Room nights sold likewise. | All | Cancelled bookings and no-shows earn nothing in this data. The file holds no cancellation fees. |
| C12 | 2015 and 2017 are partial years | Use 2016 alone for "best and worst month" questions. Compare months with the same month a year earlier, never one year's total with another's. | All | A total for July to December 2015 cannot be compared with a full 2016. |

## Considered and left alone

| Item | Why it was left |
|---|---|
| Non Refund deposits are cancelled 99% of the time | This is the opposite of what a non-refundable deposit should do. It is a known oddity of this dataset, and most of these rows are group copies from travel agents (C8). The likely story is that blocks of rooms were held for tour operators and released unpaid, but the data cannot prove it. The dashboard shows the number with a note and does not claim that deposits cause cancellations. |
| City Hotel guests with exactly 1 previous cancellation cancel 96% of the time, while those with 2 or more cancel 23% | The same group copies drive this. It is shown on the dashboard with the same caution. |
| Filling the missing agent and company IDs | They are IDs, not measures, and the analysis does not use them. Missing usually means "no agent" or "not a company booking". |
| Capping high lead times (up to 737 days) | Long lead times are plausible for groups and events, and banding (Over 1 year) already keeps them from distorting charts. |
| Removing zero-ADR completed stays | They are mostly free rooms (Complementary). They are real nights with no room revenue, and leaving them in is the honest way to show it. |

## After cleaning

`scripts/04_validate_results.py` runs 36 checks: Teradata's raw table reconciles to the CSV, every Teradata result matches the separate Python answer key row for row, and the Tableau table's totals and rules hold on every row. Results are in `reports/validation_report.txt`.
