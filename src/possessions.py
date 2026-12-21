"""Part 2a (possession level): outcomes of possessions classified by their first
progression attempt, and the three-panel value/outcome figure.

Results (aggregated only):
  results/possession_outcomes.csv      shot rate, xG per possession, xG per shot-producing
                                       possession, by method x pressed
  results/robustness_transitions_possession.csv   possession-level headline numbers,
                                       main vs transitions included
Figure:
  figures/value_outcomes.png           net value per pass | shot rate | xG per possession

Usage: python src/possessions.py   (needs prog and possessions from src/build.py; the
figure's pass-value panel is computed here with value.pass_value, not read from a file)
"""
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from value import pass_value

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT.parent / "impect" / "impect.duckdb"
FIG, RES = ROOT / "figures", ROOT / "results"
Z = 1.96
KEYS = ["method", "pressed"]

COLORS = {"Through": "#257de0", "Over": "#f47230"}  # categorical slots 1, 2
INK, MUTED, GRID, AXIS = "#111111", "#6b6b6b", "#e7e7e7", "#c2c2c2"


def load(con, flag):
    df = con.execute(f"""
        SELECT p.method, p.pressed, s.produced_shot, s.possession_xg
        FROM prog p JOIN possessions s USING (match_id, sequence_index)
        WHERE p.{flag}""").df()
    n_first = con.execute(f"SELECT COUNT(*) FROM prog WHERE {flag}").fetchone()[0]
    assert len(df) == n_first, "every first attempt must join to one possession"
    assert df.possession_xg.notna().all() and df.produced_shot.notna().all()
    return df


def outcomes(df):
    out = df.groupby(KEYS).agg(
        n=("produced_shot", "size"), shot_rate=("produced_shot", "mean"),
        mean_xg=("possession_xg", "mean"), sd_xg=("possession_xg", "std"),
        n_shot_poss=("produced_shot", "sum"),
    ).reset_index()
    out["xg_per_shot_poss"] = (df[df.produced_shot].groupby(KEYS).possession_xg.mean()
                               .reindex(pd.MultiIndex.from_frame(out[KEYS])).to_numpy())
    out["se_shot_rate"] = np.sqrt(out.shot_rate * (1 - out.shot_rate) / out.n)
    out["se_xg"] = out.sd_xg / np.sqrt(out.n)
    for m in ("shot_rate", "xg"):
        col = "shot_rate" if m == "shot_rate" else "mean_xg"
        out[f"ci_low_{m}"] = out[col] - Z * out[f"se_{m}"]
        out[f"ci_high_{m}"] = out[col] + Z * out[f"se_{m}"]
    # decomposition: mean xG = shot rate x xG per shot-producing possession
    assert np.allclose(out.mean_xg, out.shot_rate * out.xg_per_shot_poss)
    return out.drop(columns="sd_xg")


def headline_rows(o, sample):
    rows = []
    for _, r in o.iterrows():
        for metric, col in [("shot_rate", "shot_rate"), ("mean_xg", "mean_xg"),
                            ("xg_per_shot_poss", "xg_per_shot_poss")]:
            rows.append({"metric": metric, "method": r.method, "pressed": str(r.pressed),
                         "value": r[col], "n": r.n, "sample": sample})
    return pd.DataFrame(rows)


def through_beats_over(o, low, high):
    """Through's interval lies entirely above Over's in both contexts."""
    w = o.set_index(KEYS)
    return all(w.loc[("Through", p), low] > w.loc[("Over", p), high] for p in (False, True))


def figure(pv, o):
    assert through_beats_over(o, "ci_low_shot_rate", "ci_high_shot_rate")
    assert through_beats_over(o, "ci_low_xg", "ci_high_xg")

    panels = [
        ("Net value per pass", pv, "mean_net", "ci_low", "ci_high", None),
        ("Shot rate", o, "shot_rate", "ci_low_shot_rate", "ci_high_shot_rate", "pct"),
        ("xG per possession", o, "mean_xg", "ci_low_xg", "ci_high_xg", None),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(9.5, 4.2))
    width, gap = 0.36, 0.02
    for ax, (title, d, col, lo, hi, fmt) in zip(axes, panels):
        for i, method in enumerate(["Over", "Through"]):
            dm = d[d.method == method].set_index("pressed").reindex([False, True])
            x = np.arange(2) + (i - 0.5) * (width + gap)
            ax.bar(x, dm[col], width=width, color=COLORS[method], label=method, zorder=2)
            ax.errorbar(x, dm[col], yerr=[dm[col] - dm[lo], dm[hi] - dm[col]], fmt="none",
                        ecolor=INK, elinewidth=1.0, capsize=3, zorder=3)
        ax.set_xticks([0, 1], ["Not pressed", "Pressed"])
        ax.set_title(title, loc="left", fontsize=10, color=INK)
        ax.set_ylim(0, None)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color(AXIS)
        ax.tick_params(colors=MUTED, labelcolor=INK, labelsize=8.5)
        ax.grid(axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        if fmt == "pct":
            ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        else:
            ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.4f"))
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=8.5, ncols=2, loc="upper right",
               bbox_to_anchor=(0.99, 0.905), title="Method", title_fontsize=8.5)
    fig.suptitle("Possessions that start by playing through produce more shots and more xG",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.text(0.01, 0.88, "Means with 95% intervals. Panel scales and units differ: compare bars "
             "within a panel, not across panels.", fontsize=8.5, color=MUTED)
    fig.text(0.01, 0.01, "Left: all progression passes. Middle and right: possessions, classified by "
             "their first progression attempt. Data: IMPECT open data, Bundesliga 2023/24.",
             fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 0.86))
    fig.savefig(FIG / "value_outcomes.png", dpi=200)
    plt.close(fig)


def main():
    con = duckdb.connect(str(DB), read_only=True)
    main_df = load(con, "is_first_attempt")
    trans_df = load(con, "is_first_attempt_incl_transition")
    pv = pass_value(con.execute(
        "SELECT method, pressed, value_for, value_against, value_net FROM prog WHERE NOT is_transition").df())
    con.close()

    o = outcomes(main_df)
    o_tr = outcomes(trans_df)
    poss = pd.concat([headline_rows(o, "main"), headline_rows(o_tr, "incl_transitions")])
    poss = poss.pivot_table(index=["metric", "method", "pressed"], columns="sample",
                            values=["value", "n"], aggfunc="first")
    poss.columns = [f"{v}_{s}" for v, s in poss.columns]
    poss = poss.reset_index()[["metric", "method", "pressed", "value_main", "value_incl_transitions",
                               "n_main", "n_incl_transitions"]]

    figure(pv, o)
    o.round(6).to_csv(RES / "possession_outcomes.csv", index=False)
    poss.round(6).to_csv(RES / "robustness_transitions_possession.csv", index=False)

    pd.set_option("display.width", 160)
    print("Possession outcomes by first progression attempt (main sample)\n",
          o[["method", "pressed", "n", "n_shot_poss", "shot_rate", "ci_low_shot_rate", "ci_high_shot_rate",
             "mean_xg", "ci_low_xg", "ci_high_xg", "xg_per_shot_poss"]].round(4).to_string(index=False))
    print("\nTransitions comparison (possession level)\n",
          poss.round(5).to_string(index=False))


if __name__ == "__main__":
    main()
