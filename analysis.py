# =============================================================================
# Play Through or Go Long? Build-Up Under Pressure in the 2023/24 Bundesliga
# analysis.py
# =============================================================================
#
# What this does
#   Builds every figure and results table cited in report.md from IMPECT Open Data
#   (Bundesliga 2023/24, all 306 matches): how pressure changes a team's choice
#   between playing through and going long, the immediate value of each pass,
#   what happens over the rest of the possession, how clubs compare, and how
#   goalkeepers and goal kicks fit in.
#
# How to run
#   1. Get the data. It is not included in this repo, per IMPECT's terms of use:
#        git clone https://github.com/ImpectAPI/open-data.git ../impect
#   2. Install the packages:
#        pip install -r requirements.txt
#   3. Run everything:
#        python analysis.py
#      The DuckDB database defaults to ../impect/impect.duckdb and is created if it
#      does not exist. To use another file, set IMPECT_DB or pass --db:
#        IMPECT_DB=/path/to/file.duckdb python analysis.py
#        python analysis.py --db /path/to/file.duckdb
#
# What it writes
#   figures/   Figures 1-5 of report.md (PNG)
#   results/   small CSVs of aggregated summary statistics, cited by report.md
#   Database   tables ball_win_first_pass, prog and possessions. They are event level,
#              so they stay in the database and are never exported.
#
# Method in brief
#   - A progression attempt is an open-play pass by an outfield player that starts in
#     the team's defensive third and ends beyond it. Set pieces, headers, goalkeeper
#     passes, passes made during contested moments, and the first pass after a team
#     wins the ball are excluded.
#   - Through = IMPECT's low pass. Over = a chipped, diagonal or short aerial pass.
#   - Pressed = IMPECT records any pressure on the passer.
#   - Each possession is classified by its first progression attempt, so it counts once.
#   - IMPECT license: publish aggregated results only (no event-level exports), and use
#     IMPECT's metrics (pxT, xG, expected passes, bypassed defenders) as provided, never
#     rebuilt or approximated.
#
# The SQL that builds each table is in sql/, one file per table.
# =============================================================================

import argparse
import os
import sys
import time
from pathlib import Path
from string import Template

import duckdb
import matplotlib

matplotlib.use("Agg")  # render to files only, no display needed
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd
from scipy import stats


# =============================================================================
# 1. Settings
# =============================================================================

# --- Paths
ROOT = Path(__file__).resolve().parent                # this repo
IMPECT_DIR = ROOT.parent / "impect"                   # IMPECT open data, cloned next to this repo
DATA_DIR = IMPECT_DIR / "data"                        # IMPECT JSON files
DB_PATH = Path(os.environ.get("IMPECT_DB", IMPECT_DIR / "impect.duckdb"))  # DuckDB database; IMPECT_DB overrides
SQL_DIR = ROOT / "sql"                                # one SQL file per table
FIG_DIR = ROOT / "figures"                            # figure output
RES_DIR = ROOT / "results"                            # aggregated results output

# --- Data
N_MATCHES = 306                                       # Bundesliga 2023/24, every match
KPI_PXT_PASS = 1404                                   # IMPECT KPI ids (kpi_definitions.json): attacking gain of a pass
KPI_OPP_PXT_PASS = 1413                               # opponent threat from the pass
KPI_OPP_PXT_BALL_LOSS = 1421                          # opponent threat from losing the ball
KPI_SHOT_XG = 82                                      # xG of a shot (post-shot xG is not used)
KPI_EXPECTED_PASSES = 1783                            # expected completion of a pass
KPI_BYPASSED_DEFENDERS = 2                            # defenders a pass goes past

# --- Analysis choices
PRESSURE_THRESHOLD = 0                                # pressed = pressure above this ("any pressure")
PRESSURE_TOP_LEVEL = 60                               # pressure levels from here up pooled as "60+" (<1% of passes)
TIGHT_ZONE_X = -26.25                                 # robustness: first quarter of a 105 m pitch (x runs -52.5 to 52.5)
MIN_GOAL_KICKS = 20                                   # short AND long kicks a club needs for the within-club comparison
Z = 1.96                                              # normal quantile for 95% intervals

# --- Expected sizes (the run stops if the data gives anything else)
N_MAIN_SAMPLE = 15845                                 # progression attempts in the main sample
N_MAIN_THROUGH = 10348                                # of which Through
N_GOAL_KICKS = 4630                                   # goal kicks in the season

# --- Clubs
LEVERKUSEN = "Bayer 04 Leverkusen"                    # highlighted in the club figures
BAYERN = "FC Bayern München"                          # with Leverkusen, the two outliers in the club comparisons
BOCHUM = "VfL Bochum"                                 # keeper-led build-up; highlighted in the goalkeeper figure
ABBREV = {                                            # point labels in the club scatter charts
    "Bayer 04 Leverkusen": "B04", "FC Bayern München": "FCB", "VfB Stuttgart": "VfB",
    "Borussia Dortmund": "BVB", "RasenBallsport Leipzig": "RBL", "Eintracht Frankfurt": "SGE",
    "TSG 1899 Hoffenheim": "TSG", "SC Freiburg": "SCF", "FC Augsburg": "FCA",
    "VfL Wolfsburg": "WOB", "1. FSV Mainz 05": "M05", "Borussia Mönchengladbach": "BMG",
    "SV Werder Bremen": "SVW", "1. FC Union Berlin": "FCU", "1. FC Heidenheim 1846": "FCH",
    "VfL Bochum": "BOC", "SV Darmstadt 98": "D98", "1. FC Köln": "KOE",
}
SHORT_NAME = {                                        # axis labels in the goalkeeper bar chart
    "Bayer 04 Leverkusen": "Leverkusen", "FC Bayern München": "Bayern Munich", "VfB Stuttgart": "Stuttgart",
    "Borussia Dortmund": "Dortmund", "RasenBallsport Leipzig": "RB Leipzig", "Eintracht Frankfurt": "Frankfurt",
    "TSG 1899 Hoffenheim": "Hoffenheim", "SC Freiburg": "Freiburg", "FC Augsburg": "Augsburg",
    "VfL Wolfsburg": "Wolfsburg", "1. FSV Mainz 05": "Mainz", "Borussia Mönchengladbach": "Gladbach",
    "SV Werder Bremen": "Werder Bremen", "1. FC Union Berlin": "Union Berlin", "1. FC Heidenheim 1846": "Heidenheim",
    "VfL Bochum": "Bochum", "SV Darmstadt 98": "Darmstadt", "1. FC Köln": "Köln",
}

# --- Figure style (ggplot theme_minimal look)
HIGHLIGHT = "#c8102e"                                 # highlighted club
POINT = "#595959"                                     # every other club (ggplot grey35)
POINT_ALPHA = 0.8                                     # transparency of the other clubs
METHOD_COLORS = {"Over": "#e41a1c", "Through": "#377eb8"}  # bars in Figure 3
INK = "#1a1a1a"                                       # titles and axis labels
TICK = "#4d4d4d"                                      # tick labels (ggplot grey30)
MUTED = "#6b6b6b"                                     # subtitles and captions
GRID = "#ebebeb"                                      # gridlines (ggplot grey92)
SEGMENT = "#b3b3b3"                                   # label leader lines (ggplot grey70)
DIAGONAL = "#999999"                                  # no-change line in Figure 2
DPI = 200                                             # figure resolution
DATA_CREDIT = "Data: IMPECT open data, Bundesliga 2023/24."  # last line of every caption

# --- Values filled into the ${NAME} placeholders of the SQL files
SQL_PARAMS = {
    "DATA_DIR": DATA_DIR.as_posix(), "PRESSURE_THRESHOLD": PRESSURE_THRESHOLD, "TIGHT_ZONE_X": TIGHT_ZONE_X,
    "KPI_PXT_PASS": KPI_PXT_PASS, "KPI_OPP_PXT_PASS": KPI_OPP_PXT_PASS,
    "KPI_OPP_PXT_BALL_LOSS": KPI_OPP_PXT_BALL_LOSS, "KPI_SHOT_XG": KPI_SHOT_XG,
    "KPI_EXPECTED_PASSES": KPI_EXPECTED_PASSES, "KPI_BYPASSED_DEFENDERS": KPI_BYPASSED_DEFENDERS,
}

matplotlib.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Helvetica", "Arial", "DejaVu Sans"],
    "font.size": 8.5,
    "axes.edgecolor": "none",
    "axes.labelcolor": INK,
    "axes.labelsize": 8.5,
    "xtick.color": TICK,
    "ytick.color": TICK,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.frameon": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})


# --- Run helpers

class AnalysisError(RuntimeError):
    pass


# Stop the run with a clear message when a check fails.
#   ok: the condition that must hold
#   problem: what is wrong, in plain words
#   fix: how to fix it
# Returns: nothing; raises AnalysisError when ok is false.
def require(ok, problem, fix="Rerun on a fresh database (python analysis.py --db new.duckdb). If it "
                            "still fails, the IMPECT data or the SQL in sql/ has changed."):
    if not ok:
        raise AnalysisError(f"\n  Problem: {problem}\n  Fix:     {fix}")


# Print a ==== title ==== divider so the run log is easy to scan.
#   title: section name
# Returns: nothing.
def section(title):
    print(f"\n==== {title} ====", flush=True)


# Print how many rows a filter step kept and removed.
#   step: what the filter does
#   before: rows going in
#   after: rows kept
# Returns: nothing.
def report_filter(step, before, after):
    print(f"  {step:<52} {after:>8,} kept {before - after:>9,} removed")


# Run one SQL file from sql/, filling its ${NAME} placeholders from SQL_PARAMS.
#   con: open DuckDB connection
#   name: file name in sql/
# Returns: nothing (the file creates its table).
def run_sql(con, name):
    con.execute(Template((SQL_DIR / name).read_text()).substitute(SQL_PARAMS))


# Run a query and return its single value.
#   con: open DuckDB connection
#   sql: query returning one row and one column
# Returns: the value.
def scalar(con, sql):
    return con.execute(sql).fetchone()[0]


# Run a query and return the result as a DataFrame.
#   con: open DuckDB connection
#   sql: query
# Returns: a pandas DataFrame.
def query(con, sql):
    return con.execute(sql).df()


# --- Statistics helpers

# 95% interval for a proportion (normal approximation).
#   p: proportion(s)
#   n: number of observations
# Returns: (low, high).
def proportion_ci(p, n):
    se = np.sqrt(p * (1 - p) / n)
    return p - Z * se, p + Z * se


# 95% interval for a mean.
#   mean, sd: mean(s) and standard deviation(s)
#   n: number of observations
# Returns: (low, high).
def mean_ci(mean, sd, n):
    se = sd / np.sqrt(n)
    return mean - Z * se, mean + Z * se


# Spearman rank correlation, without a p-value (used to compare club rankings).
#   a, b: values for the same clubs in the same order
# Returns: rho as a float.
def spearman(a, b):
    return float(np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1])


# --- Figure helpers

# Apply the theme_minimal look to one panel: no spines or box, light gridlines, no tick marks.
#   ax: matplotlib axes
#   grid: "both", "x", "y", or None for no gridlines
# Returns: nothing.
def style(ax, grid="both"):
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(length=0, pad=3, colors=TICK, labelsize=8)
    ax.grid(False)
    if grid:
        ax.grid(axis=grid, color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)


# Add a bold left-aligned title, a one-line gray subtitle and an optional small caption.
#   fig: matplotlib figure
#   title, subtitle: text above the plot
#   caption: text below the plot ("\n" for line breaks), or None
# Returns: the tight_layout rect that leaves room for them.
def titles(fig, title, subtitle, caption=None):
    h = fig.get_figheight()
    fig.text(0.015, 1 - 0.13 / h, title, ha="left", va="top", fontsize=11, fontweight="bold", color=INK)
    fig.text(0.015, 1 - 0.42 / h, subtitle, ha="left", va="top", fontsize=8.5, color=MUTED)
    bottom = 0
    if caption:
        n_lines = caption.count("\n") + 1
        fig.text(0.015, 0.08 / h, caption, ha="left", va="bottom", fontsize=7, color=MUTED, linespacing=1.4)
        bottom = (0.24 + 0.15 * n_lines) / h
    return (0, bottom, 1, 1 - 0.62 / h)


# Draw one point per club: the highlighted club larger and red, the rest smaller and gray.
#   ax: matplotlib axes
#   x, y: values per club
#   teams: club names in the same order
#   highlight: club to highlight
# Returns: nothing.
def club_points(ax, x, y, teams, highlight):
    is_highlight = np.array([t == highlight for t in teams])
    x, y = np.asarray(x), np.asarray(y)
    ax.scatter(x[~is_highlight], y[~is_highlight], s=26, color=POINT, alpha=POINT_ALPHA, linewidths=0, zorder=3)
    ax.scatter(x[is_highlight], y[is_highlight], s=62, color=HIGHLIGHT, linewidths=0, zorder=4)


# Label every club with its abbreviation, repelled so labels don't overlap (like ggrepel).
#   ax: matplotlib axes
#   x, y: point positions per club
#   teams: club names in the same order
#   highlight: club whose label is bold
# Returns: the text objects.
def label_clubs(ax, x, y, teams, highlight):
    from adjustText import adjust_text
    texts = [ax.text(xi, yi, ABBREV[t], fontsize=7, color=INK,
                     fontweight="bold" if t == highlight else "normal", zorder=5)
             for xi, yi, t in zip(x, y, teams)]
    adjust_text(texts, x=list(x), y=list(y), ax=ax, expand=(1.3, 1.5),
                arrowprops=dict(arrowstyle="-", color=SEGMENT, linewidth=0.4))
    return texts


# Format an axis of proportions as whole percentages.
#   ax: matplotlib axes
#   axis: "x" or "y"
# Returns: nothing.
def percent_axis(ax, axis="y"):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


# =============================================================================
# 2. Load data
# =============================================================================

# Check that the IMPECT open data is present and complete before anything runs.
#   (no arguments; uses IMPECT_DIR, DATA_DIR and N_MATCHES)
# Returns: nothing; raises AnalysisError naming the missing piece.
def check_inputs():
    reclone = "Clone the data next to this repo: git clone https://github.com/ImpectAPI/open-data.git ../impect"
    require(IMPECT_DIR.is_dir(), f"IMPECT open data not found at {IMPECT_DIR}.", reclone)
    for sub, pattern in [("events", "events_*.json"), ("events_kpis", "events_kpis_*.json")]:
        n = len(list((DATA_DIR / sub).glob(pattern)))
        require(n == N_MATCHES, f"Expected {N_MATCHES} files matching {DATA_DIR / sub / pattern}, found {n}.",
                "The IMPECT data is missing or incomplete (it should cover all Bundesliga 2023/24 matches). "
                + reclone)
    for sub in ("matches", "squads"):
        require(any((DATA_DIR / sub).glob("*.json")), f"No JSON files in {DATA_DIR / sub}.", reclone)
    require((DATA_DIR / "kpi_definitions.json").is_file(), f"{DATA_DIR / 'kpi_definitions.json'} not found.", reclone)


# Open the DuckDB database, creating the file if it does not exist yet.
#   db_path: path to the .duckdb file
# Returns: an open read-write connection.
def connect_database(db_path):
    require(db_path.parent.is_dir(), f"The folder for the database does not exist: {db_path.parent}",
            "Create the folder, or point IMPECT_DB or --db at a file in an existing folder.")
    try:
        return duckdb.connect(str(db_path))
    except duckdb.IOException as e:
        if "lock" in str(e).lower():  # DuckDB allows one writer at a time
            raise AnalysisError(f"\n  Problem: {db_path} is locked by another process.\n"
                                "  Fix:     Close any open DuckDB session on it and run again.") from e
        raise


# Load the raw IMPECT data into TEMP tables: events, event KPIs, squads and matches.
#   con: open DuckDB connection
# Returns: nothing (creates ev, kpi, squads, matches).
def load_data(con):
    for name in ("events.sql", "kpis.sql", "squads.sql", "matches.sql"):
        run_sql(con, name)
    n_event_matches = scalar(con, "SELECT COUNT(DISTINCT match_id) FROM ev")
    require(n_event_matches == N_MATCHES, f"Events cover {n_event_matches} matches, expected {N_MATCHES}.",
            "Re-clone the IMPECT open data; some event files did not load.")
    n_matches = scalar(con, "SELECT COUNT(*) FROM matches")
    require(n_matches == N_MATCHES and scalar(con, "SELECT COUNT(DISTINCT match_id) FROM matches") == N_MATCHES,
            f"Found {n_matches} match records, expected {N_MATCHES} unique matches.",
            "Re-clone the IMPECT open data; data/matches is incomplete.")
    require(scalar(con, "SELECT COUNT(*) FROM matches WHERE hg IS NULL OR ag IS NULL") == 0,
            "Some matches have no full-time score.", "Re-clone the IMPECT open data.")
    for tbl in ("ev", "kpi", "squads", "matches"):
        print(f"  {tbl:<8} {scalar(con, f'SELECT COUNT(*) FROM {tbl}'):>9,} rows")


# =============================================================================
# 3. Build the sample
# =============================================================================

# Build the progression attempts (prog), the possessions and the goalkeeper sample,
# printing how many passes each sample rule removes.
#   con: open DuckDB connection with the section 2 tables
# Returns: nothing (creates ball_win_first_pass, prog, possessions, open_play_passes, prog_with_gk).
def build_sample(con):
    run_sql(con, "ball_win_first_pass.sql")
    run_sql(con, "prog_candidates.sql")
    run_sql(con, "prog.sql")
    run_sql(con, "possessions.sql")
    run_sql(con, "open_play_passes.sql")
    run_sql(con, "prog_with_gk.sql")
    check_sample(con)

    funnel = sample_funnel(con)
    print("  Main sample, rule by rule:")
    for prev, row in zip(funnel.itertuples(), funnel.iloc[1:].itertuples()):
        report_filter(row.step, prev.n_remaining, row.n_remaining)
    print(f"  Removed as the first pass after a ball win, by how the possession started:")
    print(query(con, """SELECT b.opener_type, COUNT(*) AS n_removed
                        FROM prog p JOIN ball_win_first_pass b USING (event_id)
                        GROUP BY 1 ORDER BY 2 DESC""").to_string(index=False))

    n_main = scalar(con, "SELECT COUNT(*) FROM prog WHERE NOT is_first_pass_after_win")
    n_first = scalar(con, "SELECT COUNT(*) FROM prog WHERE is_first_attempt")
    report_filter("Possessions: first progression attempt only", n_main, n_first)
    n_with_gk = scalar(con, "SELECT COUNT(*) FROM prog_with_gk")
    print(f"  Goalkeeper sample (main rules, goalkeepers included): {n_with_gk:,} passes, "
          f"{scalar(con, 'SELECT COUNT(*) FROM prog_with_gk WHERE is_gk'):,} by goalkeepers")

    funnel.to_csv(RES_DIR / "sample_funnel.csv", index=False)


# Consistency checks on the built tables (ported from the R report's stopifnot).
#   con: open DuckDB connection
# Returns: nothing; raises AnalysisError on the first failed check.
def check_sample(con):
    require(scalar(con, "SELECT COUNT(*) FROM prog WHERE method IS NULL OR pressed IS NULL "
                        "OR is_first_pass_after_win IS NULL") == 0,
            "Some progression attempts have no method, pressure flag or first-pass flag.")
    # The first-pass rule orders events by index, so index must be unique within a match.
    require(scalar(con, 'SELECT COUNT(*) - COUNT(DISTINCT (match_id, "index")) FROM ev') == 0,
            "Event index is not unique within a match, so 'first event' is ambiguous.")
    require(scalar(con, "SELECT COUNT(*) - COUNT(DISTINCT (match_id, sequence_index)) FROM ball_win_first_pass") == 0,
            "More than one pass flagged as the first pass after a ball win in a possession.")
    require(scalar(con, """SELECT COUNT(*) FROM ball_win_first_pass b JOIN ev e ON e.id = b.event_id
                           WHERE e.actionType <> 'PASS' OR e.squadId IS DISTINCT FROM e.currentAttackingSquadId
                              OR e.sequenceIndex IS DISTINCT FROM b.sequence_index""") == 0,
            "A flagged first pass is not a pass by the team in possession in that possession.")
    require(scalar(con, "SELECT COUNT(*) - COUNT(DISTINCT event_id) FROM prog") == 0,
            "A pass appears more than once in prog.")
    require(scalar(con, "SELECT COUNT(*) FROM prog WHERE squad_id IS DISTINCT FROM attacking_squad_id") == 0,
            "prog contains passes by the team without possession (contested moments).")
    require(scalar(con, "SELECT MAX(n_attacking_squads) FROM possessions") == 1,
            "A possession has more than one attacking team, so its outcome cannot be credited.")
    require(scalar(con, """SELECT COUNT(*) FROM (SELECT match_id, sequence_index FROM prog
                           WHERE is_first_attempt GROUP BY ALL HAVING COUNT(*) > 1)""") == 0,
            "A possession has more than one first progression attempt.")
    unmatched = scalar(con, """SELECT COUNT(*) FROM prog p LEFT JOIN possessions s USING (match_id, sequence_index)
                               WHERE p.is_first_attempt AND s.match_id IS NULL""")
    require(unmatched == 0, f"{unmatched} first attempts have no possession row.")
    require(scalar(con, "SELECT COUNT(*) FROM possessions WHERE possession_xg > 0") > 3000,
            "Almost no possessions have xG, so the KPI join failed silently.",
            "Check that data/events_kpis loaded (kpi table) and that KPI_SHOT_XG is the right id.")
    n_main = scalar(con, "SELECT COUNT(*) FROM prog WHERE NOT is_first_pass_after_win")
    require(n_main == N_MAIN_SAMPLE, f"Main sample has {n_main:,} passes, expected {N_MAIN_SAMPLE:,}.",
            "A sample rule or the IMPECT data changed. If intended, update N_MAIN_SAMPLE in section 1 "
            "and every number in report.md.")
    n_outfield = scalar(con, "SELECT COUNT(*) FROM prog_with_gk WHERE NOT COALESCE(is_gk, false)")
    require(n_outfield == n_main, f"The goalkeeper sample's outfield passes ({n_outfield:,}) do not match the "
            f"main sample ({n_main:,}), so the two differ in more than the goalkeeper rule.",
            "Keep open_play_passes.sql and prog_with_gk.sql in step with prog_candidates.sql and prog.sql.")


# Count the passes left after each sample rule, in the order the report describes them.
#   con: open DuckDB connection
# Returns: DataFrame step_order, step, n_remaining, n_removed (aggregated counts only).
def sample_funnel(con):
    run_sql(con, "sample_funnel.sql")
    funnel = query(con, "SELECT * FROM sample_funnel ORDER BY step_order")
    funnel["n_removed"] = (funnel["n_remaining"].shift() - funnel["n_remaining"]).astype("Int64")
    for step, tbl in [(4, "prog_candidates"), (5, "prog"), (6, "prog WHERE NOT is_first_pass_after_win")]:
        require(funnel["n_remaining"].iloc[step] == scalar(con, f"SELECT COUNT(*) FROM {tbl}"),
                f"Funnel step {step} does not match the rows in {tbl}.",
                "Keep sample_funnel.sql in step with prog_candidates.sql and prog.sql.")
    return funnel




# =============================================================================
# 4. Pressure and build-up choice
# =============================================================================

TOP_LEVEL = f"{PRESSURE_TOP_LEVEL}+"                  # label of the pooled top pressure level
PRESSURE_LEVELS = [str(p) for p in range(0, PRESSURE_TOP_LEVEL, 10)] + [TOP_LEVEL]  # IMPECT pressure comes in steps of 10


# Load the main sample: one row per progression attempt with club, pressure and method.
#   con: open DuckDB connection
# Returns: DataFrame team, match_id, pressure, pressed, through.
def load_main_sample(con):
    passes = query(con, """
        SELECT squad_name AS team, match_id, pressure, pressed, method = 'Through' AS through
        FROM prog WHERE NOT is_first_pass_after_win""")
    require(len(passes) == N_MAIN_SAMPLE, f"Main sample has {len(passes):,} passes, expected {N_MAIN_SAMPLE:,}.")
    require(passes["team"].nunique() == 18 and set(passes["team"]) == set(ABBREV),
            "The main sample does not contain exactly the 18 Bundesliga clubs in ABBREV.",
            "Check the club names in data/squads against ABBREV in section 1.")
    return passes


# Through share per club, not under pressure vs under pressure.
#   passes: DataFrame with columns team, pressed, through
# Returns: DataFrame indexed by club with n, shares, 95% intervals and drop_pts (not under pressure minus under pressure, points).
def team_table(passes):
    g = passes.groupby(["team", "pressed"])["through"].agg(["size", "mean"]).unstack("pressed")
    t = pd.DataFrame({
        "n_unpressed": g[("size", False)], "through_unpressed": g[("mean", False)],
        "n_pressed": g[("size", True)], "through_pressed": g[("mean", True)],
        "through_overall": passes.groupby("team")["through"].mean(),
        "n": passes.groupby("team").size(),
    })
    t["drop_pts"] = 100 * (t.through_unpressed - t.through_pressed)
    for side in ("unpressed", "pressed"):
        t[f"ci_low_{side}"], t[f"ci_high_{side}"] = proportion_ci(t[f"through_{side}"], t[f"n_{side}"])
    return t


# Share of each club's progression passes played by its goalkeepers (goalkeeper sample).
#   con: open DuckDB connection
# Returns: Series indexed by club name.
def gk_share_by_team(con):
    return query(con, """
        SELECT s.squad_name AS team, AVG(COALESCE(r.is_gk, false)::INT) AS gk_share
        FROM prog_with_gk r JOIN (SELECT DISTINCT squad_id, squad_name FROM prog) s USING (squad_id)
        GROUP BY 1""").set_index("team").gk_share


# League Through share at each pressure level, with 95% intervals.
#   passes: main sample from load_main_sample
# Returns: DataFrame level, n, through_share, ci_low, ci_high.
def through_by_pressure_level(passes):
    level = np.where(passes.pressure >= PRESSURE_TOP_LEVEL, TOP_LEVEL, passes.pressure.astype(int).astype(str))
    out = (passes.assign(level=level).groupby("level", sort=False)
           .agg(n=("through", "size"), through_share=("through", "mean")))
    out = out.reindex(PRESSURE_LEVELS).reset_index()
    out["ci_low"], out["ci_high"] = proportion_ci(out.through_share, out.n)
    require(out.n.sum() == len(passes), "Some passes fall outside the pressure levels 0, 10, ..., 60+.",
            "Check IMPECT's pressure values and PRESSURE_LEVELS.")
    return out


# Drop in Through share from not under pressure to under pressure: league (pooled over all passes) and
# across clubs (each club weighted equally).
#   passes: main sample
#   teams: club table from team_table
# Returns: DataFrame basis, metric, value, team.
def drop_summary(passes, teams):
    pooled = passes.groupby("pressed").through.mean()
    drop_pts = 100 * (pooled[False] - pooled[True])
    club_drops = teams.drop_pts
    rows = [
        ("league_pooled", "through_unpressed", pooled[False], None),
        ("league_pooled", "through_pressed", pooled[True], None),
        ("league_pooled", "drop_pts", drop_pts, None),
        ("league_pooled", "drop_relative_pct", 100 * drop_pts / (100 * pooled[False]), None),
        ("clubs_equal_weight", "mean_drop_pts", club_drops.mean(), None),
        ("clubs_equal_weight", "median_drop_pts", club_drops.median(), None),
        ("clubs_equal_weight", "min_drop_pts", club_drops.min(), club_drops.idxmin()),
        ("clubs_equal_weight", "max_drop_pts", club_drops.max(), club_drops.idxmax()),
    ]
    require(len(club_drops) == 18 and (club_drops > 0).all(),
            "Not every club plays through less when pressed, as the report says.",
            "Revisit Figure 2's title and the report's pressure section.")
    require(abs(pooled[False] - 0.8089) < 5e-4 and abs(pooled[True] - 0.5361) < 5e-4,
            f"League Through share is {pooled[False]:.4f} / {pooled[True]:.4f}, not the report's 81% / 54%.",
            "Update report.md to the new numbers.")
    return pd.DataFrame(rows, columns=["basis", "metric", "value", "team"])


# Figure 2 footnote: Bochum's goalkeepers play most of its progression passes and are
# excluded, so its point rests on the fewest passes of any club.
#   passes: main sample
#   teams: club table
#   gk_share: goalkeeper share per club
# Returns: (footnote text, matches played per club).
def team_pressure_note(passes, teams, gk_share):
    matches = passes.groupby("team").match_id.nunique()
    per_match = teams.n / matches
    others = per_match.drop(BOCHUM)
    note = (f"Bochum: goalkeepers play {gk_share[BOCHUM]:.0%} of its progression passes and are excluded, "
            f"leaving\n{teams.n[BOCHUM]} passes ({per_match[BOCHUM]:.1f} per match vs "
            f"{others.min():.0f}–{others.max():.0f} for other clubs), so its point is the least precise.")
    ci_width = pd.DataFrame({s: teams[f"ci_high_{s}"] - teams[f"ci_low_{s}"] for s in ("unpressed", "pressed")})
    require((ci_width.idxmax() == BOCHUM).all() and per_match.idxmin() == BOCHUM,
            "The Figure 2 footnote says Bochum's point is the least precise, but the data disagree.",
            "Rewrite the footnote in team_pressure_note.")
    return note, matches


# Figure 1: league Through share at each pressure level (0-50; 60+ in the caption only).
#   levels: output of through_by_pressure_level
# Returns: nothing (writes figures/pressure_levels.png).
def fig_pressure_levels(levels):
    plot = levels[levels.level != TOP_LEVEL].reset_index(drop=True)
    x = plot.level.astype(int).to_numpy()
    share = plot.through_share.to_numpy()
    steps = -np.diff(share)
    require(steps[0] == steps.max() and steps[0] > 2 * steps[1:].max(),
            "Figure 1's title says the first sign of pressure brings the biggest shift, but another step is larger.",
            "Rewrite the Figure 1 title and caption.")

    top = levels.loc[levels.level == TOP_LEVEL].iloc[0]
    n_top, share_top = int(top.n), float(top.through_share)
    fig, ax = plt.subplots(figsize=(6.5, 4.6))
    rect = titles(fig, "The first sign of pressure brings the biggest shift to going long",
                  "Share of progression passes played through at each pressure level, with 95% intervals",
                  f"Not shown: {n_top} passes at pressure {TOP_LEVEL} ({n_top / levels.n.sum():.1%} of the sample; "
                  f"{share_top:.0%} through). {DATA_CREDIT}")
    ax.plot(x, share, color=POINT, linewidth=1.0, alpha=POINT_ALPHA, zorder=2)
    ax.errorbar(x, share, yerr=[share - plot.ci_low, plot.ci_high - share], fmt="none", ecolor=POINT,
                elinewidth=0.9, capsize=2.5, zorder=3)
    ax.scatter(x, share, s=30, color=POINT, linewidths=0, zorder=4)
    for xi, n in zip(x, plot.n):
        ax.text(xi, 0.315, f"n = {n:,}", ha="center", va="bottom", fontsize=7, color=MUTED)  # counts above the x-axis
    style(ax)
    percent_axis(ax)
    ax.set_xticks(x)
    ax.set_ylim(0.3, 0.9)
    ax.set_xlim(-5, 55)
    ax.set_xlabel("IMPECT pressure value on the passer")
    ax.set_ylabel("Share of progression passes played through")
    fig.tight_layout(rect=rect)
    fig.savefig(FIG_DIR / "pressure_levels.png", dpi=DPI)
    plt.close(fig)


# Figure 2: each club's Through share, not under pressure vs under pressure, against the no-change line.
#   teams: club table
#   note: footnote from team_pressure_note
# Returns: nothing (writes figures/team_pressure.png).
def fig_team_pressure(teams, note):
    require((teams.through_pressed < teams.through_unpressed).all(),
            "Figure 2's title says every club plays through less when pressed, but one does not.",
            "Rewrite the Figure 2 title.")
    fig, ax = plt.subplots(figsize=(6.0, 6.6))
    rect = titles(fig, f"All {len(teams)} clubs play through less often under pressure",
                  "Dashed line marks no change between contexts",
                  f"{note}\n{DATA_CREDIT}")
    span, xlo, ylo = 0.40, 0.60, 0.38  # equal x and y ranges, so the no-change line runs at 45 degrees
    require(teams.through_unpressed.between(xlo + 0.02, xlo + span - 0.02).all()
            and teams.through_pressed.between(ylo + 0.02, ylo + span - 0.02).all(),
            "A club falls outside Figure 2's fixed axis ranges.", "Widen span, xlo or ylo in fig_team_pressure.")
    ax.plot([0, 1], [0, 1], linestyle="--", color=DIAGONAL, linewidth=0.7, zorder=1)
    ax.set_xlim(xlo, xlo + span)
    ax.set_ylim(ylo, ylo + span)
    ax.set_aspect("equal")
    club_points(ax, teams.through_unpressed, teams.through_pressed, teams.index, LEVERKUSEN)
    label_clubs(ax, teams.through_unpressed, teams.through_pressed, teams.index, LEVERKUSEN)
    style(ax)
    percent_axis(ax, "x")
    percent_axis(ax, "y")
    ax.set_xlabel("Share played through, not under pressure")
    ax.set_ylabel("Share played through, under pressure")
    fig.tight_layout(rect=rect)
    fig.savefig(FIG_DIR / "team_pressure.png", dpi=DPI)
    plt.close(fig)


# Section 4: Figures 1-2 and their results files.
#   con: open DuckDB connection
# Returns: nothing (writes pressure_levels, pressure_drop_summary and team_pressure CSVs).
def pressure_and_choice(con):
    passes = load_main_sample(con)
    levels = through_by_pressure_level(passes)
    teams = team_table(passes)
    note, matches = team_pressure_note(passes, teams, gk_share_by_team(con))
    drops = drop_summary(passes, teams)

    fig_pressure_levels(levels)
    fig_team_pressure(teams, note)
    levels.round(4).to_csv(RES_DIR / "pressure_levels.csv", index=False)
    drops.round(4).to_csv(RES_DIR / "pressure_drop_summary.csv", index=False)
    (teams.assign(abbrev=teams.index.map(ABBREV), matches=matches)
          .reset_index().rename(columns={"index": "team"})
          .sort_values("through_pressed", ascending=False).round(4)
          .to_csv(RES_DIR / "team_pressure.csv", index=False))

    print("  Through share at each pressure level\n", levels.round(3).to_string(index=False))
    print("\n  Clubs (sorted by pressed share)\n",
          teams.sort_values("through_pressed", ascending=False)
          [["n_unpressed", "through_unpressed", "n_pressed", "through_pressed", "drop_pts"]].round(3).to_string())
    print("\n  Drop in Through share, unpressured to pressed\n", drops.round(3).to_string(index=False))


# =============================================================================
# 5. Pass value
# =============================================================================

GROUP = ["method", "pressed"]                         # every pass and possession table is split by these


# Load progression attempts with their completion and pxT value.
#   con: open DuckDB connection
#   main_only: True for the main sample; False keeps the first pass after a ball win (robustness)
# Returns: DataFrame method, pressed, is_first_pass_after_win, completed, expected_pass, value columns.
def load_pass_values(con, main_only=True):
    passes = query(con, f"""
        SELECT method, pressed, is_first_pass_after_win, completed, expected_pass,
               value_for, value_against, value_net
        FROM prog {"WHERE NOT is_first_pass_after_win" if main_only else ""}""")
    require(passes[["value_for", "value_against", "value_net"]].notna().all().all(),
            "Some passes have no pxT value, although missing KPIs should be 0.", "Check the COALESCE in prog_candidates.sql.")
    return passes


# Mean attacking gain, opponent threat and net value per method x pressed (Table 1; Figure 3, left).
#   passes: from load_pass_values
# Returns: DataFrame with n, mean_for, mean_against, mean_net, se_net, ci_low, ci_high.
def pass_value(passes):
    out = passes.groupby(GROUP).agg(
        n=("value_net", "size"), mean_for=("value_for", "mean"),
        mean_against=("value_against", "mean"), mean_net=("value_net", "mean"),
        sd_net=("value_net", "std")).reset_index()
    out["se_net"] = out.sd_net / np.sqrt(out.n)
    out["ci_low"], out["ci_high"] = out.mean_net - Z * out.se_net, out.mean_net + Z * out.se_net
    require(np.allclose(out.mean_for - out.mean_against, out.mean_net), "Net value is not gain minus threat.")
    return out.drop(columns="sd_net")


# Actual vs IMPECT's expected completion (the selection check in Limitations).
#   passes: from load_pass_values
# Returns: DataFrame n, completion, expected_completion, completion_minus_expected per method x pressed.
def completion_check(passes):
    rated = passes[passes.completed.notna()]  # NEUTRAL/NULL results left out
    require(rated.expected_pass.notna().all() and passes.loc[passes.completed.isna(), "expected_pass"].isna().all(),
            "Passes without a SUCCESS/FAIL result are no longer exactly those without an expected-completion value.",
            "Re-examine the completion rule in prog_candidates.sql.")
    out = rated.groupby(GROUP).agg(n=("completed", "size"),
                                   completion=("completed", "mean"),
                                   expected_completion=("expected_pass", "mean")).reset_index()
    out["completion_minus_expected"] = out.completion - out.expected_completion
    return out


# Why pressed Through passes are worth more: net value pressed vs not, overall and split by
# whether the pass bypassed any defender (IMPECT's bypassed-defenders KPI, as provided).
#   con: open DuckDB connection
# Returns: DataFrame stratum, pressed, n, mean_bypassed, share_bypassing_any, mean_net, ci_low, ci_high.
def bypass_strata(con):
    through = query(con, """
        SELECT pressed, value_net, bypassed_defenders AS bypassed
        FROM prog WHERE NOT is_first_pass_after_win AND method = 'Through'""")
    require(len(through) == N_MAIN_THROUGH, f"{len(through):,} Through passes, expected {N_MAIN_THROUGH:,}.")
    through = through.assign(stratum=np.where(through.bypassed > 0, "bypassed_1plus", "bypassed_0"))
    out = (pd.concat([through.assign(stratum="all"), through]).groupby(["stratum", "pressed"])
           .agg(n=("value_net", "size"), mean_bypassed=("bypassed", "mean"),
                share_bypassing_any=("bypassed", lambda b: (b > 0).mean()),
                mean_net=("value_net", "mean"), sd_net=("value_net", "std"))
           .reset_index())
    out["ci_low"], out["ci_high"] = mean_ci(out.mean_net, out.sd_net, out.n)
    return out.drop(columns="sd_net")


# Mean opponent threat added by a failed pass, by method (the ball-loss KPI is part of
# value_against). Report claim: a failed Through pass costs more than a failed Over pass.
#   con: open DuckDB connection
# Returns: DataFrame method, n_failed, mean_value_against, ratio_through_to_over.
def ball_loss_cost(con):
    loss = query(con, """SELECT method, COUNT(*) AS n_failed, AVG(value_against) AS mean_value_against
                         FROM prog WHERE NOT is_first_pass_after_win AND completed = false
                         GROUP BY method ORDER BY method DESC""")
    mean_against = loss.set_index("method")["mean_value_against"]
    require(mean_against["Through"] > mean_against["Over"] > 0,
            "A failed Through pass no longer costs more than a failed Over pass.", "Update Table 1's paragraph in report.md.")
    loss["ratio_through_to_over"] = mean_against["Through"] / mean_against["Over"]
    return loss


# Section 5: Table 1 and the pass-value paragraphs.
#   con: open DuckDB connection
# Returns: nothing (writes pass_value, completion_check, through_bypassed_defenders, ball_loss_cost CSVs).
def pass_value_section(con):
    passes = load_pass_values(con)
    require(len(passes) == N_MAIN_SAMPLE, f"Main sample has {len(passes):,} passes, expected {N_MAIN_SAMPLE:,}.")
    value = pass_value(passes)
    completion = completion_check(passes)
    bypass = bypass_strata(con)
    loss = ball_loss_cost(con)

    value.round(8).to_csv(RES_DIR / "pass_value.csv", index=False)
    completion.round(4).to_csv(RES_DIR / "completion_check.csv", index=False)
    bypass.round(6).to_csv(RES_DIR / "through_bypassed_defenders.csv", index=False)
    loss.round(6).to_csv(RES_DIR / "ball_loss_cost.csv", index=False)  # rounded: parallel AVG varies in the last digits

    print("  Pass value by method x pressed\n", value.round(5).to_string(index=False))
    print("\n  Completion vs expected (NEUTRAL/NULL results excluded)\n", completion.round(3).to_string(index=False))
    print("\n  Through passes: defenders bypassed and net value\n", bypass.round(4).to_string(index=False))
    print("\n  Ball-loss cost (failed passes)\n", loss.to_string(index=False))


# =============================================================================
# 6. Possession outcomes
# =============================================================================

# First progression attempts joined to their possession's outcome.
#   con: open DuckDB connection
#   first_attempt_flag: is_first_attempt (main) or is_first_attempt_no_exclusion (robustness)
# Returns: DataFrame method, pressed, produced_shot, possession_xg (one row per possession).
def load_first_attempts(con, first_attempt_flag):
    df = query(con, f"""
        SELECT p.method, p.pressed, s.produced_shot, s.possession_xg
        FROM prog p JOIN possessions s USING (match_id, sequence_index)
        WHERE p.{first_attempt_flag}""")
    n_first = scalar(con, f"SELECT COUNT(*) FROM prog WHERE {first_attempt_flag}")
    require(len(df) == n_first, "Some first attempts did not join to exactly one possession.")
    require(df.possession_xg.notna().all() and df.produced_shot.notna().all(), "Some possessions have no outcome.")
    return df


# Shot rate, mean xG and xG per shot-producing possession per method x pressed (Table 2).
#   first_attempts: from load_first_attempts
# Returns: DataFrame with n, rates, standard errors and 95% intervals.
def outcomes(first_attempts):
    out = first_attempts.groupby(GROUP).agg(
        n=("produced_shot", "size"), shot_rate=("produced_shot", "mean"),
        mean_xg=("possession_xg", "mean"), sd_xg=("possession_xg", "std"),
        n_shot_poss=("produced_shot", "sum"),
    ).reset_index()
    with_shot = first_attempts[first_attempts.produced_shot]
    out["xg_per_shot_poss"] = (with_shot.groupby(GROUP).possession_xg.mean()
                               .reindex(pd.MultiIndex.from_frame(out[GROUP])).to_numpy())
    out["se_shot_rate"] = np.sqrt(out.shot_rate * (1 - out.shot_rate) / out.n)
    out["se_xg"] = out.sd_xg / np.sqrt(out.n)
    for name, col in (("shot_rate", "shot_rate"), ("xg", "mean_xg")):
        out[f"ci_low_{name}"] = out[col] - Z * out[f"se_{name}"]
        out[f"ci_high_{name}"] = out[col] + Z * out[f"se_{name}"]
    require(np.allclose(out.mean_xg, out.shot_rate * out.xg_per_shot_poss),
            "Mean xG is not shot rate x xG per shot-producing possession.")
    return out.drop(columns="sd_xg")


# Check that Through's interval lies entirely above Over's, not under pressure and under pressure.
#   out: from outcomes
#   low, high: interval column names
# Returns: True or False.
def through_beats_over(out, low, high):
    w = out.set_index(GROUP)
    return all(w.loc[("Through", p), low] > w.loc[("Over", p), high] for p in (False, True))


# Figure 3: net value per pass | shot rate | xG per possession, Over vs Through.
#   value: from pass_value
#   out: from outcomes
# Returns: nothing (writes figures/value_outcomes.png).
def fig_value_outcomes(value, out):
    require(through_beats_over(out, "ci_low_shot_rate", "ci_high_shot_rate")
            and through_beats_over(out, "ci_low_xg", "ci_high_xg"),
            "Figure 3's title says through-pass possessions produce more shots and xG, but the intervals overlap.",
            "Rewrite the Figure 3 title.")
    panels = [  # title, data, value column, interval columns, percent axis
        ("Net value per pass", value, "mean_net", "ci_low", "ci_high", False),
        ("Shot rate", out, "shot_rate", "ci_low_shot_rate", "ci_high_shot_rate", True),
        ("xG per possession", out, "mean_xg", "ci_low_xg", "ci_high_xg", False),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 4.2))
    rect = titles(fig, "Possessions that start by playing through produce more shots and more xG",
                  "Means with 95% intervals; panel scales and units differ",
                  "Left: all progression passes. Middle and right: possessions, classified by their first "
                  f"progression attempt. {DATA_CREDIT}")
    dodge, width = 0.4, 0.35  # ggplot position_dodge(0.8) / width 0.7 on a unit spacing of 2
    for ax, (title, d, col, lo, hi, is_pct) in zip(axes, panels):
        for i, method in enumerate(["Over", "Through"]):
            dm = d[d.method == method].set_index("pressed").reindex([False, True])
            x = np.arange(2) + (i - 0.5) * dodge
            ax.bar(x, dm[col], width=width, color=METHOD_COLORS[method], label=method, zorder=2)
            ax.errorbar(x, dm[col], yerr=[dm[col] - dm[lo], dm[hi] - dm[col]], fmt="none",
                        ecolor=INK, elinewidth=0.8, capsize=2.5, zorder=3)
        ax.set_xticks([0, 1], ["Not pressed", "Under pressure"])
        ax.set_title(title, loc="center", fontsize=9, color=INK)
        ax.set_ylim(0, None)
        style(ax, grid="y")
        fmt = (matplotlib.ticker.PercentFormatter(1.0, decimals=0) if is_pct
               else matplotlib.ticker.FormatStrFormatter("%.4f"))
        ax.yaxis.set_major_formatter(fmt)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, fontsize=8, ncols=2, loc="upper right", bbox_to_anchor=(0.995, 0.995),
               title="Method", title_fontsize=8, alignment="left", handlelength=1.0)
    fig.tight_layout(rect=rect)
    fig.savefig(FIG_DIR / "value_outcomes.png", dpi=DPI)
    plt.close(fig)


# Section 6: Figure 3 and Table 2.
#   con: open DuckDB connection
# Returns: nothing (writes possession_outcomes.csv).
def possession_outcomes_section(con):
    out = outcomes(load_first_attempts(con, "is_first_attempt"))
    fig_value_outcomes(pass_value(load_pass_values(con)), out)
    out.round(6).to_csv(RES_DIR / "possession_outcomes.csv", index=False)
    print("  Possession outcomes by first progression attempt\n",
          out[["method", "pressed", "n", "n_shot_poss", "shot_rate", "ci_low_shot_rate", "ci_high_shot_rate",
               "mean_xg", "ci_low_xg", "ci_high_xg", "xg_per_shot_poss"]].round(4).to_string(index=False))


# =============================================================================
# 7. Team-level comparison
# =============================================================================

TEAM_OUTCOMES = {"shot_rate": "Shot rate", "mean_xg": "xG per possession"}  # Figure 4 panels


# Per club, possessions whose first progression attempt was pressed: share played through,
# shot rate and mean xG.
#   con: open DuckDB connection
# Returns: DataFrame indexed by club with values and 95% intervals.
def team_outcomes(con):
    possessions = query(con, """
        SELECT p.squad_name AS team, p.method = 'Through' AS through,
               s.produced_shot, s.possession_xg
        FROM prog p JOIN possessions s USING (match_id, sequence_index)
        WHERE p.is_first_attempt AND p.pressed""")
    n_first = scalar(con, "SELECT COUNT(*) FROM prog WHERE is_first_attempt AND pressed")
    require(len(possessions) == n_first and possessions.team.nunique() == 18,
            "Pressed first attempts did not join one-to-one to possessions for all 18 clubs.")
    g = possessions.groupby("team")
    t = pd.DataFrame({
        "n": g.size(), "through_share": g.through.mean(),
        "shot_rate": g.produced_shot.mean(), "mean_xg": g.possession_xg.mean(),
    })
    t["ci_low_through"], t["ci_high_through"] = proportion_ci(t.through_share, t.n)
    t["ci_low_shot_rate"], t["ci_high_shot_rate"] = proportion_ci(t.shot_rate, t.n)
    t["ci_low_mean_xg"], t["ci_high_mean_xg"] = mean_ci(t.mean_xg, g.possession_xg.std(), g.size())
    return t


# Pearson correlations across clubs (all 18, and without Leverkusen and Bayern), plus Spearman.
#   t: from team_outcomes
# Returns: DataFrame indexed by outcome.
def team_correlations(t):
    without_two = t.drop(index=[LEVERKUSEN, BAYERN])
    rows = []
    for col in TEAM_OUTCOMES:
        r, p = stats.pearsonr(t.through_share, t[col])
        r16, p16 = stats.pearsonr(without_two.through_share, without_two[col])
        rho, p_rho = stats.spearmanr(t.through_share, t[col])
        rows.append({"outcome": col, "n_teams": len(t), "pearson_r": r, "pearson_p": p,
                     "pearson_r_without_lev_bay": r16, "pearson_p_without_lev_bay": p16,
                     "spearman_rho": rho, "spearman_p": p_rho})
    return pd.DataFrame(rows).set_index("outcome")


# Format a p-value for a figure label.
#   p: p-value
# Returns: "p < 0.001" or "p = 0.xxx".
def format_p(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


# Figure 4 footnote: Bochum's point rests on the fewest pressed possessions.
#   t: from team_outcomes
#   gk_share: goalkeeper share per club
# Returns: footnote text.
def team_outcomes_note(t, gk_share):
    others = t.n.drop(BOCHUM)
    require(t.n.idxmin() == BOCHUM, "The Figure 4 footnote says Bochum has the fewest pressed possessions; it does not.",
            "Rewrite the footnote in team_outcomes_note.")
    return (f"Bochum: goalkeepers play {gk_share[BOCHUM]:.0%} of its progression passes and are excluded, so its point "
            f"rests on {t.n[BOCHUM]} pressed possessions ({others.min()}–{others.max()} for other clubs).")


# Figure 4: club Through share under pressure vs shot rate and vs xG per possession.
#   t: from team_outcomes
#   corr: from team_correlations
#   note: from team_outcomes_note
# Returns: nothing (writes figures/team_outcomes.png).
def fig_team_outcomes(t, corr, note):
    require((corr.pearson_r > 0).all() and (corr.pearson_p < 0.05).all()
            and (corr.pearson_p_without_lev_bay >= 0.05).all(),
            "Figure 4's title says the links are significant across all clubs but rest on Leverkusen and Bayern; "
            "the correlations no longer show that.", "Rewrite the Figure 4 title and the team section of report.md.")
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 6.0))
    rect = titles(fig, "The link between playing through and chances rests largely on Leverkusen and Bayern",
                  "One point per club, possessions whose first progression attempt was pressed; "
                  "Pearson correlations",
                  f"{note}\nAssociations across 18 clubs, not effects. {DATA_CREDIT}")
    for ax, (col, label) in zip(axes, TEAM_OUTCOMES.items()):
        club_points(ax, t.through_share, t[col], t.index, LEVERKUSEN)
        row = corr.loc[col]
        ax.text(0.03, 0.97, f"r = {row.pearson_r:.2f}, {format_p(row.pearson_p)}\n"
                f"without B04 and FCB: r = {row.pearson_r_without_lev_bay:.2f}, "
                f"{format_p(row.pearson_p_without_lev_bay)}",
                transform=ax.transAxes, va="top", ha="left", fontsize=7.5, color=INK, linespacing=1.5)
        style(ax)
        percent_axis(ax, "x")
        if col == "shot_rate":
            percent_axis(ax, "y")
        else:
            ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.3f"))
        ax.set_ylim(0, t[col].max() * 1.25)  # headroom for the r label
        ax.set_xlim(t.through_share.min() - 0.03, t.through_share.max() + 0.03)
        ax.set_box_aspect(1)
        ax.set_title(label, loc="left", fontsize=9, color=INK)
        ax.set_xlabel("Share of pressed possessions that start with a through pass")
        label_clubs(ax, t.through_share, t[col], t.index, LEVERKUSEN)
    fig.tight_layout(rect=rect)
    fig.savefig(FIG_DIR / "team_outcomes.png", dpi=DPI)
    plt.close(fig)


# Final 2023/24 table from the match results (W/D/L, goals, points), in Bundesliga order.
#   con: open DuckDB connection with the matches and squads tables
# Returns: DataFrame indexed by club, with position.
def standings(con):
    matches = query(con, "SELECT * FROM matches")
    names = dict(con.execute("SELECT squad_id, squad_name FROM squads").fetchall())

    def side(team, goals_for, goals_against):
        return pd.DataFrame({"team": matches[team].map(names),
                             "gf": matches[goals_for], "ga": matches[goals_against]})

    games = pd.concat([side("home", "hg", "ag"), side("away", "ag", "hg")])
    games["w"], games["d"], games["l"] = games.gf > games.ga, games.gf == games.ga, games.gf < games.ga
    t = games.groupby("team").agg(played=("gf", "size"), won=("w", "sum"), drawn=("d", "sum"),
                                  lost=("l", "sum"), goals_for=("gf", "sum"), goals_against=("ga", "sum"))
    t["goal_diff"] = t.goals_for - t.goals_against
    t["points"] = 3 * t.won + t.drawn
    t = t.sort_values(["points", "goal_diff", "goals_for"], ascending=False)  # points, goal difference, goals scored
    t.insert(0, "position", np.arange(1, len(t) + 1))

    lev = t.loc[LEVERKUSEN]
    require(len(t) == 18 and (t.played == 34).all() and lev.position == 1 and lev.points == 90
            and (lev.won, lev.drawn, lev.lost) == (28, 6, 0) and t.goal_diff.sum() == 0,
            "The computed table does not match the real 2023/24 Bundesliga table (Leverkusen 1st, 90 pts, 28-6-0).",
            "Check data/matches: full-time scores may be missing or incomplete.")
    return t


# Spearman, final position vs pressed Through share, all clubs and without Leverkusen and Bayern.
#   st: standings joined to the club Through shares
# Returns: DataFrame with one row per comparison.
def position_correlation(st):
    rho, p = stats.spearmanr(st.position, st.through_pressed)
    rest = st.drop(index=[LEVERKUSEN, BAYERN])
    rho16, p16 = stats.spearmanr(rest.position, rest.through_pressed)
    require(rho < 0 and p < 0.05, f"Final position and pressed Through share are not associated (rho = {rho:.2f}, "
            f"p = {p:.3f}), as the report says.", "Update the final-position paragraph of report.md.")
    return pd.DataFrame([
        {"clubs": "all", "x": "final_position", "y": "through_pressed", "n_teams": len(st),
         "spearman_rho": rho, "p_value": p},
        {"clubs": "without_leverkusen_bayern", "x": "final_position", "y": "through_pressed",
         "n_teams": len(rest), "spearman_rho": rho16, "p_value": p16},
    ])


# Section 7: Figure 4, the final table and the final-position correlation.
#   con: open DuckDB connection
# Returns: nothing (writes team_outcomes, team_outcome_correlations, standings, table_correlation CSVs).
def team_level_section(con):
    t = team_outcomes(con)
    corr = team_correlations(t)
    fig_team_outcomes(t, corr, team_outcomes_note(t, gk_share_by_team(con)))
    (t.round(5).reset_index().rename(columns={"index": "team"})
      .sort_values("through_share", ascending=False)
      .to_csv(RES_DIR / "team_outcomes.csv", index=False))
    corr.round(5).reset_index().to_csv(RES_DIR / "team_outcome_correlations.csv", index=False)

    st = standings(con).join(team_table(load_main_sample(con))[
        ["n", "n_unpressed", "through_unpressed", "n_pressed", "through_pressed",
         "ci_low_pressed", "ci_high_pressed"]], how="left")
    require(st.through_pressed.notna().all(), "A club in the table has no pressed Through share.")
    drop = st.through_unpressed - st.through_pressed
    require((drop > 0).all() and set(drop.nsmallest(2).index) == {LEVERKUSEN, BAYERN},
            "Leverkusen and Bayern no longer have the smallest drops when pressed, as the report says.",
            "Update the pressure section of report.md.")
    table_corr = position_correlation(st)
    st.reset_index().rename(columns={"index": "team"}).round(4).to_csv(RES_DIR / "standings.csv", index=False)
    table_corr.round(4).to_csv(RES_DIR / "table_correlation.csv", index=False)

    print("  Clubs, pressed first attempts\n",
          t.sort_values("through_share", ascending=False)[["n", "through_share", "shot_rate", "mean_xg"]]
          .round(4).to_string())
    print("\n  Correlations across clubs\n", corr.round(4).to_string())
    print("\n  Final table\n", st[["position", "won", "drawn", "lost", "goal_diff", "points",
                                   "through_unpressed", "through_pressed"]].round(3).to_string())
    for _, r in table_corr.iterrows():
        print(f"  Final position vs pressed Through share ({r.clubs}, {r.n_teams} clubs): "
              f"rho = {r.spearman_rho:.3f}, p = {r.p_value:.4f}")


# =============================================================================
# 8. Goalkeepers and goal kicks
# =============================================================================

# Club id to name, for the tables that carry only squad ids.
#   con: open DuckDB connection
# Returns: dict squad_id -> club name.
def club_names(con):
    return dict(con.execute("SELECT DISTINCT squad_id, squad_name FROM prog").fetchall())


# Goalkeeper Through share league-wide (all, not under pressure, under pressure) and per club.
#   con: open DuckDB connection
#   names: from club_names
# Returns: (league DataFrame, per-club DataFrame).
def gk_progression(con, names):
    gk = query(con, "SELECT squad_id, pressed, method = 'Through' AS through FROM prog_with_gk WHERE is_gk")
    gk["team"] = gk.squad_id.map(names)
    require(gk.team.notna().all() and gk.team.nunique() == 18, "Goalkeeper passes do not map to the 18 clubs.")

    by_context = gk.assign(context=np.where(gk.pressed, "Pressed", "Not pressed"))
    league = (pd.concat([by_context, gk.assign(context="All")]).groupby("context")
              .agg(n=("through", "size"), through_share=("through", "mean"))
              .reindex(["All", "Not pressed", "Pressed"]).reset_index())
    league["ci_low_through"], league["ci_high_through"] = proportion_ci(league.through_share, league.n)

    g = gk.groupby("team")
    teams = pd.DataFrame({
        "n_gk_passes": g.size(), "through_share": g.through.mean(), "pressed_share": g.pressed.mean(),
        "through_unpressed": gk[~gk.pressed].groupby("team").through.mean(),
        "through_pressed": gk[gk.pressed].groupby("team").through.mean(),
    })
    return league, teams


# Every goal kick with its short/long label and its possession's outcome.
#   con: open DuckDB connection
#   names: from club_names
# Returns: DataFrame squad_id, team, length, by_goalkeeper, produced_shot, possession_xg.
def load_goal_kicks(con, names):
    run_sql(con, "goal_kicks.sql")
    kicks = query(con, """
        SELECT g.squad_id, g.length, g.by_goalkeeper, s.produced_shot, s.possession_xg,
               s.match_id IS NOT NULL AS has_possession
        FROM goal_kicks g LEFT JOIN possessions s USING (match_id, sequence_index)""")
    require(len(kicks) == N_GOAL_KICKS, f"Found {len(kicks):,} goal kicks, expected {N_GOAL_KICKS:,}.")
    require(scalar(con, "SELECT bool_and(own_possession) FROM goal_kicks") and kicks.has_possession.all(),
            "Not every goal kick starts a possession of the kicking team, so outcomes would be misattributed.")
    kicks["team"] = kicks.squad_id.map(names)
    return kicks


# Per club: goal kicks, share short and long (with a 95% interval on long).
#   kicks: all goal kicks
#   labelled: kicks with a short/long label
# Returns: DataFrame indexed by club.
def goal_kicks_by_team(kicks, labelled):
    t = labelled.groupby("team").agg(n_labelled=("length", "size"),
                                     short_share=("length", lambda s: s.eq("Short").mean()))
    t["long_share"] = 1 - t.short_share
    t.insert(0, "n_goal_kicks", kicks.groupby("team").size())
    t["ci_low_long"], t["ci_high_long"] = proportion_ci(t.long_share, t.n_labelled)
    return t


# Table 3: shot rate and mean xG of the possession, short vs long goal kicks.
#   labelled: kicks with a short/long label
# Returns: DataFrame length, n, shot_rate, mean_xg and 95% intervals.
def goal_kick_outcomes(labelled):
    o = labelled.groupby("length").agg(n=("produced_shot", "size"), shot_rate=("produced_shot", "mean"),
                                       mean_xg=("possession_xg", "mean"), sd_xg=("possession_xg", "std"))
    o["ci_low_shot_rate"], o["ci_high_shot_rate"] = proportion_ci(o.shot_rate, o.n)
    o["ci_low_xg"], o["ci_high_xg"] = mean_ci(o.mean_xg, o.sd_xg, o.n)
    return o.drop(columns="sd_xg").reindex(["Short", "Long"]).reset_index()


# Short minus long goal kicks within each club, then a goal-kick-weighted average across clubs.
# Removes between-club differences, since the clubs that play short are not a random group.
#   labelled: kicks with a short/long label
# Returns: (per-club rows plus the weighted average row, the average as a dict).
def within_club(labelled):
    rows = []
    for team, d in labelled.groupby("team"):
        short, long_ = d[d.length == "Short"], d[d.length == "Long"]
        row = {"team": team, "n_short": len(short), "n_long": len(long_)}
        for col, name in [("produced_shot", "shot_rate"), ("possession_xg", "xg")]:
            xs, xl = short[col].astype(float), long_[col].astype(float)
            row[f"{name}_short"], row[f"{name}_long"] = xs.mean(), xl.mean()
            row[f"diff_{name}"] = xs.mean() - xl.mean()
            row[f"var_{name}"] = xs.var() / len(xs) + xl.var() / len(xl)
        rows.append(row)
    clubs = pd.DataFrame(rows).set_index("team")
    clubs["included"] = (clubs.n_short >= MIN_GOAL_KICKS) & (clubs.n_long >= MIN_GOAL_KICKS)
    inc = clubs[clubs.included]
    weight = inc.n_short + inc.n_long
    summary = {"team": "Weighted average (included clubs)", "n_short": inc.n_short.sum(),
               "n_long": inc.n_long.sum(), "included": True, "n_clubs_included": len(inc),
               "n_clubs_too_few": int((~clubs.included).sum())}
    for name in ("shot_rate", "xg"):
        est = (weight * inc[f"diff_{name}"]).sum() / weight.sum()
        se = np.sqrt((weight ** 2 * inc[f"var_{name}"]).sum()) / weight.sum()
        summary.update({f"diff_{name}": est, f"ci_low_{name}": est - Z * se, f"ci_high_{name}": est + Z * se})
    out = pd.concat([clubs.drop(columns=["var_shot_rate", "var_xg"]).reset_index(), pd.DataFrame([summary])])
    return out, summary


# Figure 5: goalkeeper share of progression passes, and goal kicks played long, per club.
#   teams: goalkeeper table per club, with gk_share
#   kicks_teams: from goal_kicks_by_team
# Returns: nothing (writes figures/goalkeepers.png).
def fig_goalkeepers(teams, kicks_teams):
    d = teams.join(kicks_teams).sort_values("gk_share")  # largest at the top of a barh
    share = d.gk_share
    others = share.drop(BOCHUM)
    require(share.idxmax() == BOCHUM and share[BOCHUM] > 1.5 * others.max(),
            "Figure 5's title says Bochum's goalkeeper share is far above any other club's; it is not.",
            "Rewrite the Figure 5 title.")
    ratio = share[BOCHUM] / others.max()
    long_rank = int(d.long_share.rank(ascending=False)[BOCHUM])
    require(4 <= long_rank <= 15, "Figure 5's subtitle calls Bochum's goal kicks mid-table; they are not.",
            "Rewrite the Figure 5 subtitle.")

    y = np.arange(len(d))
    is_boc = np.array([t == BOCHUM for t in d.index])
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 6.6), sharey=True)
    rect = titles(fig, f"Bochum's goalkeepers play {share[BOCHUM]:.0%} of its progression passes, "
                       f"{ratio:.1f}x any other club",
                  f"Bochum's goal kicks are mid-table ({long_rank} of {len(d)} for going long), "
                  "so the keeper's role is in open play",
                  "Progression passes: open-play passes out of the defensive third (main-sample rules, "
                  "goalkeepers included). Goal kicks: short or long from\nIMPECT's pass-height label. "
                  f"Clubs ordered by goalkeeper share. {DATA_CREDIT}")
    panels = [
        (axes[0], "gk_share", None, "Goalkeepers' share of progression passes"),
        (axes[1], "long_share", ("ci_low_long", "ci_high_long"), "Goal kicks played long (95% interval)"),
    ]
    boc_row = list(d.index).index(BOCHUM)
    for ax, col, ci, title in panels:
        ax.barh(y[~is_boc], d[col][~is_boc], height=0.68, color=POINT, alpha=POINT_ALPHA, zorder=2)
        ax.barh(y[is_boc], d[col][is_boc], height=0.68, color=HIGHLIGHT, zorder=2)
        if ci:
            ax.errorbar(d[col], y, xerr=[d[col] - d[ci[0]], d[ci[1]] - d[col]], fmt="none",
                        ecolor=INK, elinewidth=0.7, capsize=2, zorder=3)
        x_label = (d[ci[1]].iloc[boc_row] if ci else d[col].iloc[boc_row]) + 0.015  # just past Bochum's bar or interval
        ax.text(x_label, boc_row, f"{d[col].iloc[boc_row]:.0%}", va="center",
                fontsize=8, fontweight="bold", color=HIGHLIGHT)
        style(ax, grid="x")
        percent_axis(ax, "x")
        ax.set_xlim(0, 1)
        ax.set_title(title, loc="left", fontsize=9, color=INK)
    axes[0].set_yticks(y, [SHORT_NAME[t] for t in d.index])
    for label in axes[0].get_yticklabels():
        if label.get_text() == SHORT_NAME[BOCHUM]:
            label.set_fontweight("bold")
            label.set_color(HIGHLIGHT)
    fig.tight_layout(rect=rect)
    fig.savefig(FIG_DIR / "goalkeepers.png", dpi=DPI)
    plt.close(fig)


# Section 8: Figure 5, Table 3 and the goalkeeper and goal-kick paragraphs.
#   con: open DuckDB connection
# Returns: nothing (writes the gk_progression_* and goal_kick* CSVs).
def goalkeepers_section(con):
    names = club_names(con)
    league, teams = gk_progression(con, names)
    teams["gk_share"] = gk_share_by_team(con)
    kicks = load_goal_kicks(con, names)
    labelled = kicks[kicks.length.notna()]
    report_filter("Goal kicks without a short/long label removed", len(kicks), len(labelled))
    kicks_teams = goal_kicks_by_team(kicks, labelled)
    kick_outcomes = goal_kick_outcomes(labelled)
    within, within_summary = within_club(labelled)
    report_filter(f"Clubs with fewer than {MIN_GOAL_KICKS} short or long kicks removed",
                  within_summary["n_clubs_included"] + within_summary["n_clubs_too_few"],
                  within_summary["n_clubs_included"])

    fig_goalkeepers(teams, kicks_teams)
    league.round(6).to_csv(RES_DIR / "gk_progression_league.csv", index=False)
    teams.sort_values("gk_share", ascending=False).round(6).reset_index(names="team") \
        .to_csv(RES_DIR / "gk_progression_teams.csv", index=False)
    kicks_teams.sort_values("long_share", ascending=False).round(4).reset_index(names="team") \
        .to_csv(RES_DIR / "goal_kicks_teams.csv", index=False)
    kick_outcomes.round(8).to_csv(RES_DIR / "goal_kick_outcomes.csv", index=False)
    within.round(5).to_csv(RES_DIR / "goal_kick_within_club.csv", index=False)

    print("  Goalkeeper progression passes, league\n", league.round(3).to_string(index=False))
    print(f"\n  Goal kicks taken by a goalkeeper: {kicks.by_goalkeeper.mean():.1%}")
    print("  Goal-kick possessions, short vs long\n", kick_outcomes.round(4).to_string(index=False))
    for name in ("shot_rate", "xg"):
        print(f"  Within clubs, short minus long {name}: {within_summary[f'diff_{name}']:+.4f} "
              f"(95% {within_summary[f'ci_low_{name}']:+.4f} to {within_summary[f'ci_high_{name}']:+.4f})")


# =============================================================================
# 9. Robustness checks (not cited in the report)
# =============================================================================
# Kept for reference and a possible appendix: the headline numbers with the first-pass
# exclusion turned off, and club rankings with a tighter defensive zone or goalkeepers included.

SAMPLES = ["main", "no_exclusion"]                    # main sample vs first-pass exclusion turned off


# Turn long rows (metric, method, pressed, value, n, sample) into one row per metric x method
# x pressed, with value_<sample> and n_<sample> side by side.
#   long_rows: DataFrame in long format
# Returns: wide DataFrame.
def side_by_side(long_rows):
    wide = long_rows.pivot_table(index=["metric", "method", "pressed"], columns="sample",
                                 values=["value", "n"], aggfunc="first")
    wide.columns = [f"{v}_{s}" for v, s in wide.columns]
    cols = [f"value_{s}" for s in SAMPLES] + [f"n_{s}" for s in SAMPLES]
    return wide.reset_index()[["metric", "method", "pressed"] + cols]


# Pass-level headline numbers (Through share, net value, completion) in long format.
#   passes: from load_pass_values
#   sample: sample name
# Returns: DataFrame metric, method, pressed, value, n, sample.
def pass_headline_rows(passes, sample):
    rows = [{"metric": "through_share", "method": "All", "pressed": p,
             "value": d.method.eq("Through").mean(), "n": len(d)}
            for p, d in passes.groupby("pressed")]
    rows.append({"metric": "through_share", "method": "All", "pressed": "All",
                 "value": passes.method.eq("Through").mean(), "n": len(passes)})
    for (m, p), d in passes.groupby(GROUP):
        rows.append({"metric": "mean_net_value", "method": m, "pressed": p,
                     "value": d.value_net.mean(), "n": len(d)})
        completed = d.completed.dropna()
        rows.append({"metric": "completion", "method": m, "pressed": p,
                     "value": completed.astype(float).mean(), "n": len(completed)})
    return pd.DataFrame(rows).assign(sample=sample)


# Possession-level headline numbers (shot rate, mean xG, xG per shot-producing possession) in long format.
#   out: from outcomes
#   sample: sample name
# Returns: DataFrame metric, method, pressed, value, n, sample.
def possession_headline_rows(out, sample):
    rows = []
    for _, r in out.iterrows():
        for metric in ("shot_rate", "mean_xg", "xg_per_shot_poss"):
            rows.append({"metric": metric, "method": r.method, "pressed": str(r.pressed),
                         "value": r[metric], "n": r.n, "sample": sample})
    return pd.DataFrame(rows)


# Do the club rankings hold with a tighter defensive zone, or with goalkeepers included?
#   con: open DuckDB connection
# Returns: (Spearman of each ranking vs the main sample, per-club shares per sample).
def ranking_checks(con):
    run_sql(con, "prog_tight_zone.sql")
    names = club_names(con)
    main_teams = team_table(load_main_sample(con))
    samples = {"tighter_zone": query(con, "SELECT * FROM prog_tight_zone"),
               "goalkeepers_included": query(con, "SELECT * FROM prog_with_gk")}
    share_cols = ["n", "through_overall", "through_unpressed", "through_pressed"]
    rankings, shares = [], []
    for name, sample in samples.items():
        sample = sample.assign(team=sample.squad_id.map(names), through=sample.method.eq("Through"))
        require(sample.team.notna().all(), f"Robustness sample {name} has passes from unknown clubs.")
        t = team_table(sample)
        require(t.n_pressed.min() > 0 and t.n_unpressed.min() > 0, f"A club has no pressed or unpressed passes in {name}.")
        rankings.append({
            "check": name, "n_passes": len(sample), "n_teams": len(t),
            **{f"spearman_{col}": spearman(main_teams[f"through_{col}"], t[f"through_{col}"].reindex(main_teams.index))
               for col in ("overall", "pressed", "unpressed")},
        })
        shares.append(t[share_cols].reset_index().assign(sample=name))
    shares.append(main_teams[share_cols].reset_index().assign(sample="main"))
    return pd.DataFrame(rankings), pd.concat(shares)


# Section 9: every robustness check and its results files.
#   con: open DuckDB connection
# Returns: nothing (writes the robustness_* CSVs).
def robustness_section(con):
    all_passes = load_pass_values(con, main_only=False)
    main_passes = all_passes[~all_passes.is_first_pass_after_win]
    report_filter("First-pass exclusion turned off: passes", len(all_passes), len(main_passes))
    pass_level = side_by_side(pd.concat([pass_headline_rows(main_passes, "main"),
                                         pass_headline_rows(all_passes, "no_exclusion")]))
    pass_level["pressed"] = pass_level.pressed.astype(str)  # mixes booleans and "All"
    possession_level = side_by_side(pd.concat([
        possession_headline_rows(outcomes(load_first_attempts(con, "is_first_attempt")), "main"),
        possession_headline_rows(outcomes(load_first_attempts(con, "is_first_attempt_no_exclusion")), "no_exclusion")]))
    rankings, shares = ranking_checks(con)

    pass_level.round(6).to_csv(RES_DIR / "robustness_first_pass_pass.csv", index=False)
    possession_level.round(6).to_csv(RES_DIR / "robustness_first_pass_possession.csv", index=False)
    rankings.round(3).to_csv(RES_DIR / "robustness_rankings.csv", index=False)
    shares.round(4).to_csv(RES_DIR / "robustness_team_shares.csv", index=False)

    print("  First-pass exclusion off vs main (pass level)\n", pass_level.round(5).to_string(index=False))
    print("\n  First-pass exclusion off vs main (possession level)\n", possession_level.round(5).to_string(index=False))
    print("\n  Club rankings vs the main sample (Spearman)\n", rankings.round(3).to_string(index=False))


# =============================================================================
# 10. Run
# =============================================================================

# Build everything, from the raw IMPECT data to every figure and results file.
#   (command line: --db PATH to use another database file)
# Returns: nothing.
def run():
    parser = argparse.ArgumentParser(description="Build every figure and results table for report.md.")
    parser.add_argument("--db", type=Path, default=DB_PATH, help="DuckDB database file (default: %(default)s)")
    db_path = parser.parse_args().db.resolve()
    pd.set_option("display.width", 160)
    FIG_DIR.mkdir(exist_ok=True)
    RES_DIR.mkdir(exist_ok=True)
    start = time.time()

    section("1. Settings")
    print(f"  Data:     {DATA_DIR}\n  Database: {db_path}")
    section("2. Load data")
    check_inputs()
    con = connect_database(db_path)
    load_data(con)
    steps = [
        ("3. Build the sample", build_sample),
        ("4. Pressure and build-up choice", pressure_and_choice),
        ("5. Pass value", pass_value_section),
        ("6. Possession outcomes", possession_outcomes_section),
        ("7. Team-level comparison", team_level_section),
        ("8. Goalkeepers and goal kicks", goalkeepers_section),
        ("9. Robustness checks (not cited in the report)", robustness_section),
    ]
    for title, step in steps:
        section(title)
        step(con)
    con.close()
    section("Done")
    print(f"  Finished in {time.time() - start:.0f}s. Outputs in {FIG_DIR} and {RES_DIR}.")


if __name__ == "__main__":
    try:
        run()
    except AnalysisError as e:  # a failed check: show the message, not a traceback
        sys.exit(f"\nanalysis.py stopped.{e}\n")
