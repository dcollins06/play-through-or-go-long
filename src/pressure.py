"""Part 1: pressure vs choice of progression method.

Figures:
  figures/pressure_levels.png  league Through share at each pressure level (0-50)
  figures/team_pressure.png    team Through share, unpressured vs pressed
Results (aggregated only):
  results/pressure_levels.csv, results/team_pressure.csv,
  results/robustness_rankings.csv, results/robustness_team_shares.csv

Usage: python src/pressure.py   (needs prog from src/build.py)
"""
import os
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IMPECT = ROOT.parent / "impect"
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


# ---------------------------------------------------------------- data
def load(con):
    main = con.execute("""
        SELECT squad_name AS team, match_id, pressure, pressed, method = 'Through' AS through
        FROM prog WHERE NOT is_transition""").df()
    assert len(main) == 12889, len(main)
    assert main["team"].nunique() == 18 and set(main["team"]) == set(ABBREV)
    return main


def pressure_levels(main):
    lv = main.assign(level=np.where(main.pressure >= 60, "60+", main.pressure.astype(int).astype(str)))
    out = lv.groupby("level", sort=False).agg(n=("through", "size"), through_share=("through", "mean"))
    out = out.reindex(["0", "10", "20", "30", "40", "50", "60+"]).reset_index()
    out["ci_low"], out["ci_high"] = prop_ci(out.through_share, out.n)
    assert out.n.sum() == len(main)
    return out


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


# ---------------------------------------------------------------- figures
def fig_pressure_levels(lv):
    plot = lv[lv.level != "60+"].reset_index(drop=True)
    x = plot.level.astype(int).to_numpy()
    p = plot.through_share.to_numpy()
    steps = -np.diff(p)
    # Title claim: the first step (0 -> 10) is the largest single drop.
    assert steps[0] == steps.max() and steps[0] > 2 * steps[1:].max(), steps

    fig, ax = plt.subplots(figsize=(6.5, 4.6))
    ax.plot(x, p, color=POINT, linewidth=1.2, zorder=2)
    ax.errorbar(x, p, yerr=[p - plot.ci_low, plot.ci_high - p], fmt="o", color=POINT,
                markersize=6, markeredgecolor="white", markeredgewidth=1.2,
                elinewidth=1.2, capsize=3, zorder=3)
    for xi, n in zip(x, plot.n):  # pass counts in a row above the x-axis
        ax.text(xi, 0.315, f"n = {n:,}", ha="center", va="bottom", fontsize=8, color=MUTED)
    style(ax)
    pct(ax)
    ax.set_xticks(x)
    ax.set_ylim(0.3, 0.9)
    ax.set_xlim(-5, 55)
    ax.set_xlabel("IMPECT pressure value on the passer", fontsize=9.5, color=INK)
    ax.set_ylabel("Share of progression passes played through", fontsize=9.5, color=INK)
    ax.set_title("The first sign of pressure brings the biggest shift to going long",
                 loc="left", fontsize=11.5, fontweight="bold", color=INK, pad=34)
    ax.text(0, 1.03, "Bundesliga 2023/24, outfield open-play passes out of the defensive third,\n"
            "with 95% intervals", transform=ax.transAxes, fontsize=8.5, color=MUTED, va="bottom")
    n60 = int(lv.loc[lv.level == "60+", "n"].iloc[0])
    s60 = float(lv.loc[lv.level == "60+", "through_share"].iloc[0])
    fig.text(0.02, 0.015,
             f"Not shown: {n60} passes at pressure 60+ ({n60 / lv.n.sum():.1%} of the sample; "
             f"{s60:.0%} through). Data: IMPECT open data.",
             fontsize=7.5, color=MUTED, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIG / "pressure_levels.png", dpi=200)
    plt.close(fig)


def fig_team(t, boc_note):
    assert (t.through_pressed < t.through_unpressed).all(), "title claim needs every team below the diagonal"
    fig, ax = plt.subplots(figsize=(6.5, 6.6))
    lo, hi = 0.30, 1.00
    ax.plot([lo, hi], [lo, hi], linestyle="--", color="#bfbfbf", linewidth=0.8, zorder=1)
    for team, r in t.iterrows():
        is_lev = team == LEV
        c = HIGHLIGHT if is_lev else POINT
        ax.errorbar(r.through_unpressed, r.through_pressed,
                    xerr=[[r.through_unpressed - r.ci_low_unpressed], [r.ci_high_unpressed - r.through_unpressed]],
                    yerr=[[r.through_pressed - r.ci_low_pressed], [r.ci_high_pressed - r.through_pressed]],
                    fmt="o", color=c, alpha=0.95 if is_lev else 0.75,
                    markersize=8 if is_lev else 5.5, markeredgecolor="white", markeredgewidth=1.0,
                    elinewidth=0.9, ecolor=c if is_lev else "#a6a6a6", capsize=0,
                    zorder=4 if is_lev else 3)
    for team, dx, dy, w in [(LEV, -10, 8, "bold"), (BAY, -8, -14, "normal")]:
        r = t.loc[team]
        ax.annotate(team.replace("FC Bayern München", "Bayern Munich").replace("Bayer 04 ", ""),
                    (r.through_unpressed, r.through_pressed), xytext=(dx, dy), textcoords="offset points",
                    ha="right" if dx < 0 else "left", fontsize=9, fontweight=w, color=INK)
    ax.text(0.63, 0.635, "no change", rotation=45, rotation_mode="anchor", fontsize=7.5,
            color=MUTED, ha="left", va="bottom")
    style(ax)
    pct(ax, "x")
    pct(ax, "y")
    ax.set_xlim(0.60, hi)
    ax.set_ylim(lo, 0.85)
    ax.set_aspect("equal")
    ax.set_xlabel("Through share, unpressured (pressure = 0)", fontsize=9.5, color=INK)
    ax.set_ylabel("Through share, pressed (pressure > 0)", fontsize=9.5, color=INK)
    ax.set_title(f"All {len(t)} clubs play through less often when pressed",
                 loc="left", fontsize=11.5, fontweight="bold", color=INK, pad=22)
    ax.text(0, 1.03, "One point per club, with 95% intervals on both axes; Leverkusen in red",
            transform=ax.transAxes, fontsize=8.5, color=MUTED)
    fig.text(0.02, 0.012, boc_note + "\nData: IMPECT open data, Bundesliga 2023/24.",
             fontsize=7.5, color=MUTED, ha="left", va="bottom", linespacing=1.4)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(FIG / "team_pressure.png", dpi=200)
    plt.close(fig)


# ---------------------------------------------------------------- robustness
def robustness(con, main_t):
    con.execute((ROOT / "sql" / "02_robustness_samples.sql").read_text())
    names = dict(con.execute("SELECT DISTINCT squad_id, squad_name FROM prog").fetchall())
    gk = con.execute("SELECT * FROM rob_with_gk").df()
    # Same filters as the main sample apart from the goalkeeper rule.
    assert (~gk.is_gk.fillna(False)).sum() == main_t.n.sum(), "with-GK sample does not nest the main sample"
    samples = {"tighter_zone": con.execute("SELECT * FROM rob_tight").df(), "goalkeepers_included": gk}

    rows, shares = [], []
    for name, s in samples.items():
        s = s.assign(team=s.squad_id.map(names), through=s.method.eq("Through"))
        assert s.team.notna().all()
        t = team_table(s)
        assert t.n_pressed.min() > 0 and t.n_unpressed.min() > 0
        rows.append({
            "check": name, "n_passes": len(s), "n_teams": len(t),
            "spearman_overall": spearman(main_t.through_overall, t.through_overall.reindex(main_t.index)),
            "spearman_pressed": spearman(main_t.through_pressed, t.through_pressed.reindex(main_t.index)),
            "spearman_unpressed": spearman(main_t.through_unpressed, t.through_unpressed.reindex(main_t.index)),
        })
        shares.append(t[["n", "through_overall", "through_unpressed", "through_pressed"]]
                      .reset_index().assign(sample=name))
    shares.append(main_t[["n", "through_overall", "through_unpressed", "through_pressed"]]
                  .reset_index().assign(sample="main"))
    return pd.DataFrame(rows), pd.concat(shares), gk


# ---------------------------------------------------------------- main
def main():
    os.chdir(IMPECT)  # SQL read paths are relative to ../impect
    con = duckdb.connect(str(IMPECT / "impect.duckdb"), read_only=True)
    FIG.mkdir(exist_ok=True)
    RES.mkdir(exist_ok=True)

    df = load(con)
    lv = pressure_levels(df)
    t = team_table(df)
    rob, rob_shares, gk = robustness(con, t)

    # Bochum footnote, computed
    matches = df.groupby("team").match_id.nunique()
    per_match = t.n / matches
    gk_share = gk.assign(team=gk.squad_id.map(dict(con.execute(
        "SELECT DISTINCT squad_id, squad_name FROM prog").fetchall()))).groupby("team").is_gk.mean()
    others = per_match.drop(BOC)
    boc_note = (f"Bochum: goalkeepers play {gk_share[BOC]:.0%} of its progression passes and are excluded, "
                f"leaving\n{t.n[BOC]} passes ({per_match[BOC]:.1f} per match vs "
                f"{others.min():.0f}–{others.max():.0f} for other clubs), so its intervals are the widest.")
    ci_w = pd.DataFrame({s: t[f"ci_high_{s}"] - t[f"ci_low_{s}"] for s in ("unpressed", "pressed")})
    assert (ci_w.idxmax() == BOC).all(), "footnote claims Bochum has the widest intervals"
    assert per_match.idxmin() == BOC

    fig_pressure_levels(lv)
    fig_team(t, boc_note)

    lv.round(4).to_csv(RES / "pressure_levels.csv", index=False)
    (t.assign(abbrev=t.index.map(ABBREV), matches=matches)
      .reset_index().rename(columns={"index": "team"})
      .sort_values("through_pressed", ascending=False).round(4)
      .to_csv(RES / "team_pressure.csv", index=False))
    rob.round(3).to_csv(RES / "robustness_rankings.csv", index=False)
    rob_shares.round(4).to_csv(RES / "robustness_team_shares.csv", index=False)

    pd.set_option("display.width", 140)
    print("Pressure levels\n", lv.round(3).to_string(index=False))
    print("\nTeams (sorted by pressed share)\n",
          t.sort_values("through_pressed", ascending=False)
           [["n_unpressed", "through_unpressed", "n_pressed", "through_pressed", "drop_pts"]].round(3).to_string())
    print("\nRobustness (Spearman vs main ranking)\n", rob.round(3).to_string(index=False))
    print("\nBochum footnote:", boc_note.replace("\n", " "))
    con.close()


if __name__ == "__main__":
    main()
