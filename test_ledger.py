import json
from pathlib import Path

import pandas as pd
import pytest

from analysis import analyse, compare
from build import answers, build


@pytest.fixture(scope="module")
def db():
    return build()


def test_rate_denominators(db):
    assert db.sql(
        "select count(n),count(daytime),sum(n),sum(daytime),countif(n+daytime=0) from users"
    ).fetchall() == [(42000, 42000, 29343, 144383, 4420)]
    free, control, lift = answers(db)[11]["rows"][0]
    assert free == pytest.approx(15754 / 21098)
    assert control == pytest.approx(13589 / 20902)
    assert lift == pytest.approx(14.855, abs=0.0001)


def test_experiment_matches_independent_arm_totals_in_every_week(db):
    # Count assignments before looking at orders. No join to users or buyer filter.
    assigned = dict(
        db.sql("SELECT experiment_group,count(*) FROM arms GROUP BY 1").fetchall()
    )
    result = analyse(db)
    exports = [
        json.loads(Path("output/experiment.json").read_text()),
        json.loads(Path("docs/summary.json").read_text())["analysis"],
    ]
    assert assigned == {"control": 20902, "free_delivery": 21098}
    for index, arm in enumerate(("control", "free_delivery")):
        totals = db.execute(
            """SELECT count(*), count(DISTINCT customer_id), sum(gmv)
               FROM ledger WHERE band='Night' AND arm=?""",
            [arm],
        ).fetchone()
        orders, buyers, gmv = totals
        expected = {
            "Night buyers (%)": 100 * buyers / assigned[arm],
            "Orders / user": orders / assigned[arm],
            "Orders / buyer": orders / buyers,
            "AOV (INR)": float(gmv) / orders,
        }
        counts = dict(
            db.execute(
                "SELECT wk,count(*) FROM ledger WHERE band='Night' AND arm=? GROUP BY wk",
                [arm],
            ).fetchall()
        )
        rates = [counts.get(wk, 0) / assigned[arm] for wk in range(1, 9)]
        for data in [result, *exports]:
            for name, value in expected.items():
                assert data["metrics"][name][index] == pytest.approx(value)
            assert [row[index] for row in data["weekly"]] == pytest.approx(rates)


@pytest.mark.parametrize(
    "change",
    ["DELETE FROM users", "UPDATE users SET arm='free_delivery'"],
)
def test_experiment_rejects_a_missing_or_reassigned_nonbuyer(db, change):
    db.begin()
    try:
        db.execute(
            change
            + """ WHERE customer_id = (
            SELECT min(customer_id) FROM users WHERE arm='control' AND n=0 AND daytime=0)"""
        )
        with pytest.raises(ValueError, match="assignment"):
            analyse(db)
    finally:
        db.rollback()


def test_ratio_needs_a_denominator_in_each_arm():
    sample = pd.DataFrame(
        {
            "arm": ["control", "control", "free_delivery", "free_delivery"],
            "n": [0, 0, 2, 0],
            "buyer": [0, 0, 1, 0],
        }
    )
    # Zero purchases is a valid assigned-user result. Orders per buyer is undefined.
    assert compare(sample, "n")[:2] == [0, 1]
    with pytest.raises(ValueError, match="control.*buyer"):
        compare(sample, "n", "buyer")


def test_undefined_statistics_stop_the_export():
    sample = pd.DataFrame(
        {
            "arm": ["control", "control", "free_delivery", "free_delivery"],
            "n": [0, 0, 0, 0],
        }
    )
    with pytest.raises(ValueError, match="standard error"):
        compare(sample, "n")
    with pytest.raises(ValueError, match="two assignments"):
        compare(sample.iloc[1:], "n")
    with pytest.raises(ValueError, match="non-finite"):
        compare(sample.assign(n=[None, 0, 2, 0]), "n")


def test_night_charge(db):
    assert db.sql(
        "select round(sum(fixed),2),min(hr),max(hr) from ledger where band='Night'"
    ).fetchall() == [(16 * 56 * 2300, 0, 3)]
    assert db.sql("select sum(fixed) from ledger where band='Day'").fetchall() == [(0,)]


def test_events(db):
    assert db.sql(
        "select count(*),count(distinct order_id),countif(refund>0) from priced"
    ).fetchall() == [(316981, 316981, 10005)]
    assert len(answers(db)) == 12


def test_audit_and_scenario(db):
    db.execute(Path("sql/diagnostics.sql").read_text())
    assert db.sql("from audit").fetchall() == [
        (340249, 102359, 102224, 17710, 336547, 900, 8661, 10005, 316981, 173726)
    ]
    assert db.sql(
        "select count(*) from ledger where band='Night' and delivery_fee<>if(arm='free_delivery',0,25)"
    ).fetchall() == [(0,)]
    assert db.sql(
        "select count(*) from users join ledger using(customer_id) where users.city<>ledger.city"
    ).fetchall() == [(0,)]
    assert db.sql(
        "select city from paid_scenario where cm-half_width>0"
    ).fetchall() == [("Bengaluru",)]
