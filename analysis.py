"""User-level inference and dashboard exports, no customer keys in public files."""

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, chisquare, norm

from build import answers, build


def frame(db, q):
    x = db.sql(q)
    return pd.DataFrame(x.fetchall(), columns=x.columns)


def compare(u, a, b=None):
    # Ratio of sums: each assignment supplies one joint numerator / denominator.
    values = []
    v = []
    for arm in ["control", "free_delivery"]:
        x = u[u.arm == arm]
        if len(x) < 2:
            raise ValueError(
                f"{arm} needs at least two assignments to estimate variance"
            )
        top = x[a].to_numpy(float)
        bot = x[b].to_numpy(float) if b else np.ones(len(x))
        if not np.isfinite(top).all():
            raise ValueError(f"{arm} has missing or non-finite values for {a}")
        # Non-buyers contribute zero. The arm as a whole needs a positive base.
        if not np.isfinite(bot).all() or (bot < 0).any() or not bot.any():
            raise ValueError(f"{arm} has an invalid denominator for {b}")
        base = bot.mean()
        m = top.mean() / base
        residual = (top - m * bot) / base
        values.append(m)
        v.append(residual.var(ddof=1) / len(x))
    c, f = values
    diff = f - c
    se = math.sqrt(sum(v))
    if not math.isfinite(se) or se == 0:
        raise ValueError(f"Cannot estimate a z-test for {a} with standard error {se}")
    return [c, f, diff, diff - 1.96 * se, diff + 1.96 * se, 2 * norm.sf(abs(diff / se))]


def analyse(d):
    assigned = frame(
        d, "select customer_id, experiment_group as arm from arms order by customer_id"
    )
    if set(assigned.arm) != {"control", "free_delivery"}:
        raise ValueError("Unexpected or missing assignment group")

    def check_cohort(rows):
        # Both queries sort by customer ID. Compare membership and arm, even for zeros.
        actual = rows[["customer_id", "arm"]].reset_index(drop=True)
        if not actual.equals(assigned):
            raise ValueError("Cohort differs from the experiment assignment roster")

    u = frame(d, "select * from users order by customer_id")
    check_cohort(u)
    u["conversion"] = 100 * (u.n > 0)
    u["buyer"] = (u.n > 0) * 1
    metrics = {
        "Night buyers (%)": ("conversion",),
        "Orders / user": ("n",),
        "Orders / buyer": ("n", "buyer"),
        "AOV (INR)": ("basket", "n"),
        "Variable CM / user": ("margin",),
        "Full CM / user": ("loaded",),
        "Day orders / user": ("daytime",),
        "Prior orders / user": ("prior_orders",),
        "All CM / user": ("all_cm",),
    }
    out = {k: compare(u, *v) for k, v in metrics.items()}
    weeks = frame(
        d,
        """select a.customer_id, a.experiment_group arm,w.wk,count(l.order_id) as n
      from arms a cross join range(1,9) w(wk)
      left join ledger l on a.customer_id=l.customer_id and w.wk=l.wk and band='Night'
      group by all order by a.customer_id,w.wk""",
    )
    weekly = []
    for wk in range(1, 9):
        group = weeks[weeks.wk == wk]
        check_cohort(group)
        weekly.append(compare(group, "n"))
    # Paired comparison of weeks 5-8 with 1-4 within each user.
    diffs = (
        weeks.assign(delta=weeks.n * np.where(weeks.wk <= 4, -0.25, 0.25))
        .groupby(["customer_id", "arm"], as_index=False)
        .delta.sum()
    )
    cohort = u.groupby(u.n > 0).agg(
        {"daytime": "mean", "prior_orders": "mean", "n": "size"}
    )
    balance = [
        chisquare(u.arm.value_counts()).pvalue,
        chi2_contingency(pd.crosstab(u.arm, u.city)).pvalue,
    ]
    # Same-weekday exposure in each complete week. Select a simple level model by rolling holdouts.
    totals = weeks.groupby("wk").n.sum().to_numpy()
    errors = {
        k: np.mean([abs(totals[j - k : j].mean() - totals[j]) for j in range(4, 8)])
        for k in (1, 2, 4)
    }
    k = min(errors, key=errors.get)
    return {
        "metrics": out,
        "weekly": weekly,
        "novelty": compare(diffs, "delta"),
        "balance": balance,
        "cohorts": cohort.values.tolist(),
        "forecast": [k, round(totals[-k:].mean()), float(errors[k])],
        "mae": errors,
        "totals": totals.tolist(),
    }


def cube(db):
    # Compute distinct buyers and repeats afresh for every filter combination.
    # Variable CM has four decimal places. Keep twelve for recurring store splits.
    # At 29,343 night orders the accumulated split error is below 0.00000005 INR.
    # Remove it before rounding a half-paisa tie away from zero.
    db.execute("""create temp table cells as
      select coalesce(city,'All') as c,coalesce(band,'All') as b,
             coalesce(wk,0) as w,coalesce(arm,'All') as a,coalesce(store_id,'All') as s,
             customer_id, count(*) as n, sum(gmv) as g, sum(variable_cm::decimal(18,4)) as v,
             sum(ontime::int) as t,sum(refund) as r,sum(fixed::decimal(22,12)) as f
      from ledger group by customer_id,cube(city,band,wk,arm,store_id)
      having grouping(store_id)=1 or grouping(city)=0""")
    return db.sql("""select c,b,w,a,s,sum(n),round(sum(g),2),
      round(sum(v)-round(sum(f),7),2),sum(t),
      count(*),countif(n>1),round(sum(r),2),round(round(sum(f),7),2)
      from cells group by all order by 1,2,3,4,5""").fetchall()


if __name__ == "__main__":
    d = build()
    a = analyse(d)
    Path("output/experiment.json").write_text(
        json.dumps(a, indent=2, allow_nan=False) + "\n"
    )
    print({k: [round(x, 5) for x in v] for k, v in a["metrics"].items()})
    print(a["balance"], a["novelty"], a["cohorts"], a["forecast"], a["mae"])
    print("weekly", [[round(x, 4) for x in row] for row in a["weekly"]])
    rows = cube(d)
    print("cells", len(rows))
    Path("docs/summary.json").write_text(
        json.dumps(
            {"cells": rows, "analysis": a, "answers": answers(d)},
            default=float,
            allow_nan=False,
            separators=(",", ":"),
        )
    )
