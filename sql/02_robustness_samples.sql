-- 02_robustness_samples.sql: TEMP samples for the Part 1 team-ranking robustness checks.
-- Run with the working directory set to ../impect. Each sample differs from the main
-- sample (prog WHERE NOT is_transition) in one rule only. Nothing is persisted.

CREATE OR REPLACE TEMP TABLE ev_passes AS
SELECT
    e.id AS event_id,
    e.squadId AS squad_id,
    e.action,
    e.pressure,
    e.player.position AS position,
    e.start.pitchPosition AS start_zone,
    e."end".pitchPosition AS end_zone,
    e.start.adjCoordinates.x AS start_x,
    e."end".adjCoordinates.x AS end_x
FROM read_json('data/events/*.json', format = 'array', union_by_name = true,
               maximum_object_size = 268435456) e
WHERE e.actionType = 'PASS'
  AND e.action IN ('LOW_PASS', 'CHIPPED_PASS', 'DIAGONAL_PASS', 'SHORT_AERIAL_PASS')
  AND e.phase IS DISTINCT FROM 'SET_PIECE'
  AND e.phase IS DISTINCT FROM 'ATTACKING_TRANSITION'
  AND e.squadId = e.currentAttackingSquadId;

-- Tighter defensive zone: first quarter of a 105 m pitch (x <= -26.25), ending beyond it.
-- Replaces the pitchPosition zone rule; goalkeepers still excluded.
CREATE OR REPLACE TEMP TABLE rob_tight AS
SELECT squad_id, pressure > 0 AS pressed,
       CASE WHEN action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method
FROM ev_passes
WHERE start_x <= -26.25 AND end_x > -26.25
  AND position IS DISTINCT FROM 'GOALKEEPER';

-- Goalkeepers included: main zone rule, no goalkeeper filter.
CREATE OR REPLACE TEMP TABLE rob_with_gk AS
SELECT squad_id, pressure > 0 AS pressed, position = 'GOALKEEPER' AS is_gk,
       CASE WHEN action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method
FROM ev_passes
WHERE start_zone IN ('OWN_BOX', 'FIRST_THIRD')
  AND end_zone IN ('MIDDLE_THIRD', 'FINAL_THIRD', 'OPPONENT_BOX');
