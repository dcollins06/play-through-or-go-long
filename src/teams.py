"""Part 2b (team level): do clubs that play through more under pressure get better possessions?

Uses possessions whose first progression attempt was pressed (main sample). For each club:
share played Through, shot rate, xG per possession.

Results (aggregated only):
  results/team_outcomes.csv               per-club values with 95% intervals
  results/team_outcome_correlations.csv   Pearson r and p (all clubs, and without Leverkusen
                                          and Bayern), plus Spearman rho
Figure:
  figures/team_outcomes.png

Usage: python src/teams.py   (needs prog and possessions from src/build.py)
"""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from common import (SHORT, BAY, BOC, FIG, HIGHLIGHT, IMPECT, INK, LEV, MUTED, POINT, RES, Z,
                      gk_share_by_team, pct, prop_ci, style)

OUTCOMES = {"shot_rate": "Shot rate", "mean_xg": "xG per possession"}


def team_outcomes(con):
    df = con.execute("""
        SELECT p.squad_name AS team, p.method = 'Through' AS through,
               s.produced_shot, s.possession_xg
        FROM prog p JOIN possessions s USING (match_id, sequence_index)
        WHERE p.is_first_attempt AND p.pressed""").df()
    n_first = con.execute("SELECT COUNT(*) FROM prog WHERE is_first_attempt AND pressed").fetchone()[0]
    assert len(df) == n_first and df.team.nunique() == 18
    g = df.groupby("team")
    t = pd.DataFrame({
        "n": g.size(), "through_share": g.through.mean(),
        "shot_rate": g.produced_shot.mean(), "mean_xg": g.possession_xg.mean(),
        "se_xg": g.possession_xg.std() / np.sqrt(g.size()),
    })
    t["ci_low_through"], t["ci_high_through"] = prop_ci(t.through_share, t.n)
    t["ci_low_shot_rate"], t["ci_high_shot_rate"] = prop_ci(t.shot_rate, t.n)
    t["ci_low_mean_xg"], t["ci_high_mean_xg"] = t.mean_xg - Z * t.se_xg, t.mean_xg + Z * t.se_xg
    return t.drop(columns="se_xg")


def correlations(t):
    rows = []
    rest = t.drop(index=[LEV, BAY])
    for col in OUTCOMES:
        r, p = stats.pearsonr(t.through_share, t[col])
        r16, p16 = stats.pearsonr(rest.through_share, rest[col])
        rho, prho = stats.spearmanr(t.through_share, t[col])
        rows.append({"outcome": col, "n_teams": len(t), "pearson_r": r, "pearson_p": p,
                     "pearson_r_without_lev_bay": r16, "pearson_p_without_lev_bay": p16,
                     "spearman_rho": rho, "spearman_p": prho})
    return pd.DataFrame(rows).set_index("outcome")


def fmt_p(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def figure(t, c, boc_note):
    # Title claim: both all-club correlations are positive and significant at 5%.
    assert (c.pearson_r > 0).all() and (c.pearson_p < 0.05).all()
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 5.4))
    for ax, (col, label) in zip(axes, OUTCOMES.items()):
        for team, r in t.iterrows():
            is_lev = team == LEV
            ax.errorbar(r.through_share, r[col],
                        xerr=[[r.through_share - r.ci_low_through], [r.ci_high_through - r.through_share]],
                        yerr=[[r[col] - r[f"ci_low_{col}"]], [r[f"ci_high_{col}"] - r[col]]],
                        fmt="o", color=HIGHLIGHT if is_lev else POINT, alpha=0.95 if is_lev else 0.75,
                        markersize=8 if is_lev else 5.5, markeredgecolor="white", markeredgewidth=1.0,
                        elinewidth=0.9, ecolor=HIGHLIGHT if is_lev else "#a6a6a6", capsize=0,
                        zorder=4 if is_lev else 3)
        for team, dx, dy, w in [(LEV, -10, -16, "bold"), (BAY, -10, 6, "normal")]:
            ax.annotate(SHORT[team], (t.through_share[team], t[col][team]), xytext=(dx, dy),
                        textcoords="offset points", ha="right", fontsize=8.5, fontweight=w, color=INK)
        row = c.loc[col]
        ax.text(0.03, 0.97, f"All clubs: r = {row.pearson_r:.2f}, {fmt_p(row.pearson_p)}\n"
                f"Without Leverkusen and Bayern: r = {row.pearson_r_without_lev_bay:.2f}, "
                f"{fmt_p(row.pearson_p_without_lev_bay)}",
                transform=ax.transAxes, va="top", fontsize=8, color=INK, linespacing=1.5)
        style(ax)
        pct(ax, "x")
        if col == "shot_rate":
            pct(ax, "y")
        else:
            ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.3f"))
        ax.set_ylim(0, None)
        ax.set_title(label, loc="left", fontsize=10, color=INK)
        ax.set_xlabel("Share of pressed possessions first played through", fontsize=9, color=INK)
    fig.suptitle(headline(c), x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    fig.text(0.01, 0.855, "One point per club, possessions whose first progression attempt was pressed; "
             "95% intervals; Pearson correlations", fontsize=8.5, color=MUTED)
    fig.text(0.01, 0.01, boc_note + "\nAssociations across 18 clubs, not effects. "
             "Data: IMPECT open data, Bundesliga 2023/24.", fontsize=7.5, color=MUTED, linespacing=1.4)
    fig.tight_layout(rect=(0, 0.07, 1, 0.86))
    fig.savefig(FIG / "team_outcomes.png", dpi=200)
    plt.close(fig)


def headline(c):
    """Title: say whether the link survives without the two outliers."""
    holds = c.pearson_p_without_lev_bay < 0.05
    if holds.all():
        return "Clubs that play through more under pressure get more shots and xG"
    if holds["shot_rate"] and not holds["mean_xg"]:
        return "Clubs that play through more when pressed shoot more;\nthe xG link rests on Leverkusen and Bayern"
    return "The link between playing through and chances rests largely on Leverkusen and Bayern"


def main():
    con = duckdb.connect(str(IMPECT / "impect.duckdb"), read_only=True)
    t = team_outcomes(con)
    gk = gk_share_by_team(con)
    con.close()
    c = correlations(t)

    others = t.n.drop(BOC)
    assert t.n.idxmin() == BOC, "footnote claims Bochum has the fewest pressed possessions"
    boc_note = (f"Bochum: goalkeepers play {gk[BOC]:.0%} of its progression passes and are excluded, so its point "
                f"rests on {t.n[BOC]} pressed possessions ({others.min()}–{others.max()} for other clubs).")

    figure(t, c, boc_note)
    t.round(5).reset_index().rename(columns={"index": "team"}).sort_values("through_share", ascending=False) \
        .to_csv(RES / "team_outcomes.csv", index=False)
    c.round(5).reset_index().to_csv(RES / "team_outcome_correlations.csv", index=False)

    pd.set_option("display.width", 160)
    print("Team outcomes, pressed first attempts\n",
          t.sort_values("through_share", ascending=False)[["n", "through_share", "shot_rate", "mean_xg"]]
          .round(4).to_string())
    print("\nCorrelations\n", c.round(4).to_string())
    print("\nBochum footnote:", boc_note)


if __name__ == "__main__":
    main()
