"""Shared paths, constants and helpers for the analysis scripts."""
import os
from pathlib import Path

import matplotlib
import matplotlib.ticker
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IMPECT = ROOT.parent / "impect"
# Database path: ../impect/impect.duckdb unless IMPECT_DB is set (run.py --db sets it).
DB = Path(os.environ.get("IMPECT_DB", IMPECT / "impect.duckdb"))
FIG, RES = ROOT / "figures", ROOT / "results"

Z = 1.96
HIGHLIGHT = "#c8102e"   # Leverkusen
POINT = "#595959"
INK = "#111111"
MUTED = "#6b6b6b"
GRID = "#e6e6e6"

ABBREV = {
    "Bayer 04 Leverkusen": "LEV", "FC Bayern München": "FCB", "VfB Stuttgart": "VFB",
    "Borussia Dortmund": "BVB", "RasenBallsport Leipzig": "RBL", "Eintracht Frankfurt": "SGE",
    "TSG 1899 Hoffenheim": "TSG", "SC Freiburg": "SCF", "FC Augsburg": "FCA",
    "VfL Wolfsburg": "WOB", "1. FSV Mainz 05": "M05", "Borussia Mönchengladbach": "BMG",
    "SV Werder Bremen": "SVW", "1. FC Union Berlin": "FCU", "1. FC Heidenheim 1846": "FCH",
    "VfL Bochum": "BOC", "SV Darmstadt 98": "D98", "1. FC Köln": "KOE",
}
LEV, BAY, BOC = "Bayer 04 Leverkusen", "FC Bayern München", "VfL Bochum"


def prop_ci(p, n):
    se = np.sqrt(p * (1 - p) / n)
    return p - Z * se, p + Z * se


def spearman(a, b):
    """Spearman rho without scipy: Pearson correlation of average ranks."""
    return float(np.corrcoef(pd.Series(a).rank(), pd.Series(b).rank())[0, 1])


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(MUTED)
    ax.tick_params(colors=MUTED, labelcolor=INK, labelsize=9)
    ax.grid(color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)


def pct(ax, axis="y"):
    fmt = matplotlib.ticker.PercentFormatter(1.0, decimals=0)
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)

SHORT = {
    "Bayer 04 Leverkusen": "Leverkusen", "FC Bayern München": "Bayern Munich", "VfB Stuttgart": "Stuttgart",
    "Borussia Dortmund": "Dortmund", "RasenBallsport Leipzig": "RB Leipzig", "Eintracht Frankfurt": "Frankfurt",
    "TSG 1899 Hoffenheim": "Hoffenheim", "SC Freiburg": "Freiburg", "FC Augsburg": "Augsburg",
    "VfL Wolfsburg": "Wolfsburg", "1. FSV Mainz 05": "Mainz", "Borussia Mönchengladbach": "Gladbach",
    "SV Werder Bremen": "Werder Bremen", "1. FC Union Berlin": "Union Berlin", "1. FC Heidenheim 1846": "Heidenheim",
    "VfL Bochum": "Bochum", "SV Darmstadt 98": "Darmstadt", "1. FC Köln": "Köln",
}


def team_table(df):
    g = df.groupby(["team", "pressed"])["through"].agg(["size", "mean"]).unstack("pressed")
    t = pd.DataFrame({
        "n_unpressed": g[("size", False)], "through_unpressed": g[("mean", False)],
        "n_pressed": g[("size", True)], "through_pressed": g[("mean", True)],
        "through_overall": df.groupby("team")["through"].mean(),
        "n": df.groupby("team").size(),
    })
    t["drop_pts"] = 100 * (t.through_unpressed - t.through_pressed)
    for side in ("unpressed", "pressed"):
        t[f"ci_low_{side}"], t[f"ci_high_{side}"] = prop_ci(t[f"through_{side}"], t[f"n_{side}"])
    return t



def gk_share_by_team(con):
    """Share of each team's progression passes played by goalkeepers, on the main-sample
    filters except the goalkeeper rule (rob_with_gk). Used for the Bochum footnote."""
    if not con.execute("SELECT COUNT(*) FROM duckdb_tables() WHERE table_name = 'rob_with_gk'").fetchone()[0]:
        cwd = os.getcwd()
        os.chdir(IMPECT)  # SQL read paths are relative to ../impect
        con.execute((ROOT / "sql" / "02_robustness_samples.sql").read_text())
        os.chdir(cwd)
    return con.execute("""
        SELECT s.squad_name AS team, AVG(COALESCE(r.is_gk, false)::INT) AS gk_share
        FROM rob_with_gk r JOIN (SELECT DISTINCT squad_id, squad_name FROM prog) s USING (squad_id)
        GROUP BY 1""").df().set_index("team").gk_share
