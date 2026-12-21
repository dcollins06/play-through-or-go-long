"""Part 2a (pass level): value of the progression pass by method x pressed.

Results (aggregated only):
  results/pass_value.csv               mean for / against / net value, 95% interval on net
  results/completion_check.csv         completion vs EXPECTED_PASSES by method x pressed
  results/robustness_transitions_pass.csv   pass-level headline numbers, main vs transitions included
  results/through_bypassed_defenders.csv    Through passes: defenders bypassed (IMPECT BYPASSED_DEFENDERS,
                                            KPI 2, used as provided) and net value, pressed vs not

Value convention (checked): value_against = OPP_PXT_PASS + OPP_PXT_BALL_LOSS, positive = more
opponent threat; value_net = value_for - value_against.

Usage: python src/value.py   (needs prog from src/build.py)
"""
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IMPECT = ROOT.parent / "impect"
DB = IMPECT / "impect.duckdb"
BYPASSED_DEFENDERS = 2  # KPI id, kpi_definitions.json
RES = ROOT / "results"
Z = 1.96
KEYS = ["method", "pressed"]


def pass_value(df):
    g = df.groupby(KEYS)
    out = g.agg(n=("value_net", "size"), mean_for=("value_for", "mean"),
                mean_against=("value_against", "mean"), mean_net=("value_net", "mean"),
                sd_net=("value_net", "std")).reset_index()
    out["se_net"] = out.sd_net / np.sqrt(out.n)
    out["ci_low"], out["ci_high"] = out.mean_net - Z * out.se_net, out.mean_net + Z * out.se_net
    assert np.allclose(out.mean_for - out.mean_against, out.mean_net)
    return out.drop(columns="sd_net")


def completion_check(df):
    rated = df[df.completed.notna()]
    # NEUTRAL/NULL results are exactly the passes without an EXPECTED_PASSES value.
    assert rated.expected_pass.notna().all() and df.loc[df.completed.isna(), "expected_pass"].isna().all()
    out = rated.groupby(KEYS).agg(n=("completed", "size"),
                                  completion=("completed", "mean"),
                                  expected_completion=("expected_pass", "mean")).reset_index()
    out["completion_minus_expected"] = out.completion - out.expected_completion
    return out


def headline(df, sample):
    """Pass-level headline numbers, long format, for the transitions comparison."""
    rows = [{"metric": "through_share", "method": "All", "pressed": p, "value": d.method.eq("Through").mean(), "n": len(d)}
            for p, d in df.groupby("pressed")]
    rows.append({"metric": "through_share", "method": "All", "pressed": "All",
                 "value": df.method.eq("Through").mean(), "n": len(df)})
    for (m, p), d in df.groupby(KEYS):
        rows.append({"metric": "mean_net_value", "method": m, "pressed": p, "value": d.value_net.mean(), "n": len(d)})
        c = d.completed.dropna()
        rows.append({"metric": "completion", "method": m, "pressed": p, "value": c.astype(float).mean(), "n": len(c)})
    return pd.DataFrame(rows).assign(sample=sample)


def bypass_check(con):
    """Through passes: do pressed ones bypass more defenders, and does that explain their higher value?

    Compares pressed vs not pressed overall, then within passes that bypassed no defender and
    passes that bypassed at least one. Missing KPI = 0 (IMPECT never stores zeros).
    """
    kpis = str(IMPECT / "data" / "event*kpis" / "*.json")
    df = con.execute(f"""
        SELECT p.pressed, p.value_net, COALESCE(k.v, 0) AS bypassed
        FROM prog p
        LEFT JOIN (SELECT eventId, SUM(value) AS v FROM read_json('{kpis}', format = 'array')
                   WHERE kpiId = {BYPASSED_DEFENDERS} GROUP BY eventId) k ON k.eventId = p.event_id
        WHERE NOT p.is_transition AND p.method = 'Through'""").df()
    assert len(df) == 8543, len(df)
    df["stratum"] = np.where(df.bypassed > 0, "bypassed_1plus", "bypassed_0")
    parts = [df.assign(stratum="all"), df]
    out = (pd.concat(parts).groupby(["stratum", "pressed"])
           .agg(n=("value_net", "size"), mean_bypassed=("bypassed", "mean"),
                share_bypassing_any=("bypassed", lambda b: (b > 0).mean()),
                mean_net=("value_net", "mean"), sd_net=("value_net", "std"))
           .reset_index())
    se = out.sd_net / np.sqrt(out.n)
    out["ci_low"], out["ci_high"] = out.mean_net - Z * se, out.mean_net + Z * se
    return out.drop(columns="sd_net")


def main():
    con = duckdb.connect(str(DB), read_only=True)
    allp = con.execute("""
        SELECT method, pressed, is_transition, completed, expected_pass,
               value_for, value_against, value_net
        FROM prog""").df()
    byp = bypass_check(con)
    con.close()
    main_s = allp[~allp.is_transition]
    assert len(main_s) == 12889, len(main_s)
    assert main_s[["value_for", "value_against", "value_net"]].notna().all().all()

    pv = pass_value(main_s)
    cc = completion_check(main_s)
    rob = pd.concat([headline(main_s, "main"), headline(allp, "incl_transitions")])
    rob = rob.pivot_table(index=["metric", "method", "pressed"], columns="sample",
                          values=["value", "n"], aggfunc="first")
    rob.columns = [f"{v}_{s}" for v, s in rob.columns]
    rob = rob.reset_index()[["metric", "method", "pressed", "value_main", "value_incl_transitions",
                             "n_main", "n_incl_transitions"]]
    rob["pressed"] = rob.pressed.astype(str)

    RES.mkdir(exist_ok=True)
    pv.round(6).to_csv(RES / "pass_value.csv", index=False)
    cc.round(4).to_csv(RES / "completion_check.csv", index=False)
    rob.round(6).to_csv(RES / "robustness_transitions_pass.csv", index=False)
    byp.round(6).to_csv(RES / "through_bypassed_defenders.csv", index=False)

    pd.set_option("display.width", 140)
    print("Pass value by method x pressed (main sample)\n", pv.round(5).to_string(index=False))
    print("\nCompletion vs expected completion (NEUTRAL/NULL excluded)\n", cc.round(3).to_string(index=False))
    print("\nTransitions comparison (pass level)\n", rob.round(5).to_string(index=False))
    print("\nThrough passes: defenders bypassed and net value, pressed vs not\n",
          byp.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
