# Project brief

## Background

A revenue manager runs two hotels in Portugal: a resort on the coast and a hotel in the city. Too many guests book and then cancel, which leaves rooms empty that could have been sold to someone else. The manager wants to know which booking channels cause the most cancellations, which channels bring the most valuable nights, how prices move through the year, and how repeat guests behave.

The booking history sits in a data warehouse, so the analysis is done in SQL on Teradata. Teradata is a large database system that many big companies (casinos, airlines, retailers) use to store years of transactions. The results then go into a Tableau dashboard that the manager can read without writing any SQL.

## Audience

A hotel revenue manager and a guest marketing (CRM) team. They know hotels well. They do not know this data file. They need clear numbers they can repeat in a meeting and an honest note on anything in the data that could mislead them.

## Questions the dashboard must answer

1. How many bookings cancel, and does that differ by hotel?
2. Which booking channels cancel the most, and which bring the most revenue per room night?
3. How early do people cancel, and how do lead time (days booked ahead) and deposit type relate to cancelling?
4. Which months earn the most and least per room night?
5. Do repeat guests behave differently from first-time guests?

## Scope

| In scope | Out of scope |
|---|---|
| All 119,390 bookings, arrivals July 2015 to August 2017 | Any period outside the file |
| Cancellations, room nights, revenue, lead time, channel, deposit, guest history | Costs, profit, staff, room capacity (not in the data) |
| Two hotels, compared side by side | Other hotels or the wider market |
| SQL analysis in Teradata, checked against Python | A prediction model (a possible next phase) |

## Definitions agreed before building

| Term | Plain meaning | Exact rule |
|---|---|---|
| Booking | One row in the file | Rows with at least one guest and a price of zero or more (see the cleaning log) |
| Cancelled | The guest did not stay | Status is Canceled or No-Show. A no-show is a booking where the guest never arrived and never cancelled. |
| Cancellation rate | Share of bookings that did not turn into a stay | Cancelled bookings / all bookings |
| ADR | Average daily rate: the average price of one night on a booking | Taken from the file |
| Room nights sold | Nights actually stayed | Weekend nights + week nights, on bookings that checked out |
| Revenue | Room money actually earned | ADR x nights, on bookings that checked out |
| Revenue per room night | The average price earned per night sold | Revenue / room nights sold. Calculated from totals, never by averaging rows. |
| Lead time | How far ahead the booking was made | Days from booking to arrival date |
| Repeat guest | The booker had stayed at the hotel before | The file's is_repeated_guest flag |

**Why not RevPAR?** RevPAR (revenue per available room) is the hotel industry's main measure. It needs the number of rooms each hotel has, and the file does not give it. Revenue per room night is the closest honest measure.

## Success criteria

- Every number the SQL produces matches a second calculation done separately in Python (`reports/validation_report.txt`).
- Every number on the dashboard matches `reports/answer_key.txt`.
- The manager can answer each of the five questions in under a minute from the dashboard.
- Every problem found in the data is written down with the decision taken.

## Deliverables

SQL scripts for Teradata, CSV results, a Tableau dashboard with three views, this folder with reproducible steps, and a short summary of findings.

## Risks and assumptions

- The data is real but anonymous. The hotels are not named, and guests cannot be identified.
- The currency of ADR is not stated in the source. The hotels are in Portugal, so the numbers are most likely euros. Values are shown without a currency sign.
- There is no booking ID, and 27% of rows are exact copies of another row. They may be several identical rooms booked together, or a double entry. The analysis keeps them and shows how much they change each answer (cleaning decision C8).
- 2015 and 2017 are partial years. Only 2016 is used for "best and worst month" questions.
