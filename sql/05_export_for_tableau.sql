-- 05_export_for_tableau.sql
-- The tables Tableau loads. Tableau Desktop Public Edition cannot connect to a
-- Teradata database (that needs the paid edition), so the results leave
-- Teradata as CSV files in data/processed/.

-- @export: tableau_fact_bookings
-- One row per booking used in the analysis (in_analysis = 1).
SELECT booking_id,
       hotel,
       arrival_date,
       arrival_month_start,
       arrival_year,
       arrival_month_num,
       is_canceled,
       reservation_status,
       reservation_status_date,
       days_cancelled_before_arrival,
       lead_time,
       lead_time_band,
       lead_time_band_order,
       distribution_channel,
       market_segment,
       deposit_type,
       customer_type,
       is_repeated_guest,
       previous_cancellations,
       previous_bookings_not_canceled,
       country,
       meal,
       reserved_room_type,
       assigned_room_type,
       got_reserved_room,
       booking_changes,
       special_requests,
       car_parking_spaces,
       adults,
       children,
       babies,
       total_guests,
       weekend_nights,
       week_nights,
       total_nights,
       adr,
       room_nights_sold,
       stay_revenue,
       is_exact_copy
FROM hotel_bookings_clean
WHERE in_analysis = 1
ORDER BY booking_id;

-- @export: tableau_excluded_rows
-- The rows left out of the analysis and why, for the data notes on the dashboard.
SELECT CASE WHEN flag_zero_guests = 1 AND flag_negative_adr = 1 THEN 'Zero guests and negative ADR'
            WHEN flag_zero_guests = 1 THEN 'Zero guests'
            ELSE 'Negative ADR' END AS reason,
       COUNT(*)                     AS bookings
FROM hotel_bookings_clean
WHERE in_analysis = 0
GROUP BY 1
ORDER BY 1;
