"""Part 2b: final 2023/24 standings from the match results, and pressed Through share by table position.

Results (aggregated only):
  results/standings.csv           final table (W/D/L, goals, points) with Through shares
  results/table_correlation.csv   Spearman correlation, final position vs pressed Through share
                                  (all clubs, and without Leverkusen and Bayern)
Figure:
  figures/table_dumbbell.png      one row per club in table order: unpressured (hollow) and
                                  pressed (filled, 95% interval) Through share

Usage: python src/table.py   (needs prog from src/build.py)
"""
import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from common import (SHORT, BAY, BOC, FIG, HIGHLIGHT, IMPECT, INK, LEV, MUTED, POINT, RES,
                      gk_share_by_team, pct, style, team_table)



def standings(con):
    matches = str(IMPECT / "data" / "matches" / "*.json")
    m = con.execute(f"""
        SELECT id AS match_id, homeSquadId AS home, awaySquadId AS away,
               goals.home.fulltime AS hg, goals.away.fulltime AS ag
        FROM read_json('{matches}', format = 'array', union_by_name = true)""").df()
    assert len(m) == 306 and m.match_id.is_unique and m[["hg", "ag"]].notna().all().all()
    names = dict(con.execute(f"""SELECT DISTINCT id, name FROM read_json(
        '{IMPECT / "data" / "squads" / "*.json"}', format = 'array')""").fetchall())

    side = lambda team, gf, ga: pd.DataFrame({"team": m[team].map(names), "gf": m[gf], "ga": m[ga]})
    rows = pd.concat([side("home", "hg", "ag"), side("away", "ag", "hg")])
    rows["w"], rows["d"], rows["l"] = rows.gf > rows.ga, rows.gf == rows.ga, rows.gf < rows.ga
    t = rows.groupby("team").agg(played=("gf", "size"), won=("w", "sum"), drawn=("d", "sum"),
                                 lost=("l", "sum"), goals_for=("gf", "sum"), goals_against=("ga", "sum"))
    t["goal_diff"] = t.goals_for - t.goals_against
    t["points"] = 3 * t.won + t.drawn
    # Bundesliga order: points, then goal difference, then goals scored.
    t = t.sort_values(["points", "goal_diff", "goals_for"], ascending=False)
    t.insert(0, "position", np.arange(1, len(t) + 1))

    assert len(t) == 18 and (t.played == 34).all()
    lev = t.loc[LEV]
    assert lev.position == 1 and lev.points == 90 and (lev.won, lev.drawn, lev.lost) == (28, 6, 0)
    assert t.points.sum() == 3 * (t.won.sum()) + t.drawn.sum() and t.goal_diff.sum() == 0
    return t


def figure(st, rho, p, boc_note):
    d = st.sort_values("position")
    y = np.arange(len(d))[::-1]  # position 1 at the top
    fig, ax = plt.subplots(figsize=(7.0, 8.0))
    for yi, (team, r) in zip(y, d.iterrows()):
        c = HIGHLIGHT if team == LEV else POINT
        ax.plot([r.through_pressed, r.through_unpressed], [yi, yi], color=c, linewidth=1.2,
                alpha=0.9 if team == LEV else 0.55, zorder=2)
        ax.errorbar(r.through_pressed, yi,
                    xerr=[[r.through_pressed - r.ci_low_pressed], [r.ci_high_pressed - r.through_pressed]],
                    fmt="none", ecolor=c, elinewidth=0.9, capsize=2.5, alpha=0.8, zorder=2)
        ax.plot(r.through_pressed, yi, "o", color=c, markersize=7, markeredgecolor="white",
                markeredgewidth=1.0, zorder=4)
        ax.plot(r.through_unpressed, yi, "o", markerfacecolor="white", markeredgecolor=c,
                markeredgewidth=1.4, markersize=7, zorder=4)
    ax.set_yticks(y, [f"{int(r.position):>2}  {SHORT[t]}" for t, r in d.iterrows()])
    for lbl, team in zip(ax.get_yticklabels(), d.index):
        if team == LEV:
            lbl.set_color(HIGHLIGHT)
            lbl.set_fontweight("bold")
    style(ax)
    ax.grid(axis="y", visible=False)
    ax.tick_params(axis="y", length=0, labelsize=9)
    pct(ax, "x")
    ax.set_xlim(0.30, 1.0)
    ax.set_ylim(-0.7, len(d) - 0.3)
    ax.set_xlabel("Share of progression passes played through", fontsize=9.5, color=INK)

    handles = [
        plt.Line2D([], [], marker="o", linestyle="none", markerfacecolor="white", markeredgecolor=POINT,
                   markeredgewidth=1.4, markersize=7, label="Unpressured"),
        plt.Line2D([], [], marker="o", linestyle="none", color=POINT, markeredgecolor="white",
                   markersize=7, label="Pressed, 95% interval"),
    ]
    ax.legend(handles=handles, frameon=False, fontsize=8.5, loc="upper left")
    ax.set_title("Every club plays through less when pressed;\nLeverkusen and Bayern drop the least",
                 loc="left", fontsize=11.5, fontweight="bold", color=INK, pad=34)
    ax.text(0, 1.02, "Clubs in final 2023/24 Bundesliga order; outfield open-play passes out of the\n"
            "defensive third. Pressed = pressure > 0, unpressured = pressure 0", transform=ax.transAxes, fontsize=8.5, color=MUTED)
    direction = "higher-placed clubs tend to play through more when pressed" if rho < 0 else \
        "lower-placed clubs tend to play through more when pressed"
    fig.text(0.02, 0.012,
             f"Final position and pressed Through share: Spearman rho = {rho:.2f} ({'p < 0.001' if p < 0.001 else f'p = {p:.3f}'}):\n"
             f"{direction}. This is an association across 18 clubs,\nnot evidence that playing through causes "
             f"a higher finish.\n{boc_note}\nData: IMPECT open data, Bundesliga 2023/24.",
             fontsize=7.5, color=MUTED, ha="left", va="bottom", linespacing=1.4)
    fig.tight_layout(rect=(0, 0.13, 1, 1))
    fig.savefig(FIG / "table_dumbbell.png", dpi=200)
    plt.close(fig)


def main():
    con = duckdb.connect(str(IMPECT / "impect.duckdb"), read_only=True)
    st = standings(con)
    df = con.execute("""SELECT squad_name AS team, pressed, method = 'Through' AS through
                        FROM prog WHERE NOT is_transition""").df()
    gk = gk_share_by_team(con)
    con.close()

    tt = team_table(df)
    st = st.join(tt[["n", "n_unpressed", "through_unpressed", "n_pressed", "through_pressed",
                     "ci_low_pressed", "ci_high_pressed"]], how="left")
    assert st.through_pressed.notna().all()

    rho, p = stats.spearmanr(st.position, st.through_pressed)
    rest = st.drop(index=[LEV, BAY])
    rho16, p16 = stats.spearmanr(rest.position, rest.through_pressed)
    # Title claims: every club plays through less when pressed; Leverkusen and Bayern drop the least.
    drop = st.through_unpressed - st.through_pressed
    assert (drop > 0).all()
    assert set(drop.nsmallest(2).index) == {LEV, BAY}

    boc_note = (f"Bochum: goalkeepers play {gk[BOC]:.0%} of its progression passes and are excluded, "
                f"leaving {int(st.n[BOC])} passes, the fewest of any club.")
    assert st.n.idxmin() == BOC
    figure(st, rho, p, boc_note)

    st.reset_index().rename(columns={"index": "team"}).round(4).to_csv(RES / "standings.csv", index=False)
    pd.DataFrame([
        {"clubs": "all", "x": "final_position", "y": "through_pressed", "n_teams": len(st),
         "spearman_rho": rho, "p_value": p},
        {"clubs": "without_leverkusen_bayern", "x": "final_position", "y": "through_pressed",
         "n_teams": len(rest), "spearman_rho": rho16, "p_value": p16},
    ]).round(4).to_csv(RES / "table_correlation.csv", index=False)

    pd.set_option("display.width", 170)
    print(st[["position", "played", "won", "drawn", "lost", "goals_for", "goals_against", "goal_diff",
              "points", "through_unpressed", "through_pressed"]].round(3).to_string())
    print(f"\nSpearman, final position vs pressed Through share: rho = {rho:.3f}, p = {p:.4f}")
    print(f"Without Leverkusen and Bayern ({len(rest)} clubs): rho = {rho16:.3f}, p = {p16:.4f}")
    print("Smallest drops:", (100 * drop).nsmallest(4).round(1).to_dict())


if __name__ == "__main__":
    main()
