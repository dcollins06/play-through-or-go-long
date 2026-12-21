-- 03_goal_kicks.sql: TEMP table of goal kicks with IMPECT's short/long label.
-- Run with the working directory set to ../impect. Nothing is persisted.
--
-- Goal kicks are actionType = 'GOAL_KICK' and carry no LOW_PASS-style label themselves.
-- IMPECT labels the height of a pass on the event that follows it (previousPassHeight):
-- after open-play passes, LOW matches LOW_PASS and HIGH matches the lofted pass types
-- (checked: 218,036 LOW_PASS -> LOW, 7 -> HIGH). So short = LOW, long = HIGH, NULL = no label.

CREATE OR REPLACE TEMP TABLE goal_kicks AS
WITH ev AS (
    SELECT
        CAST(regexp_extract(filename, 'events_(\d+)', 1) AS BIGINT) AS match_id,
        "index" AS event_index, actionType, squadId, currentAttackingSquadId,
        sequenceIndex, player.position AS position, previousPassHeight
    FROM read_json('data/events/*.json', format = 'array', filename = true,
                   union_by_name = true, maximum_object_size = 268435456)
)
SELECT
    g.match_id,
    g.sequenceIndex AS sequence_index,
    g.squadId AS squad_id,
    g.squadId = g.currentAttackingSquadId AS own_possession,
    g.position = 'GOALKEEPER' AS by_goalkeeper,
    CASE n.previousPassHeight WHEN 'LOW' THEN 'Short' WHEN 'HIGH' THEN 'Long' END AS length
FROM ev g
LEFT JOIN ev n ON n.match_id = g.match_id AND n.event_index = g.event_index + 1
WHERE g.actionType = 'GOAL_KICK';
