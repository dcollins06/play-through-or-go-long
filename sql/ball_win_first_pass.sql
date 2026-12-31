-- ball_win_first_pass.sql: the first pass after a team wins the ball, one row per such
-- possession (table `ball_win_first_pass`, persisted in the database, never exported).
-- Excluded from the main sample: "Passes made ... immediately after winning the ball are
-- excluded as they are made under different constraints than a deliberate attempt to
-- build out."
--
-- A possession (match_id, sequenceIndex) starts with a ball win when its first event is the
-- attacking team winning the ball. Only its first pass is excluded (any pass type, zone or
-- player); later passes stay, and the possession is classified by its next attempt.
-- Never a ball win: set pieces, kick-offs, keeper claims (IMPECT ends the opponent's sequence
-- at the catch and opens the keeper's with a DRIBBLE), and sequences resuming after a video gap.
-- Known gap: in 231 possessions IMPECT splits a ball win across two sequences (the second
-- opens with a PASS); those are not treated as ball wins.

CREATE OR REPLACE TABLE ball_win_first_pass AS
WITH opener AS (     -- first event of every possession
    SELECT match_id, sequenceIndex, actionType AS opener_type,
           squadId = currentAttackingSquadId AS opener_own
    FROM ev
    WHERE sequenceIndex IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY match_id, sequenceIndex ORDER BY "index") = 1
),
first_pass AS (      -- first pass by the team in possession
    SELECT match_id, sequenceIndex, id AS event_id
    FROM ev
    WHERE actionType = 'PASS' AND squadId = currentAttackingSquadId AND sequenceIndex IS NOT NULL
    QUALIFY ROW_NUMBER() OVER (PARTITION BY match_id, sequenceIndex ORDER BY "index") = 1
)
SELECT f.event_id, f.match_id, f.sequenceIndex AS sequence_index, o.opener_type
FROM first_pass f
JOIN opener o USING (match_id, sequenceIndex)
WHERE o.opener_own                                     -- the team in possession won the ball
  AND o.opener_type IN ('INTERCEPTION', 'LOOSE_BALL_REGAIN', 'GROUND_DUEL', 'BLOCK');  -- GROUND_DUEL includes tackles
