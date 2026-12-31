-- kpis.sql: the IMPECT event KPIs the analysis uses, one row per event (TEMP table `kpi`).
-- Source: ${DATA_DIR}/event*kpis/*.json (long format: one row per event x KPI).
-- Values are used as provided: the license forbids rebuilding or approximating IMPECT's
-- metrics. IMPECT does not store KPI values of zero, so a missing value means 0 and is
-- filled with COALESCE where it is used, never a reason to drop the event.

CREATE OR REPLACE TEMP TABLE kpi AS
SELECT
    eventId,
    SUM(value) FILTER (WHERE kpiId = ${KPI_PXT_PASS})           AS pxt_pass,            -- attacking gain of the pass
    SUM(value) FILTER (WHERE kpiId = ${KPI_OPP_PXT_PASS})       AS opp_pxt_pass,        -- opponent threat from the pass
    SUM(value) FILTER (WHERE kpiId = ${KPI_OPP_PXT_BALL_LOSS})  AS opp_pxt_ball_loss,   -- opponent threat from losing the ball
    SUM(value) FILTER (WHERE kpiId = ${KPI_SHOT_XG})            AS shot_xg,             -- xG of a shot (not post-shot xG)
    SUM(value) FILTER (WHERE kpiId = ${KPI_EXPECTED_PASSES})    AS expected_passes,     -- expected completion (Limitations only)
    SUM(value) FILTER (WHERE kpiId = ${KPI_BYPASSED_DEFENDERS}) AS bypassed_defenders   -- defenders the pass went past
FROM read_json('${DATA_DIR}/event*kpis/*.json', format = 'array')  -- no union_by_name: it hits the macOS open-file limit
WHERE kpiId IN (${KPI_PXT_PASS}, ${KPI_OPP_PXT_PASS}, ${KPI_OPP_PXT_BALL_LOSS},
                ${KPI_SHOT_XG}, ${KPI_EXPECTED_PASSES}, ${KPI_BYPASSED_DEFENDERS})
GROUP BY eventId;
