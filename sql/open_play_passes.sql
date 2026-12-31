-- open_play_passes.sql: passes that meet every main-sample rule except the zone and
-- goalkeeper rules (TEMP table `open_play_passes`). The base for the goalkeeper sample
-- (prog_with_gk.sql) and the tighter-zone robustness sample (prog_tight_zone.sql), so
-- each differs from the main sample in one rule only.

CREATE OR REPLACE TEMP TABLE open_play_passes AS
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
FROM ev e
WHERE e.actionType = 'PASS'
  AND e.action IN ('LOW_PASS', 'CHIPPED_PASS', 'DIAGONAL_PASS', 'SHORT_AERIAL_PASS')  -- headers excluded
  AND e.phase IS DISTINCT FROM 'SET_PIECE'                         -- open play: set pieces excluded
  AND e.id NOT IN (SELECT event_id FROM ball_win_first_pass)       -- the first pass after a team wins the ball excluded
  AND e.squadId = e.currentAttackingSquadId;                       -- contested moments excluded
