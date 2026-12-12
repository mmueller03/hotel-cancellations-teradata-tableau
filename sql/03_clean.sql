-- 03_clean.sql
-- Builds hotel_bookings_clean from hotel_bookings_raw. The raw table is never
-- changed. Every rule below carries its decision number from
-- docs/04_data_cleaning_log.md, so a reader can trace any column back to a reason.
--
-- How it is built: the inner query turns text into numbers and dates and marks
-- exact copies. The outer query adds the business columns (nights, revenue,
-- lead time bands) and the flags that decide whether a row is used.
--
-- Teradata notes:
--   CREATE TABLE ... AS (...) WITH DATA  copies the result of a query into a new
--       permanent table in one step ("CTAS").
--   PRIMARY INDEX (booking_id)  tells Teradata which column to hash on when it
--       spreads rows across its workers. A unique ID spreads them evenly.
--   CAST(n AS DATE) on a number like 1150701  is a Teradata shortcut: dates are
--       stored as (year - 1900) * 10000 + month * 100 + day, so 1150701 is
--       2015-07-01. It avoids gluing text together to make a date.

DROP TABLE hotel_bookings_clean;

CREATE TABLE hotel_bookings_clean AS (
SELECT
    b.booking_id,
    b.hotel,
    b.is_canceled,
    b.reservation_status,
    b.lead_time,

    -- C2: one real arrival date from the year, month name and day columns
    CAST((b.arrival_year - 1900) * 10000 + b.arrival_month_num * 100 + b.arrival_day AS DATE) AS arrival_date,
    CAST((b.arrival_year - 1900) * 10000 + b.arrival_month_num * 100 + 1 AS DATE)             AS arrival_month_start,
    b.arrival_year,
    b.arrival_month_num,
    b.arrival_week_number,

    b.weekend_nights,
    b.week_nights,
    b.weekend_nights + b.week_nights AS total_nights,
    b.adults,
    b.children,
    b.babies,
    b.adults + b.children + b.babies AS total_guests,

    b.meal,
    b.country,
    b.market_segment,
    b.distribution_channel,
    b.is_repeated_guest,
    b.previous_cancellations,
    b.previous_bookings_not_canceled,
    b.reserved_room_type,
    b.assigned_room_type,
    CASE WHEN b.reserved_room_type = b.assigned_room_type THEN 1 ELSE 0 END AS got_reserved_room,
    b.booking_changes,
    b.deposit_type,
    b.agent,
    b.company,
    b.days_in_waiting_list,
    b.customer_type,
    b.adr,
    b.car_parking_spaces,
    b.special_requests,
    b.reservation_status_date,

    -- C11: revenue and room nights count only stays that happened (Check-Out).
    -- A cancelled booking or a no-show earns nothing in this data.
    CASE WHEN b.reservation_status = 'Check-Out'
         THEN b.weekend_nights + b.week_nights ELSE 0 END                              AS room_nights_sold,
    CAST(CASE WHEN b.reservation_status = 'Check-Out'
              THEN b.adr * (b.weekend_nights + b.week_nights) ELSE 0 END AS DECIMAL(12,2)) AS stay_revenue,

    -- How long before arrival a cancelled booking was cancelled (days)
    CASE WHEN b.reservation_status = 'Canceled'
         THEN CAST((b.arrival_year - 1900) * 10000 + b.arrival_month_num * 100 + b.arrival_day AS DATE)
              - b.reservation_status_date END                                           AS days_cancelled_before_arrival,

    CASE WHEN b.lead_time <= 7   THEN '0-7 days'
         WHEN b.lead_time <= 30  THEN '8-30 days'
         WHEN b.lead_time <= 90  THEN '31-90 days'
         WHEN b.lead_time <= 180 THEN '91-180 days'
         WHEN b.lead_time <= 365 THEN '181-365 days'
         ELSE 'Over 1 year' END                                                         AS lead_time_band,
    CASE WHEN b.lead_time <= 7   THEN 1
         WHEN b.lead_time <= 30  THEN 2
         WHEN b.lead_time <= 90  THEN 3
         WHEN b.lead_time <= 180 THEN 4
         WHEN b.lead_time <= 365 THEN 5
         ELSE 6 END                                                                     AS lead_time_band_order,

    -- Flags. C4 and C6 rows stay in this table but are left out of every result.
    b.flag_children_missing,
    CASE WHEN b.adults + b.children + b.babies = 0 THEN 1 ELSE 0 END                   AS flag_zero_guests,
    CASE WHEN b.adr < 0 THEN 1 ELSE 0 END                                               AS flag_negative_adr,
    b.is_exact_copy,
    CASE WHEN b.adults + b.children + b.babies = 0 OR b.adr < 0 THEN 0 ELSE 1 END       AS in_analysis
FROM (
    SELECT
        r.source_row                                        AS booking_id,
        r.hotel,
        CAST(r.is_canceled AS INTEGER)                      AS is_canceled,
        r.reservation_status,
        CAST(r.lead_time AS INTEGER)                        AS lead_time,
        CAST(r.arrival_date_year AS INTEGER)                AS arrival_year,
        CASE r.arrival_date_month
            WHEN 'January' THEN 1  WHEN 'February' THEN 2  WHEN 'March' THEN 3
            WHEN 'April' THEN 4    WHEN 'May' THEN 5       WHEN 'June' THEN 6
            WHEN 'July' THEN 7     WHEN 'August' THEN 8    WHEN 'September' THEN 9
            WHEN 'October' THEN 10 WHEN 'November' THEN 11 WHEN 'December' THEN 12
        END                                                 AS arrival_month_num,
        CAST(r.arrival_date_day_of_month AS INTEGER)        AS arrival_day,
        CAST(r.arrival_date_week_number AS INTEGER)         AS arrival_week_number,
        CAST(r.stays_in_weekend_nights AS INTEGER)          AS weekend_nights,
        CAST(r.stays_in_week_nights AS INTEGER)             AS week_nights,
        CAST(r.adults AS INTEGER)                           AS adults,
        -- C3: 4 rows say "NA" for children. Treat as 0 children and flag them.
        COALESCE(CAST(NULLIF(r.children, 'NA') AS INTEGER), 0) AS children,
        CASE WHEN r.children = 'NA' THEN 1 ELSE 0 END       AS flag_children_missing,
        CAST(r.babies AS INTEGER)                           AS babies,
        -- C10: "Undefined" meal means no meal package, the same as SC
        CASE WHEN r.meal = 'Undefined' THEN 'SC' ELSE r.meal END AS meal,
        -- C1: the text "NULL" becomes a real missing value
        NULLIF(r.country, 'NULL')                           AS country,
        r.market_segment,
        r.distribution_channel,
        CAST(r.is_repeated_guest AS INTEGER)                AS is_repeated_guest,
        CAST(r.previous_cancellations AS INTEGER)           AS previous_cancellations,
        CAST(r.previous_bookings_not_canceled AS INTEGER)   AS previous_bookings_not_canceled,
        r.reserved_room_type,
        r.assigned_room_type,
        CAST(r.booking_changes AS INTEGER)                  AS booking_changes,
        r.deposit_type,
        NULLIF(r.agent, 'NULL')                             AS agent,
        NULLIF(r.company, 'NULL')                           AS company,
        CAST(r.days_in_waiting_list AS INTEGER)             AS days_in_waiting_list,
        r.customer_type,
        CAST(r.adr AS DECIMAL(10,2))                        AS adr,
        CAST(r.required_car_parking_spaces AS INTEGER)      AS car_parking_spaces,
        CAST(r.total_of_special_requests AS INTEGER)        AS special_requests,
        CAST(r.reservation_status_date AS DATE FORMAT 'YYYY-MM-DD') AS reservation_status_date,
        -- C8: mark the 2nd, 3rd, ... copy of any row that is identical in all 32 columns.
        -- They stay in the analysis (see the cleaning log); the flag allows a check.
        CASE WHEN ROW_NUMBER() OVER (
                PARTITION BY r.hotel, r.is_canceled, r.lead_time, r.arrival_date_year, r.arrival_date_month,
                             r.arrival_date_week_number, r.arrival_date_day_of_month,
                             r.stays_in_weekend_nights, r.stays_in_week_nights, r.adults, r.children, r.babies,
                             r.meal, r.country, r.market_segment, r.distribution_channel, r.is_repeated_guest,
                             r.previous_cancellations, r.previous_bookings_not_canceled,
                             r.reserved_room_type, r.assigned_room_type, r.booking_changes, r.deposit_type,
                             r.agent, r.company, r.days_in_waiting_list, r.customer_type, r.adr,
                             r.required_car_parking_spaces, r.total_of_special_requests,
                             r.reservation_status, r.reservation_status_date
                ORDER BY r.source_row) > 1
             THEN 1 ELSE 0 END                              AS is_exact_copy
    FROM hotel_bookings_raw r
) b
) WITH DATA
PRIMARY INDEX (booking_id);

-- Refresh statistics so the optimizer knows the table's size and spread.
COLLECT STATISTICS COLUMN (booking_id), COLUMN (hotel), COLUMN (arrival_month_start) ON hotel_bookings_clean;
