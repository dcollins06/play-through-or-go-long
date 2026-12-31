-- matches.sql: one row per match with the full-time score (TEMP table `matches`), used to
-- compute the final 2023/24 table. Source: ${DATA_DIR}/matches/*.json.

CREATE OR REPLACE TEMP TABLE matches AS
SELECT id AS match_id, homeSquadId AS home, awaySquadId AS away,
       goals.home.fulltime AS hg, goals.away.fulltime AS ag
FROM read_json('${DATA_DIR}/matches/*.json', format = 'array', union_by_name = true);
