"""Build `prog` and `possessions` in the IMPECT database from sql/01_build.sql,
run sanity checks, and print summary counts.

Usage: python src/build.py [--db PATH]   (default: $IMPECT_DB, else ../impect/impect.duckdb)
"""
import argparse
import os
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
IMPECT = ROOT.parent / "impect"
SQL = ROOT / "sql" / "01_build.sql"


def q(con, sql):
    return con.execute(sql).df()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=os.environ.get("IMPECT_DB", str(IMPECT / "impect.duckdb")))
    db = Path(ap.parse_args().db).resolve()

    os.chdir(IMPECT)  # SQL read paths are relative to ../impect
    con = duckdb.connect(str(db))
    con.execute(SQL.read_text())

    # --- Checks (ported from stopifnot) ---
    n_matches = con.execute("SELECT COUNT(DISTINCT match_id) FROM ev").fetchone()[0]
    assert n_matches == 306, n_matches
    assert con.execute("SELECT COUNT(*) FROM prog WHERE method IS NULL OR pressed IS NULL "
                       "OR is_transition IS NULL").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM prog").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM prog WHERE squad_id IS DISTINCT FROM attacking_squad_id").fetchone()[0] == 0
    assert con.execute("SELECT MAX(n_attacking_squads) FROM possessions").fetchone()[0] == 1
    # one first attempt per possession, and every first attempt has a possession row
    assert con.execute("""SELECT COUNT(*) FROM (SELECT match_id, sequence_index FROM prog
                          WHERE is_first_attempt GROUP BY ALL HAVING COUNT(*) > 1)""").fetchone()[0] == 0
    unmatched = con.execute("""SELECT COUNT(*) FROM prog p LEFT JOIN possessions s USING (match_id, sequence_index)
                               WHERE p.is_first_attempt AND s.match_id IS NULL""").fetchone()[0]
    assert unmatched == 0, unmatched
    # xG values were loaded (guards against a silent KPI join failure)
    assert con.execute("SELECT COUNT(*) FROM possessions WHERE possession_xg > 0").fetchone()[0] > 3000

    # --- Summaries ---
    print(f"Database: {db}\n")
    print("Row counts")
    print(q(con, """SELECT 'prog (all, incl. transitions)' AS tbl, COUNT(*) AS n FROM prog
                    UNION ALL SELECT 'prog (main sample)', COUNT(*) FROM prog WHERE NOT is_transition
                    UNION ALL SELECT 'prog first attempts (main)', COUNT(*) FROM prog WHERE is_first_attempt
                    UNION ALL SELECT 'possessions', COUNT(*) FROM possessions""").to_string(index=False))

    print("\nSquad filter (passer's squad = attacking squad)")
    print(q(con, """SELECT CASE WHEN is_transition THEN 'transition' ELSE 'main sample' END AS subset,
                           COUNT(*) AS n_candidates,
                           COUNT(*) FILTER (WHERE squad_id IS DISTINCT FROM attacking_squad_id) AS n_removed,
                           COUNT(*) FILTER (WHERE squad_id = attacking_squad_id) AS n_kept
                    FROM prog_candidates GROUP BY ALL ORDER BY subset""").to_string(index=False))

    print("\nTransition exclusion (after squad filter)")
    print(q(con, """SELECT COUNT(*) AS n_before, COUNT(*) FILTER (WHERE is_transition) AS n_removed,
                           COUNT(*) FILTER (WHERE NOT is_transition) AS n_after,
                           ROUND(AVG(is_transition::INT), 3) AS share_removed
                    FROM prog""").to_string(index=False))

    print("\nThrough / Over (main sample)")
    print(q(con, """SELECT method, COUNT(*) AS n, ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 3) AS share
                    FROM prog WHERE NOT is_transition GROUP BY method ORDER BY method DESC""").to_string(index=False))

    print("\nPressed vs not (main sample)")
    print(q(con, """SELECT pressed, COUNT(*) AS n, ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 3) AS share,
                           ROUND(AVG((method = 'Through')::INT), 3) AS through_share
                    FROM prog WHERE NOT is_transition GROUP BY pressed ORDER BY pressed""").to_string(index=False))

    print("\nThrough share, transitions included (robustness)")
    print(q(con, """SELECT pressed, COUNT(*) AS n, ROUND(AVG((method = 'Through')::INT), 3) AS through_share
                    FROM prog GROUP BY pressed ORDER BY pressed""").to_string(index=False))

    print("\nCompletion (main sample; NEUTRAL/NULL results excluded)")
    print(q(con, """SELECT method, pressed, COUNT(completed) AS n_with_result,
                           ROUND(AVG(completed::INT), 3) AS completion
                    FROM prog WHERE NOT is_transition GROUP BY ALL ORDER BY method DESC, pressed""").to_string(index=False))

    print("\nData notes (main sample)")
    print(q(con, """SELECT COUNT(*) FILTER (WHERE completed IS NULL) AS result_neutral_or_null,
                           COUNT(*) FILTER (WHERE expected_pass IS NULL) AS no_expected_pass_kpi,
                           COUNT(*) FILTER (WHERE squad_name IS NULL) AS no_squad_name
                    FROM prog WHERE NOT is_transition""").to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
