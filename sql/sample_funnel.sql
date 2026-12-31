-- sample_funnel.sql: passes left after each sample rule, in the order the report describes
-- them (TEMP table `sample_funnel`; aggregated counts only). Each flag repeats one filter
-- from prog_candidates.sql / prog.sql; the run checks the counts against the built tables.

CREATE OR REPLACE TEMP TABLE sample_funnel AS
WITH f AS (
    SELECT
        e.start.pitchPosition IN ('OWN_BOX', 'FIRST_THIRD')
          AND e."end".pitchPosition IN ('MIDDLE_THIRD', 'FINAL_THIRD', 'OPPONENT_BOX') AS s1,  -- defensive third and beyond
        e.phase IS DISTINCT FROM 'SET_PIECE'                                           AS s2,  -- set pieces
        e.action IN ('LOW_PASS', 'CHIPPED_PASS', 'DIAGONAL_PASS', 'SHORT_AERIAL_PASS') AS s3,  -- headers
        e.player.position IS DISTINCT FROM 'GOALKEEPER'                                AS s4,  -- goalkeepers
        e.squadId = e.currentAttackingSquadId                                          AS s5,  -- contested moments
        bw.event_id IS NULL                                                            AS s6   -- first pass after a ball win
    FROM ev e LEFT JOIN ball_win_first_pass bw ON bw.event_id = e.id
    WHERE e.actionType = 'PASS')
SELECT 0 AS step_order, 'All passes' AS step, COUNT(*) AS n_remaining FROM f
UNION ALL SELECT 1, 'Starts in defensive third, ends beyond it', COUNT(*) FILTER (WHERE s1) FROM f
UNION ALL SELECT 2, 'Set pieces removed', COUNT(*) FILTER (WHERE s1 AND s2) FROM f
UNION ALL SELECT 3, 'Headers removed', COUNT(*) FILTER (WHERE s1 AND s2 AND s3) FROM f
UNION ALL SELECT 4, 'Goalkeepers removed', COUNT(*) FILTER (WHERE s1 AND s2 AND s3 AND s4) FROM f
UNION ALL SELECT 5, 'Contested moments removed (passer''s team not in possession)',
                 COUNT(*) FILTER (WHERE s1 AND s2 AND s3 AND s4 AND s5) FROM f
UNION ALL SELECT 6, 'First pass after a ball win removed (main sample)',
                 COUNT(*) FILTER (WHERE s1 AND s2 AND s3 AND s4 AND s5 AND s6) FROM f
ORDER BY step_order;
