-- 04_analysis.sql
-- Answers the business questions in docs/01_project_brief.md.
-- Every query reads hotel_bookings_clean and keeps only rows with in_analysis = 1.
-- Each "@export" result is saved as a CSV, checked against the Python answer key,
-- and loaded into Tableau.
--
-- Definitions (same as the brief):
--   Cancellation rate        cancelled bookings / all bookings. No-shows count as cancelled.
--   Room nights sold         nights on bookings that checked out
--   Revenue                  ADR x nights, on bookings that checked out
--   Revenue per room night   revenue / room nights sold. This is the hotel's
--                            average nightly price actually earned, weighted by
--                            how many nights were sold at each price.
--
-- Rates are calculated with CAST(... AS FLOAT). Teradata divides one whole number
-- by another as whole numbers (7 / 10 = 0), so a rate built from two counts
-- would come out as 0 without the cast. NULLIFZERO turns a zero divisor into a
-- missing value instead of an error.


-- =============================================================================
-- Q1. The headline numbers for each hotel
-- =============================================================================

-- @export: q1_hotel_overview
SELECT hotel,
       COUNT(*)                                                         AS bookings,
       SUM(is_canceled)                                                 AS cancelled_bookings,
       SUM(CASE WHEN reservation_status = 'No-Show' THEN 1 ELSE 0 END)  AS no_shows,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate,
       SUM(room_nights_sold)                                            AS room_nights_sold,
       SUM(stay_revenue)                                                AS revenue,
       CAST(SUM(stay_revenue) / NULLIFZERO(SUM(room_nights_sold)) AS DECIMAL(10,2)) AS revenue_per_room_night,
       CAST(AVG(CAST(lead_time AS FLOAT)) AS DECIMAL(9,1))              AS avg_lead_time_days,
       CAST(CAST(SUM(room_nights_sold) AS FLOAT)
            / NULLIFZERO(SUM(CASE WHEN reservation_status = 'Check-Out' THEN 1 ELSE 0 END)) AS DECIMAL(9,2)) AS avg_nights_per_stay
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1
ORDER BY 1;


-- =============================================================================
-- Q2. Cancellation rate by booking channel
-- distribution_channel is how the booking reached the hotel (travel agent,
-- direct, corporate, GDS). market_segment is a finer split (online travel
-- agent vs offline agent, groups, and so on).
-- =============================================================================

-- @export: q2_cancel_by_channel
SELECT hotel,
       distribution_channel,
       COUNT(*)                                                         AS bookings,
       SUM(is_canceled)                                                 AS cancelled_bookings,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate,
       SUM(room_nights_sold)                                            AS room_nights_sold,
       SUM(stay_revenue)                                                AS revenue,
       CAST(SUM(stay_revenue) / NULLIFZERO(SUM(room_nights_sold)) AS DECIMAL(10,2)) AS revenue_per_room_night
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2
ORDER BY 1, 3 DESC;

-- @export: q2_cancel_by_segment
SELECT hotel,
       market_segment,
       COUNT(*)                                                         AS bookings,
       SUM(is_canceled)                                                 AS cancelled_bookings,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate,
       SUM(room_nights_sold)                                            AS room_nights_sold,
       SUM(stay_revenue)                                                AS revenue,
       CAST(SUM(stay_revenue) / NULLIFZERO(SUM(room_nights_sold)) AS DECIMAL(10,2)) AS revenue_per_room_night
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2
ORDER BY 1, 3 DESC;

-- @export: q2_cancel_by_lead_time_and_deposit
-- How far ahead people book, and whether they paid a deposit, against how often they cancel.
SELECT hotel,
       lead_time_band,
       lead_time_band_order,
       deposit_type,
       COUNT(*)                                                         AS bookings,
       SUM(is_canceled)                                                 AS cancelled_bookings,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2, 3, 4
ORDER BY 1, 3, 4;

-- @export: q2_cancel_timing
-- For bookings that were cancelled (not no-shows): how long before arrival.
SELECT hotel,
       CASE WHEN days_cancelled_before_arrival <= 7   THEN '0-7 days before'
            WHEN days_cancelled_before_arrival <= 30  THEN '8-30 days before'
            WHEN days_cancelled_before_arrival <= 90  THEN '31-90 days before'
            ELSE 'More than 90 days before' END                         AS cancel_window,
       CASE WHEN days_cancelled_before_arrival <= 7   THEN 1
            WHEN days_cancelled_before_arrival <= 30  THEN 2
            WHEN days_cancelled_before_arrival <= 90  THEN 3
            ELSE 4 END                                                  AS cancel_window_order,
       COUNT(*)                                                         AS cancellations,
       SUM(total_nights)                                                AS nights_released
FROM hotel_bookings_clean
WHERE in_analysis = 1
  AND reservation_status = 'Canceled'
GROUP BY 1, 2, 3
ORDER BY 1, 3;


-- =============================================================================
-- Q3. Revenue per room night by month
-- A VOLATILE table is a scratch table that lives only for this session and is
-- dropped automatically when the session ends. It holds the monthly totals so
-- the next queries can reuse them without re-reading 119,000 rows.
-- ON COMMIT PRESERVE ROWS keeps the rows after each statement finishes;
-- without it Teradata would empty the table straight away.
-- =============================================================================

CREATE VOLATILE TABLE vt_monthly AS (
    SELECT hotel,
           arrival_month_start,
           arrival_year,
           arrival_month_num,
           COUNT(*)                AS bookings,
           SUM(is_canceled)        AS cancelled_bookings,
           SUM(room_nights_sold)   AS room_nights_sold,
           SUM(stay_revenue)       AS revenue
    FROM hotel_bookings_clean
    WHERE in_analysis = 1
    GROUP BY 1, 2, 3, 4
) WITH DATA
PRIMARY INDEX (hotel, arrival_month_start)
ON COMMIT PRESERVE ROWS;

-- @export: q3_monthly
-- Each month with the same month a year earlier beside it.
-- ROWS BETWEEN 12 PRECEDING AND 12 PRECEDING reaches back exactly 12 rows,
-- which is the same month last year because every month from July 2015 to
-- August 2017 is present for both hotels (checked in 04_validate_results.py).
SELECT hotel,
       arrival_month_start,
       arrival_year,
       arrival_month_num,
       bookings,
       cancelled_bookings,
       CAST(CAST(cancelled_bookings AS FLOAT) / bookings AS DECIMAL(9,4))         AS cancellation_rate,
       room_nights_sold,
       revenue,
       CAST(revenue / NULLIFZERO(room_nights_sold) AS DECIMAL(10,2))             AS revenue_per_room_night,
       CAST(MIN(revenue / NULLIFZERO(room_nights_sold)) OVER (
                PARTITION BY hotel ORDER BY arrival_month_start
                ROWS BETWEEN 12 PRECEDING AND 12 PRECEDING) AS DECIMAL(10,2))   AS rprn_same_month_last_year
FROM vt_monthly
ORDER BY 1, 2;

-- @export: q3_peak_month_per_year
-- The month with the highest revenue per room night, for each hotel in each
-- full year. QUALIFY keeps only the row ranked 1, with no subquery needed.
SELECT hotel,
       arrival_year,
       arrival_month_num                                                AS peak_month_num,
       CAST(revenue / NULLIFZERO(room_nights_sold) AS DECIMAL(10,2))    AS peak_revenue_per_room_night,
       room_nights_sold
FROM vt_monthly
WHERE arrival_year = 2016
QUALIFY RANK() OVER (PARTITION BY hotel, arrival_year
                     ORDER BY revenue / NULLIFZERO(room_nights_sold) DESC) = 1
ORDER BY 1, 2;

-- @export: q3_low_month_per_year
SELECT hotel,
       arrival_year,
       arrival_month_num                                                AS low_month_num,
       CAST(revenue / NULLIFZERO(room_nights_sold) AS DECIMAL(10,2))    AS low_revenue_per_room_night,
       room_nights_sold
FROM vt_monthly
WHERE arrival_year = 2016
QUALIFY RANK() OVER (PARTITION BY hotel, arrival_year
                     ORDER BY revenue / NULLIFZERO(room_nights_sold) ASC) = 1
ORDER BY 1, 2;


-- =============================================================================
-- Q4. Repeat guests against first-time guests
-- The data has no guest ID, so a guest cannot be followed from one booking to
-- the next. is_repeated_guest says whether the booker had stayed before.
-- =============================================================================

-- @export: q4_repeat_guests
SELECT hotel,
       CASE WHEN is_repeated_guest = 1 THEN 'Repeat guest' ELSE 'First-time guest' END AS guest_type,
       COUNT(*)                                                         AS bookings,
       CAST(CAST(COUNT(*) AS FLOAT)
            / SUM(COUNT(*)) OVER (PARTITION BY hotel) AS DECIMAL(9,4))  AS share_of_bookings,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate,
       CAST(AVG(CAST(lead_time AS FLOAT)) AS DECIMAL(9,1))              AS avg_lead_time_days,
       CAST(CAST(SUM(room_nights_sold) AS FLOAT)
            / NULLIFZERO(SUM(CASE WHEN reservation_status = 'Check-Out' THEN 1 ELSE 0 END)) AS DECIMAL(9,2)) AS avg_nights_per_stay,
       CAST(SUM(stay_revenue) / NULLIFZERO(SUM(room_nights_sold)) AS DECIMAL(10,2)) AS revenue_per_room_night,
       CAST(AVG(CAST(special_requests AS FLOAT)) AS DECIMAL(9,2))       AS avg_special_requests,
       CAST(CAST(SUM(CASE WHEN distribution_channel IN ('Direct', 'Corporate') THEN 1 ELSE 0 END) AS FLOAT)
            / COUNT(*) AS DECIMAL(9,4))                                 AS share_booked_direct_or_corporate,
       SUM(stay_revenue)                                                AS revenue
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2
ORDER BY 1, 2;

-- @export: q4_cancel_by_past_cancellations
-- Does a guest who cancelled before cancel again?
SELECT hotel,
       CASE WHEN previous_cancellations = 0 THEN '0'
            WHEN previous_cancellations = 1 THEN '1'
            ELSE '2 or more' END                                        AS previous_cancellations_group,
       COUNT(*)                                                         AS bookings,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2
ORDER BY 1, 2;


-- =============================================================================
-- Q5. Where the revenue comes from: the top 3 guest countries per hotel
-- =============================================================================

-- @export: q5_top_countries
SELECT hotel,
       COALESCE(country, 'Unknown')                                     AS country,
       COUNT(*)                                                         AS bookings,
       SUM(stay_revenue)                                                AS revenue,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4)) AS cancellation_rate,
       RANK() OVER (PARTITION BY hotel ORDER BY SUM(stay_revenue) DESC) AS revenue_rank
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1, 2
QUALIFY RANK() OVER (PARTITION BY hotel ORDER BY SUM(stay_revenue) DESC) <= 3
ORDER BY 1, 6;


-- =============================================================================
-- Q6. How much do the 31,994 identical rows change the answer?
-- =============================================================================

-- @export: q6_duplicate_sensitivity
SELECT hotel,
       COUNT(*)                                                                        AS bookings_all_rows,
       SUM(CASE WHEN is_exact_copy = 0 THEN 1 ELSE 0 END)                              AS bookings_without_copies,
       CAST(CAST(SUM(is_canceled) AS FLOAT) / COUNT(*) AS DECIMAL(9,4))                AS cancellation_rate_all_rows,
       CAST(CAST(SUM(CASE WHEN is_exact_copy = 0 THEN is_canceled ELSE 0 END) AS FLOAT)
            / SUM(CASE WHEN is_exact_copy = 0 THEN 1 ELSE 0 END) AS DECIMAL(9,4))      AS cancellation_rate_without_copies,
       CAST(SUM(stay_revenue) / NULLIFZERO(SUM(room_nights_sold)) AS DECIMAL(10,2))    AS rprn_all_rows,
       CAST(SUM(CASE WHEN is_exact_copy = 0 THEN stay_revenue ELSE 0 END)
            / NULLIFZERO(SUM(CASE WHEN is_exact_copy = 0 THEN room_nights_sold ELSE 0 END)) AS DECIMAL(10,2)) AS rprn_without_copies
FROM hotel_bookings_clean
WHERE in_analysis = 1
GROUP BY 1
ORDER BY 1;

DROP TABLE vt_monthly;
