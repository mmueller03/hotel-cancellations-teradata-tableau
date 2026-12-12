-- 01_create_raw_table.sql
-- Creates the landing table for the raw CSV file.
--
-- Every column is text (VARCHAR) on purpose. The raw table should hold the file
-- exactly as downloaded, including the words "NULL" and "NA" that the file uses
-- for missing values. Turning text into numbers and dates happens later, in
-- 03_clean.sql, where each change is tied to a numbered decision in
-- docs/04_data_cleaning_log.md.
--
-- Teradata notes:
--   MULTISET   lets the table keep identical rows. A SET table would silently
--              drop them, and this file has 31,994 exact copies we want to see.
--   NO PRIMARY INDEX  spreads rows evenly across the database's workers (AMPs)
--              with no sort key. It is the fastest way to land raw data.
--   source_row is the line number in the CSV (1 = first booking). The file has
--              no booking ID, so this is the only way to point at one row.

DROP TABLE hotel_bookings_raw;

CREATE MULTISET TABLE hotel_bookings_raw (
    source_row                      INTEGER NOT NULL,
    hotel                           VARCHAR(20),
    is_canceled                     VARCHAR(5),
    lead_time                       VARCHAR(10),
    arrival_date_year               VARCHAR(10),
    arrival_date_month              VARCHAR(20),
    arrival_date_week_number        VARCHAR(10),
    arrival_date_day_of_month       VARCHAR(10),
    stays_in_weekend_nights         VARCHAR(10),
    stays_in_week_nights            VARCHAR(10),
    adults                          VARCHAR(10),
    children                        VARCHAR(10),
    babies                          VARCHAR(10),
    meal                            VARCHAR(20),
    country                         VARCHAR(10),
    market_segment                  VARCHAR(30),
    distribution_channel            VARCHAR(30),
    is_repeated_guest               VARCHAR(5),
    previous_cancellations          VARCHAR(10),
    previous_bookings_not_canceled  VARCHAR(10),
    reserved_room_type              VARCHAR(5),
    assigned_room_type              VARCHAR(5),
    booking_changes                 VARCHAR(10),
    deposit_type                    VARCHAR(20),
    agent                           VARCHAR(10),
    company                         VARCHAR(10),
    days_in_waiting_list            VARCHAR(10),
    customer_type                   VARCHAR(30),
    adr                             VARCHAR(20),
    required_car_parking_spaces     VARCHAR(10),
    total_of_special_requests       VARCHAR(10),
    reservation_status              VARCHAR(20),
    reservation_status_date         VARCHAR(20)
) NO PRIMARY INDEX;
