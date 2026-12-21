-- 01_build.sql: build `prog` (progression attempts) and `possessions`.
-- Run with the working directory set to ../impect (paths are relative to it).
-- Definitions: see CLAUDE.md, "Definitions (final, verified)".

-- Raw inputs as TEMP tables (not persisted to the database file).
CREATE OR REPLACE TEMP TABLE ev AS
SELECT
    CAST(regexp_extract(filename, 'events_(\d+)', 1) AS BIGINT) AS match_id,
    * EXCLUDE (filename)
FROM read_json('data/events/*.json', format = 'array', filename = true,
               union_by_name = true, maximum_object_size = 268435456);

-- Only the KPIs we use, one row per event. IMPECT never stores zeros, so missing = 0.
CREATE OR REPLACE TEMP TABLE kpi AS
SELECT
    eventId,
    SUM(value) FILTER (WHERE kpiId = 1404) AS pxt_pass,
    SUM(value) FILTER (WHERE kpiId = 1413) AS opp_pxt_pass,
    SUM(value) FILTER (WHERE kpiId = 1421) AS opp_pxt_ball_loss,
    SUM(value) FILTER (WHERE kpiId = 82)   AS shot_xg,
    SUM(value) FILTER (WHERE kpiId = 1783) AS expected_passes
FROM read_json('data/event*kpis/*.json', format = 'array')
WHERE kpiId IN (1404, 1413, 1421, 82, 1783)
GROUP BY eventId;

CREATE OR REPLACE TEMP TABLE squads AS
SELECT DISTINCT id AS squad_id, name AS squad_name
FROM read_json('data/squads/*.json', format = 'array');

-- prog_candidates (TEMP): all sample filters except the squad match, kept so the
-- build can report how many passes the squad filter removes.
CREATE OR REPLACE TEMP TABLE prog_candidates AS
    SELECT
        e.match_id,
        e.id                                   AS event_id,
        e."index"                              AS event_index,
        e.sequenceIndex                        AS sequence_index,
        e.periodId                             AS period_id,
        e.squadId                              AS squad_id,
        s.squad_name,
        e.currentAttackingSquadId              AS attacking_squad_id,
        e.player.id                            AS player_id,
        e.action,
        e.phase,
        e.phase IS NOT DISTINCT FROM 'ATTACKING_TRANSITION' AS is_transition,  -- phase can be NULL
        e.start.pitchPosition                  AS start_zone,
        e."end".pitchPosition                  AS end_zone,
        e.start.adjCoordinates.x               AS start_x,
        e."end".adjCoordinates.x               AS end_x,
        e.pressure,
        e.pressure > 0                         AS pressed,
        CASE WHEN e.action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method,
        e.result,
        -- NULL for NEUTRAL / NULL results: excluded from completion rates only
        CASE WHEN e.result IN ('SUCCESS', 'FAIL') THEN e.result = 'SUCCESS' END AS completed,
        COALESCE(k.pxt_pass, 0)                                  AS value_for,
        COALESCE(k.opp_pxt_pass, 0) + COALESCE(k.opp_pxt_ball_loss, 0) AS value_against,
        COALESCE(k.pxt_pass, 0)
          - (COALESCE(k.opp_pxt_pass, 0) + COALESCE(k.opp_pxt_ball_loss, 0)) AS value_net,
        k.expected_passes                      AS expected_pass  -- left NULL if absent (selection check only)
    FROM ev e
    LEFT JOIN kpi k    ON k.eventId = e.id
    LEFT JOIN squads s ON s.squad_id = e.squadId
    WHERE e.actionType = 'PASS'
      AND e.start.pitchPosition IN ('OWN_BOX', 'FIRST_THIRD')
      AND e."end".pitchPosition IN ('MIDDLE_THIRD', 'FINAL_THIRD', 'OPPONENT_BOX')
      AND e.phase IS DISTINCT FROM 'SET_PIECE'
      AND e.action IN ('LOW_PASS', 'CHIPPED_PASS', 'DIAGONAL_PASS', 'SHORT_AERIAL_PASS')
      AND e.player.position IS DISTINCT FROM 'GOALKEEPER';

-- prog: one row per progression attempt, passer's squad = attacking squad.
-- Keeps ATTACKING_TRANSITION passes, flagged by is_transition, for the robustness
-- check. The main sample is WHERE NOT is_transition.
CREATE OR REPLACE TABLE prog AS
WITH base AS (
    SELECT * FROM prog_candidates
    WHERE squad_id = attacking_squad_id
)
SELECT
    *,
    -- First progression attempt of the possession, main sample (transitions excluded).
    NOT is_transition AND ROW_NUMBER() OVER (
        PARTITION BY match_id, sequence_index, is_transition ORDER BY event_index
    ) = 1 AS is_first_attempt,
    -- First progression attempt, transitions included (robustness).
    ROW_NUMBER() OVER (
        PARTITION BY match_id, sequence_index ORDER BY event_index
    ) = 1 AS is_first_attempt_incl_transition
FROM base;

-- possessions: one row per (match_id, sequenceIndex), all events in the sequence.
-- Shots are credited to the attacking squad (verified), so no squad filter is needed.
CREATE OR REPLACE TABLE possessions AS
SELECT
    e.match_id,
    e.sequenceIndex                                    AS sequence_index,
    ANY_VALUE(e.currentAttackingSquadId)               AS attacking_squad_id,
    COUNT(DISTINCT e.currentAttackingSquadId)          AS n_attacking_squads,  -- checked = 1
    COUNT(*)                                           AS n_events,
    COUNT(*) FILTER (WHERE e.actionType = 'SHOT')      AS n_shots,
    BOOL_OR(e.actionType = 'SHOT')                     AS produced_shot,
    COALESCE(SUM(k.shot_xg) FILTER (WHERE e.actionType = 'SHOT'), 0) AS possession_xg
FROM ev e
LEFT JOIN kpi k ON k.eventId = e.id
WHERE e.sequenceIndex IS NOT NULL
GROUP BY e.match_id, e.sequenceIndex;
