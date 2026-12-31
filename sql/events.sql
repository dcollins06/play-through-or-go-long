-- events.sql: every IMPECT event of the season, one row per event (TEMP table `ev`).
-- Source: ${DATA_DIR}/events/events_<match_id>.json. Kept in memory only: event-level
-- data is never exported (IMPECT license).

CREATE OR REPLACE TEMP TABLE ev AS
SELECT
    CAST(regexp_extract(filename, 'events_(\d+)', 1) AS BIGINT) AS match_id,  -- not a field in the events
    * EXCLUDE (filename)
FROM read_json('${DATA_DIR}/events/*.json', format = 'array', filename = true,
               union_by_name = true, maximum_object_size = 268435456);
