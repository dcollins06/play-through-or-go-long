"""Run the whole analysis, from raw IMPECT data to figures and results, in order.

Usage:
  python run.py              uses ../impect/impect.duckdb
  python run.py --db PATH    uses another DuckDB file (e.g. a fresh, empty one)

Steps: build tables (prog, possessions) -> Part 1 (pressure) -> Part 2a (value,
possessions) -> Part 2b (teams, table) -> goalkeepers. Stops at the first failing step.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
IMPECT = ROOT.parent / "impect"
STEPS = [
    ("build.py", "build prog and possessions tables"),
    ("pressure.py", "Part 1: pressure vs choice"),
    ("value.py", "Part 2a: pass value"),
    ("possessions.py", "Part 2a: possession outcomes"),
    ("teams.py", "Part 2b: team outcomes"),
    ("table.py", "Part 2b: final table"),
    ("goalkeepers.py", "Extension: goalkeepers and goal kicks"),
]
N_MATCHES = 306


def fail(msg):
    sys.exit(f"\nrun.py: cannot run.\n{msg}\n")


def check_inputs(db):
    if not IMPECT.is_dir():
        fail(f"IMPECT open data not found at {IMPECT}.\n"
             "Clone https://github.com/ImpectAPI/open-data next to this repo, as ../impect.")
    data = IMPECT / "data"
    for sub, pattern in [("events", "events_*.json"), ("events_kpis", "events_kpis_*.json")]:
        n = len(list((data / sub).glob(pattern)))
        if n != N_MATCHES:
            fail(f"Expected {N_MATCHES} files matching {data / sub / pattern}, found {n}.\n"
                 "The IMPECT data is missing or incomplete (Bundesliga 2023/24, all matches).")
    for sub in ("matches", "squads"):
        if not list((data / sub).glob("*.json")):
            fail(f"No JSON files in {data / sub}. The IMPECT data is incomplete.")
    if not (data / "kpi_definitions.json").is_file():
        fail(f"{data / 'kpi_definitions.json'} not found. The IMPECT data is incomplete.")
    if not db.is_file():
        fail(f"Database not found: {db}\n"
             f"Create an empty one with:  duckdb {db} \"SELECT 1\"\n"
             "(run.py builds every table it needs from the raw JSON).")
    import duckdb
    try:
        duckdb.connect(str(db)).close()
    except duckdb.IOException as e:
        if "lock" in str(e).lower():
            fail(f"{db} is locked by another process (DuckDB allows one writer).\n"
                 "Close any open DuckDB session on it and try again.")
        raise


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", type=Path, default=IMPECT / "impect.duckdb")
    db = ap.parse_args().db.resolve()
    check_inputs(db)

    env = {**os.environ, "IMPECT_DB": str(db)}
    start = time.time()
    for i, (script, what) in enumerate(STEPS, 1):
        print(f"\n[{i}/{len(STEPS)}] {what} (src/{script})", flush=True)
        t0 = time.time()
        r = subprocess.run([sys.executable, str(ROOT / "src" / script)], cwd=ROOT, env=env)
        if r.returncode != 0:
            sys.exit(f"\nrun.py: src/{script} failed (exit {r.returncode}); later steps not run.")
        print(f"    done in {time.time() - t0:.0f}s", flush=True)
    print(f"\nAll {len(STEPS)} steps finished in {time.time() - start:.0f}s. "
          f"Database: {db}\nOutputs in {ROOT / 'figures'} and {ROOT / 'results'}.")


if __name__ == "__main__":
    main()
