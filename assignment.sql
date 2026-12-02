-- =====================================================================
-- Pyro Internship Assignment - Part C (SQL analysis)   MySQL 8.0+
-- Author: Vinayaka
-- =====================================================================

-- ---------------------------------------------------------------------
-- Q8. Create the table and load the sample data
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS OTA_REPORT;

CREATE TABLE OTA_REPORT (
    TIMSI       VARCHAR(15) NOT NULL,        -- string, NOT int: keeps leading zeros
    MSG_SEQ     INT         NOT NULL,
    CDT         DATETIME    NOT NULL,        -- OTA command created
    MDT         DATETIME    NULL,            -- final status received (NULL = none)
    DLR_STATUS  VARCHAR(10) NOT NULL,        -- DELIVERED / FAILED
    PRIMARY KEY (TIMSI, MSG_SEQ),
    CONSTRAINT chk_status CHECK (DLR_STATUS IN ('DELIVERED', 'FAILED'))
);

INSERT INTO OTA_REPORT (TIMSI, MSG_SEQ, CDT, MDT, DLR_STATUS) VALUES
('001010000000001', 1, '2026-11-01 10:00:00', '2026-11-01 10:00:40', 'DELIVERED'),
('001010000000001', 2, '2026-11-01 10:00:05', '2026-11-01 10:01:30', 'DELIVERED'),
('001010000000002', 1, '2026-11-01 10:02:00', '2026-11-01 10:04:10', 'DELIVERED'),
('001010000000002', 2, '2026-11-01 10:02:10', '2026-11-01 10:06:20', 'DELIVERED'),
('001010000000003', 1, '2026-11-01 10:05:00', '2026-11-01 10:07:00', 'DELIVERED'),
('001010000000003', 2, '2026-11-01 10:05:30', '2026-11-01 10:12:45', 'DELIVERED'),
('001010000000004', 1, '2026-11-01 10:10:00', '2026-11-01 10:22:10', 'DELIVERED'),
('001010000000005', 1, '2026-11-01 10:15:00', '2026-11-01 10:20:00', 'DELIVERED'),
('001010000000005', 2, '2026-11-01 10:15:20', '2026-11-01 10:48:30', 'DELIVERED'),
('001010000000006', 1, '2026-11-01 10:20:00', '2026-11-01 12:05:00', 'DELIVERED'),
('001010000000007', 1, '2026-11-01 10:30:00', '2026-11-01 10:33:00', 'DELIVERED'),
('001010000000008', 1, '2026-11-01 10:40:00', NULL,                  'FAILED');

-- Alternative: load straight from the CSV (needs local_infile=1).
-- Empty MDT must become NULL, otherwise MySQL rejects '' for DATETIME.
-- LOAD DATA LOCAL INFILE 'ota_report_sample.csv'
--   INTO TABLE OTA_REPORT
--   FIELDS TERMINATED BY ',' LINES TERMINATED BY '\n'
--   IGNORE 1 LINES
--   (TIMSI, MSG_SEQ, CDT, @mdt, DLR_STATUS)
--   SET MDT = NULLIF(TRIM(@mdt), '');

-- Sanity check: expect 12 rows
SELECT COUNT(*) AS total_rows FROM OTA_REPORT;


-- ---------------------------------------------------------------------
-- Q9. Delivery time per TIMSI: first CDT -> last MDT (seconds + minutes)
--     Only DELIVERED rows with a real MDT count towards "last MDT".
--     A TIMSI with no delivered row is left out here (see Q11).
-- ---------------------------------------------------------------------
SELECT
    TIMSI,
    MIN(CDT)                                                   AS first_cdt,
    MAX(CASE WHEN DLR_STATUS = 'DELIVERED' THEN MDT END)       AS last_mdt,
    TIMESTAMPDIFF(SECOND, MIN(CDT),
        MAX(CASE WHEN DLR_STATUS = 'DELIVERED' THEN MDT END))  AS delivery_seconds,
    ROUND(TIMESTAMPDIFF(SECOND, MIN(CDT),
        MAX(CASE WHEN DLR_STATUS = 'DELIVERED' THEN MDT END)) / 60, 2)
                                                               AS delivery_minutes
FROM OTA_REPORT
GROUP BY TIMSI
HAVING last_mdt IS NOT NULL
ORDER BY TIMSI;


-- ---------------------------------------------------------------------
-- Q10. Slot distribution: count, %, cumulative %
--      Slots are half-open [lower, upper): exactly 300 s falls in 5-10 min.
--      The slot list is a CTE so an empty slot still appears with 0.
--      Percentages are out of DELIVERED TIMSIs (7 in the sample).
-- ---------------------------------------------------------------------
WITH delivery AS (
    SELECT
        TIMSI,
        TIMESTAMPDIFF(SECOND, MIN(CDT),
            MAX(CASE WHEN DLR_STATUS = 'DELIVERED' THEN MDT END)) AS secs
    FROM OTA_REPORT
    GROUP BY TIMSI
    HAVING MAX(CASE WHEN DLR_STATUS = 'DELIVERED' THEN MDT END) IS NOT NULL
),
slots (slot_no, slot_label, lo_sec, hi_sec) AS (
    SELECT 1, '0-5 min',    0,     300   UNION ALL
    SELECT 2, '5-10 min',   300,   600   UNION ALL
    SELECT 3, '10-15 min',  600,   900   UNION ALL
    SELECT 4, '15-60 min',  900,   3600  UNION ALL
    SELECT 5, 'over 60 min', 3600, NULL
),
counts AS (
    SELECT s.slot_no, s.slot_label, COUNT(d.TIMSI) AS timsi_count
    FROM slots s
    LEFT JOIN delivery d
           ON d.secs >= s.lo_sec
          AND (s.hi_sec IS NULL OR d.secs < s.hi_sec)
    GROUP BY s.slot_no, s.slot_label
)
SELECT
    slot_label                                                    AS slot,
    timsi_count,
    ROUND(100 * timsi_count / SUM(timsi_count) OVER (), 2)        AS pct,
    ROUND(100 * SUM(timsi_count) OVER (ORDER BY slot_no)
              / SUM(timsi_count) OVER (), 2)                      AS cumulative_pct
FROM counts
ORDER BY slot_no;


-- ---------------------------------------------------------------------
-- Q11. TIMSIs that were never delivered
--      = no row that is DELIVERED with a non-NULL MDT.
-- ---------------------------------------------------------------------
SELECT TIMSI
FROM OTA_REPORT
GROUP BY TIMSI
HAVING SUM(DLR_STATUS = 'DELIVERED' AND MDT IS NOT NULL) = 0
ORDER BY TIMSI;


-- ---------------------------------------------------------------------
-- Q12. Why TIMESTAMPDIFF(SECOND, ...) and not (MINUTE, ...)
--   TIMESTAMPDIFF(MINUTE, a, b) returns a WHOLE number of minutes and
--   truncates the rest (4 min 59 s -> 4), so precision is lost before we
--   bucket or average. Taking seconds keeps full precision; minutes are
--   then derived as seconds / 60 and the slot edges (300, 600, 900, 3600 s)
--   are compared exactly.
-- ---------------------------------------------------------------------
