-- prog_with_gk.sql: progression attempts with goalkeepers included (TEMP table `prog_with_gk`).
-- The main-sample rules without the goalkeeper exclusion; is_gk marks goalkeeper passes.
-- Used by the report (goalkeeper section, Bochum footnotes) and by the goalkeepers-included
-- ranking check (robustness, not in the report).

CREATE OR REPLACE TEMP TABLE prog_with_gk AS
SELECT squad_id, pressure > ${PRESSURE_THRESHOLD} AS pressed,   -- "any pressure on the passer"
       position = 'GOALKEEPER' AS is_gk,
       CASE WHEN action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method
FROM open_play_passes
WHERE start_zone IN ('OWN_BOX', 'FIRST_THIRD')                       -- starts in the defensive third
  AND end_zone IN ('MIDDLE_THIRD', 'FINAL_THIRD', 'OPPONENT_BOX');   -- and ends beyond it
