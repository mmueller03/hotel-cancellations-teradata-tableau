-- 02_profile_raw.sql
-- Measures the raw table before anything is changed. Nothing here writes data.
-- Each query marked "@export" is saved to data/processed/teradata_results/ by
-- scripts/02_run_teradata.py and checked against the Python profile in
-- scripts/04_validate_results.py.

-- @export: profile_row_counts
-- How many rows landed, per hotel. Must equal the CSV (119,390 in total).
SELECT hotel,
       COUNT(*)            AS row_count,
       MIN(source_row)     AS first_source_row,
       MAX(source_row)     AS last_source_row
FROM hotel_bookings_raw
GROUP BY 1
ORDER BY 1;

-- @export: profile_missing_markers
-- The file writes missing values as the text "NULL" or "NA" instead of leaving
-- the cell empty. Count them in every column that has any.
-- Teradata takes a UNION's column type from the FIRST select, so a bare 'agent'
-- (5 characters) would cut later labels short ("children" became "child" on the
-- first run). The CAST makes the label column wide enough for all of them.
SELECT CAST('agent' AS VARCHAR(30)) AS column_name, SUM(CASE WHEN agent = 'NULL' THEN 1 ELSE 0 END) AS missing_rows FROM hotel_bookings_raw
UNION ALL
SELECT 'company', SUM(CASE WHEN company = 'NULL' THEN 1 ELSE 0 END) FROM hotel_bookings_raw
UNION ALL
SELECT 'country', SUM(CASE WHEN country = 'NULL' THEN 1 ELSE 0 END) FROM hotel_bookings_raw
UNION ALL
SELECT 'children', SUM(CASE WHEN children = 'NA' THEN 1 ELSE 0 END) FROM hotel_bookings_raw
ORDER BY 1;

-- @export: profile_exact_duplicates
-- Rows that are exact copies of another row in all 32 columns.
-- QUALIFY filters on a window function, the way WHERE filters on a column.
-- Here it keeps only the 2nd, 3rd, ... copy of each identical group.
SELECT COUNT(*) AS duplicate_copies
FROM (
    SELECT source_row
    FROM hotel_bookings_raw
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY hotel, is_canceled, lead_time, arrival_date_year, arrival_date_month,
                     arrival_date_week_number, arrival_date_day_of_month,
                     stays_in_weekend_nights, stays_in_week_nights, adults, children, babies,
                     meal, country, market_segment, distribution_channel, is_repeated_guest,
                     previous_cancellations, previous_bookings_not_canceled,
                     reserved_room_type, assigned_room_type, booking_changes, deposit_type,
                     agent, company, days_in_waiting_list, customer_type, adr,
                     required_car_parking_spaces, total_of_special_requests,
                     reservation_status, reservation_status_date
        ORDER BY source_row) > 1
) d;

-- @export: profile_odd_values
-- Values that cannot be right, or need a decision.
SELECT CAST('zero guests (adults + children + babies = 0)' AS VARCHAR(80)) AS check_name,
       SUM(CASE WHEN CAST(adults AS INTEGER)
                   + COALESCE(CAST(NULLIF(children, 'NA') AS INTEGER), 0)
                   + CAST(babies AS INTEGER) = 0 THEN 1 ELSE 0 END) AS rows_found
FROM hotel_bookings_raw
UNION ALL
SELECT 'zero nights (weekend + week nights = 0)',
       SUM(CASE WHEN CAST(stays_in_weekend_nights AS INTEGER)
                   + CAST(stays_in_week_nights AS INTEGER) = 0 THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'negative ADR',
       SUM(CASE WHEN CAST(adr AS DECIMAL(10,2)) < 0 THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'ADR above 1,000',
       SUM(CASE WHEN CAST(adr AS DECIMAL(10,2)) > 1000 THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'ADR of zero on a completed stay with nights',
       SUM(CASE WHEN CAST(adr AS DECIMAL(10,2)) = 0
                 AND reservation_status = 'Check-Out'
                 AND CAST(stays_in_weekend_nights AS INTEGER)
                   + CAST(stays_in_week_nights AS INTEGER) > 0 THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'is_canceled disagrees with reservation_status',
       SUM(CASE WHEN (is_canceled = '1' AND reservation_status = 'Check-Out')
                  OR (is_canceled = '0' AND reservation_status <> 'Check-Out') THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'market_segment or distribution_channel is Undefined',
       SUM(CASE WHEN market_segment = 'Undefined' OR distribution_channel = 'Undefined' THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
UNION ALL
SELECT 'meal is Undefined',
       SUM(CASE WHEN meal = 'Undefined' THEN 1 ELSE 0 END)
FROM hotel_bookings_raw
ORDER BY 1;

-- @export: profile_arrival_months
-- Which months have arrivals, per hotel. Shows the data runs July 2015 to
-- August 2017, so 2015 and 2017 are partial years.
SELECT hotel,
       arrival_date_year,
       arrival_date_month,
       COUNT(*) AS bookings
FROM hotel_bookings_raw
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;
