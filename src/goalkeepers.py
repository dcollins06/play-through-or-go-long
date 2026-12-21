"""Extension: goalkeeper distribution and goal kicks.

Goalkeeper progression passes: the main-sample rules, goalkeepers only (rob_with_gk in
sql/02_robustness_samples.sql, filtered to is_gk). Goal kicks: sql/03_goal_kicks.sql, short vs
long from IMPECT's previousPassHeight label on the following event (LOW = short, HIGH = long).

Results (aggregated only):
  results/gk_progression_league.csv   Through share, pressed vs not, league-wide
  results/gk_progression_teams.csv    per club: goalkeeper passes, Through share, pressed share,
                                      goalkeeper share of all progression passes
  results/goal_kicks_teams.csv        per club: goal kicks, share short / long
  results/goal_kick_outcomes.csv      shot rate and xG per possession, short vs long goal kicks
  results/goal_kick_within_club.csv   per club: short minus long (shot rate, xG per possession),
                                      plus the goal-kick-weighted average across clubs (95% interval)
Figure:
  figures/goalkeepers.png             goalkeeper share of progression passes, and goal kicks played
                                      long, per club; Bochum highlighted

Usage: python src/goalkeepers.py   (needs prog and possessions from src/build.py)
"""
import os

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from common import (BOC, DB, FIG, IMPECT, INK, MUTED, RES, ROOT, SHORT, Z,
                    gk_share_by_team, pct, prop_ci, style)

BOC_COLOR = "#257de0"   # categorical slot 1; red stays reserved for Leverkusen
OTHER = "#b3b3b3"
N_GOAL_KICKS = 4630
MIN_KICKS = 20  # a club needs this many short AND long goal kicks for the within-club comparison


def with_ci(df, p, n, prefix):
    df[f"ci_low_{prefix}"], df[f"ci_high_{prefix}"] = prop_ci(df[p], df[n])
    return df


def gk_progression(con, names):
    gk = con.execute("SELECT squad_id, pressed, method = 'Through' AS through FROM rob_with_gk WHERE is_gk").df()
    gk["team"] = gk.squad_id.map(names)
    assert gk.team.notna().all() and gk.team.nunique() == 18

    league = gk.assign(context=np.where(gk.pressed, "Pressed", "Not pressed"))
    league = pd.concat([league, gk.assign(context="All")]).groupby("context").agg(
        n=("through", "size"), through_share=("through", "mean")).reindex(["All", "Not pressed", "Pressed"])
    league = with_ci(league.reset_index(), "through_share", "n", "through")

    g = gk.groupby("team")
    teams = pd.DataFrame({
        "n_gk_passes": g.size(), "through_share": g.through.mean(), "pressed_share": g.pressed.mean(),
        "through_unpressed": gk[~gk.pressed].groupby("team").through.mean(),
        "through_pressed": gk[gk.pressed].groupby("team").through.mean(),
    })
    return league, teams


def goal_kicks(con, names):
    cwd = os.getcwd()
    os.chdir(IMPECT)  # SQL read paths are relative to ../impect
    con.execute((ROOT / "sql" / "03_goal_kicks.sql").read_text())
    os.chdir(cwd)
    gk = con.execute("""
        SELECT g.squad_id, g.length, g.by_goalkeeper, s.produced_shot, s.possession_xg,
               s.match_id IS NOT NULL AS has_possession
        FROM goal_kicks g LEFT JOIN possessions s USING (match_id, sequence_index)""").df()
    assert len(gk) == N_GOAL_KICKS, len(gk)
    assert con.execute("SELECT bool_and(own_possession) FROM goal_kicks").fetchone()[0], \
        "every goal kick should start a possession of the kicking team"
    assert gk.has_possession.all()
    gk["team"] = gk.squad_id.map(names)
    lab = gk[gk.length.notna()]

    t = lab.groupby("team").agg(n_labelled=("length", "size"),
                                short_share=("length", lambda s: s.eq("Short").mean()))
    t["long_share"] = 1 - t.short_share
    t.insert(0, "n_goal_kicks", gk.groupby("team").size())
    t = with_ci(t, "long_share", "n_labelled", "long")

    o = lab.groupby("length").agg(n=("produced_shot", "size"), shot_rate=("produced_shot", "mean"),
                                  mean_xg=("possession_xg", "mean"), sd_xg=("possession_xg", "std"))
    o = with_ci(o, "shot_rate", "n", "shot_rate")
    se = o.sd_xg / np.sqrt(o.n)
    o["ci_low_xg"], o["ci_high_xg"] = o.mean_xg - Z * se, o.mean_xg + Z * se
    o = o.drop(columns="sd_xg").reindex(["Short", "Long"]).reset_index()
    return t, o, len(gk) - len(lab), gk.by_goalkeeper.mean(), lab


def within_club(lab):
    """Short minus long goal kicks within each club, then a goal-kick-weighted average across clubs.

    Removes between-club differences (better clubs both play short more and shoot more). Clubs
    with fewer than MIN_KICKS short or long kicks are left out of the average and flagged.
    """
    rows = []
    for team, d in lab.groupby("team"):
        s, l = d[d.length == "Short"], d[d.length == "Long"]
        row = {"team": team, "n_short": len(s), "n_long": len(l)}
        for col, name in [("produced_shot", "shot_rate"), ("possession_xg", "xg")]:
            xs, xl = s[col].astype(float), l[col].astype(float)
            row[f"{name}_short"], row[f"{name}_long"] = xs.mean(), xl.mean()
            row[f"diff_{name}"] = xs.mean() - xl.mean()
            row[f"var_{name}"] = xs.var() / len(xs) + xl.var() / len(xl)
        rows.append(row)
    c = pd.DataFrame(rows).set_index("team")
    c["included"] = (c.n_short >= MIN_KICKS) & (c.n_long >= MIN_KICKS)
    inc = c[c.included]
    w = inc.n_short + inc.n_long
    summary = {"team": "Weighted average (included clubs)", "n_short": inc.n_short.sum(),
               "n_long": inc.n_long.sum(), "included": True, "n_clubs_included": len(inc),
               "n_clubs_too_few": int((~c.included).sum())}
    for name in ("shot_rate", "xg"):
        est = (w * inc[f"diff_{name}"]).sum() / w.sum()
        se = np.sqrt((w ** 2 * inc[f"var_{name}"]).sum()) / w.sum()
        summary.update({f"diff_{name}": est, f"ci_low_{name}": est - Z * se, f"ci_high_{name}": est + Z * se})
    out = pd.concat([c.drop(columns=["var_shot_rate", "var_xg"]).reset_index(), pd.DataFrame([summary])])
    return out, summary


def figure(teams, kicks):
    d = teams.join(kicks).sort_values("gk_share")  # largest at the top of a barh
    share = d.gk_share
    others = share.drop(BOC)
    assert share.idxmax() == BOC and share[BOC] > 1.5 * others.max()
    ratio = share[BOC] / others.max()
    long_rank = d.long_share.rank(ascending=False)[BOC]
    assert 4 <= long_rank <= 15, "subtitle calls Bochum's goal kicks mid-table"

    y = np.arange(len(d))
    colors = [BOC_COLOR if t == BOC else OTHER for t in d.index]
    fig, axes = plt.subplots(1, 2, figsize=(9.0, 6.8), sharey=True)
    panels = [
        (axes[0], "gk_share", None, "Goalkeepers' share of progression passes"),
        (axes[1], "long_share", ("ci_low_long", "ci_high_long"), "Goal kicks played long (95% interval)"),
    ]
    for ax, col, ci, title in panels:
        ax.barh(y, d[col], height=0.68, color=colors, zorder=2)
        if ci:
            ax.errorbar(d[col], y, xerr=[d[col] - d[ci[0]], d[ci[1]] - d[col]], fmt="none",
                        ecolor="#6b6b6b", elinewidth=0.8, capsize=2, zorder=3)
        b = list(d.index).index(BOC)
        x_lbl = (d[ci[1]].iloc[b] if ci else d[col].iloc[b]) + 0.015
        ax.text(x_lbl, b, f"{d[col].iloc[b]:.0%}", va="center",
                fontsize=8.5, fontweight="bold", color=INK)
        style(ax)
        ax.grid(axis="y", visible=False)
        pct(ax, "x")
        ax.set_xlim(0, 1)
        ax.set_title(title, loc="left", fontsize=10, color=INK)
    axes[0].set_yticks(y, [SHORT[t] for t in d.index])
    axes[0].tick_params(axis="y", length=0)
    for lbl in axes[0].get_yticklabels():
        if lbl.get_text() == SHORT[BOC]:
            lbl.set_fontweight("bold")
            lbl.set_color(BOC_COLOR)

    fig.suptitle(f"Bochum's goalkeepers play {share[BOC]:.0%} of its progression passes, "
                 f"{ratio:.1f}x any other club", x=0.01, ha="left", fontsize=12, fontweight="bold", color=INK)
    long_rank = int(d.long_share.rank(ascending=False)[BOC])
    fig.text(0.01, 0.925, f"Bochum's goal kicks are mid-table ({long_rank} of {len(d)} for going long), so the "
             "keeper's role is in open play.\nProgression passes: open-play passes out of the defensive third "
             "(main-sample rules, goalkeepers included).\nGoal kicks: short or long from IMPECT's pass-height "
             "label. Clubs ordered by goalkeeper share.", fontsize=8.5, color=MUTED, va="top", linespacing=1.4)
    fig.text(0.01, 0.01, "Data: IMPECT open data, Bundesliga 2023/24.", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.85))
    fig.savefig(FIG / "goalkeepers.png", dpi=200)
    plt.close(fig)


def main():
    con = duckdb.connect(str(DB), read_only=True)
    names = dict(con.execute("SELECT DISTINCT squad_id, squad_name FROM prog").fetchall())
    share = gk_share_by_team(con)  # also loads rob_with_gk
    league, teams = gk_progression(con, names)
    teams["gk_share"] = share
    kicks, outcomes, n_unlabelled, kick_by_gk, lab = goal_kicks(con, names)
    wc, wc_sum = within_club(lab)
    con.close()

    figure(teams, kicks)
    league.round(4).to_csv(RES / "gk_progression_league.csv", index=False)
    teams.sort_values("gk_share", ascending=False).round(4).reset_index(names="team") \
        .to_csv(RES / "gk_progression_teams.csv", index=False)
    kicks.sort_values("long_share", ascending=False).round(4).reset_index(names="team") \
        .to_csv(RES / "goal_kicks_teams.csv", index=False)
    outcomes.round(5).to_csv(RES / "goal_kick_outcomes.csv", index=False)
    wc.round(5).to_csv(RES / "goal_kick_within_club.csv", index=False)

    pd.set_option("display.width", 160)
    print("Goalkeeper progression passes, league\n", league.round(3).to_string(index=False))
    print("\nGoalkeeper progression passes, per club\n",
          teams.sort_values("gk_share", ascending=False).round(3).to_string())
    print(f"\nGoal kicks: {N_GOAL_KICKS} total, {n_unlabelled} without a height label (excluded); "
          f"{kick_by_gk:.1%} taken by a goalkeeper")
    print(kicks.sort_values("long_share", ascending=False)[["n_goal_kicks", "n_labelled", "short_share", "long_share"]]
          .round(3).to_string())
    print("\nGoal-kick possessions, short vs long\n", outcomes.round(4).to_string(index=False))
    print(f"\nWithin-club, short minus long (clubs with >= {MIN_KICKS} short and long kicks)\n",
          wc.drop(columns=["n_clubs_included", "n_clubs_too_few"]).round(4).to_string(index=False))
    print(f"\nIncluded {wc_sum['n_clubs_included']} clubs; {wc_sum['n_clubs_too_few']} with too few short or long kicks")
    for name in ("shot_rate", "xg"):
        print(f"  {name}: {wc_sum[f'diff_{name}']:+.4f} (95% {wc_sum[f'ci_low_{name}']:+.4f} to "
              f"{wc_sum[f'ci_high_{name}']:+.4f})")


if __name__ == "__main__":
    main()
