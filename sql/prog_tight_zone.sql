-- prog_tight_zone.sql: progression attempts with a tighter defensive zone (TEMP table
-- `prog_tight_zone`). Robustness check, not cited in the report (kept for reference and a
-- possible appendix). Differs from the main sample in the zone rule only.

CREATE OR REPLACE TEMP TABLE prog_tight_zone AS
SELECT squad_id, pressure > ${PRESSURE_THRESHOLD} AS pressed,   -- "any pressure on the passer"
       CASE WHEN action = 'LOW_PASS' THEN 'Through' ELSE 'Over' END AS method
FROM open_play_passes
WHERE start_x <= ${TIGHT_ZONE_X} AND end_x > ${TIGHT_ZONE_X}     -- first quarter of the pitch, ending beyond it (replaces pitchPosition)
  AND position IS DISTINCT FROM 'GOALKEEPER';                    -- outfield players only
