-- goal_kicks.sql: every goal kick, labelled short or long, with the possession it starts
-- (TEMP table `goal_kicks`).
-- Goal kicks carry no pass label of their own. IMPECT records the height of a pass on the
-- event that follows it (previousPassHeight); after open-play passes LOW matches LOW_PASS and
-- HIGH matches the lofted pass types (checked: 218,036 LOW_PASS -> LOW, 7 -> HIGH).
-- So short = LOW, long = HIGH, NULL = no label (left out of the short/long comparison).

CREATE OR REPLACE TEMP TABLE goal_kicks AS
WITH e AS (
    SELECT match_id, "index" AS event_index, actionType, squadId, currentAttackingSquadId,
           sequenceIndex, player.position AS position, previousPassHeight
    FROM ev
)
SELECT
    g.match_id,
    g.sequenceIndex AS sequence_index,
    g.squadId AS squad_id,
    g.squadId = g.currentAttackingSquadId AS own_possession,  -- checked true for every kick
    g.position = 'GOALKEEPER' AS by_goalkeeper,
    CASE n.previousPassHeight WHEN 'LOW' THEN 'Short' WHEN 'HIGH' THEN 'Long' END AS length  -- read from the following event
FROM e g
LEFT JOIN e n ON n.match_id = g.match_id AND n.event_index = g.event_index + 1
WHERE g.actionType = 'GOAL_KICK';
