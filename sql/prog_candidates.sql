-- prog_candidates.sql: candidate progression attempts (TEMP table `prog_candidates`): every
-- sample rule except the contested-moments rule, which prog.sql applies, so the run can
-- report how many passes that rule removes. Adds the method, pressure and pxT value columns.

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
    bw.event_id IS NOT NULL                AS is_first_pass_after_win,
    e.start.pitchPosition                  AS start_zone,
    e."end".pitchPosition                  AS end_zone,
    e.start.adjCoordinates.x               AS start_x,
    e."end".adjCoordinates.x               AS end_x,
    e.pressure,
    e.pressure > ${PRESSURE_THRESHOLD}     AS pressed,  -- "any pressure on the passer"
    CASE WHEN e.action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method,  -- low = Through; chipped, diagonal, short aerial = Over
    e.result,
    -- NEUTRAL and NULL results: excluded from completion rates only, kept for value and possessions
    CASE WHEN e.result IN ('SUCCESS', 'FAIL') THEN e.result = 'SUCCESS' END AS completed,
    -- pxT: attacking gain; opponent threat from the pass plus any ball loss (positive = more
    -- danger, sign checked); net = gain minus threat. Missing KPI = 0.
    COALESCE(k.pxt_pass, 0)                                          AS value_for,
    COALESCE(k.opp_pxt_pass, 0) + COALESCE(k.opp_pxt_ball_loss, 0)   AS value_against,
    COALESCE(k.pxt_pass, 0)
      - (COALESCE(k.opp_pxt_pass, 0) + COALESCE(k.opp_pxt_ball_loss, 0)) AS value_net,
    k.expected_passes                      AS expected_pass,      -- left NULL when missing (selection check only)
    COALESCE(k.bypassed_defenders, 0)      AS bypassed_defenders  -- missing KPI = 0
FROM ev e
LEFT JOIN kpi k    ON k.eventId = e.id
LEFT JOIN squads s ON s.squad_id = e.squadId
LEFT JOIN ball_win_first_pass bw ON bw.event_id = e.id
WHERE e.actionType = 'PASS'
  AND e.start.pitchPosition IN ('OWN_BOX', 'FIRST_THIRD')                          -- starts in the defensive third (team-relative)
  AND e."end".pitchPosition IN ('MIDDLE_THIRD', 'FINAL_THIRD', 'OPPONENT_BOX')     -- and ends beyond it
  AND e.phase IS DISTINCT FROM 'SET_PIECE'                                         -- open play: set pieces excluded (phase can be NULL)
  AND e.action IN ('LOW_PASS', 'CHIPPED_PASS', 'DIAGONAL_PASS', 'SHORT_AERIAL_PASS')  -- headers excluded
  AND e.player.position IS DISTINCT FROM 'GOALKEEPER';                             -- outfield players only (goalkeepers: section 8)
