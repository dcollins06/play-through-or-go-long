-- squads.sql: club id and name, one row per club (TEMP table `squads`).
-- Source: ${DATA_DIR}/squads/*.json.

CREATE OR REPLACE TEMP TABLE squads AS
SELECT DISTINCT id AS squad_id, name AS squad_name
FROM read_json('${DATA_DIR}/squads/*.json', format = 'array');
