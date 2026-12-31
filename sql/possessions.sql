-- possessions.sql: one row per possession (match_id, sequenceIndex) over all its events, with
-- whether it produced a shot and its total xG (table `possessions`, persisted, never exported).
-- Shots are always credited to the attacking team (verified), so no squad filter is needed.

CREATE OR REPLACE TABLE possessions AS
SELECT
    e.match_id,
    e.sequenceIndex                                    AS sequence_index,
    ANY_VALUE(e.currentAttackingSquadId)               AS attacking_squad_id,
    COUNT(DISTINCT e.currentAttackingSquadId)          AS n_attacking_squads,  -- checked = 1
    COUNT(*)                                           AS n_events,
    COUNT(*) FILTER (WHERE e.actionType = 'SHOT')      AS n_shots,
    BOOL_OR(e.actionType = 'SHOT')                     AS produced_shot,
    COALESCE(SUM(k.shot_xg) FILTER (WHERE e.actionType = 'SHOT'), 0) AS possession_xg  -- sum of SHOT_XG over its shots
FROM ev e
LEFT JOIN kpi k ON k.eventId = e.id
WHERE e.sequenceIndex IS NOT NULL  -- events outside any possession
GROUP BY e.match_id, e.sequenceIndex;
