-- prog.sql: one row per progression attempt (table `prog`, persisted in the database, never
-- exported). Applies the last rule to prog_candidates and marks each possession's first attempt.
-- The first pass after a ball win is kept but flagged (is_first_pass_after_win), so the
-- robustness check can turn that exclusion off. Main sample: WHERE NOT is_first_pass_after_win.

CREATE OR REPLACE TABLE prog AS
WITH base AS (
    SELECT * FROM prog_candidates
    WHERE squad_id = attacking_squad_id  -- contested moments excluded: only the team IMPECT credits with possession
)
SELECT
    *,
    -- "I classified each possession using its first attempt to progress out of the defensive
    -- third." A flagged first pass is skipped, so its possession is classified by the next attempt.
    NOT is_first_pass_after_win AND ROW_NUMBER() OVER (
        PARTITION BY match_id, sequence_index, is_first_pass_after_win ORDER BY event_index
    ) = 1 AS is_first_attempt,
    -- The same with the first-pass exclusion turned off (robustness check, not in the report).
    ROW_NUMBER() OVER (
        PARTITION BY match_id, sequence_index ORDER BY event_index
    ) = 1 AS is_first_attempt_no_exclusion
FROM base;
