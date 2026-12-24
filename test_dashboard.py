"""Compare the public aggregate cells to fresh direct SQL including distinct buyers."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from analysis import cube
from build import build


@pytest.fixture(scope="module")
def db():
    return build()


def test_dashboard_money_matches_rebuild_at_half_paisa_boundaries(db):
    # Include a day-only store and a city with fractional night store charges.
    def money(rows):
        return {tuple(row[:5]): (float(row[7]), float(row[12])) for row in rows}

    rebuilt = money(cube(db))
    assert rebuilt["Bengaluru", "Day", 6, "free_delivery", "SBEN05"] == (45044.26, 0)
    assert rebuilt["Bengaluru", "Night", 8, "All", "All"] == (-815.65, 64400)
    assert rebuilt == money(json.loads(Path("docs/summary.json").read_text())["cells"])


@pytest.mark.parametrize(
    "dims",
    [
        ["All", "Night", 0, "All", "All"],
        ["All", "Day", 1, "free_delivery", "All"],
        ["Hyderabad", "Night", 0, "All", "All"],
        ["Bengaluru", "All", 6, "control", "SBEN00"],
        ["Gurugram", "Day", 8, "free_delivery", "SGUR06"],
        ["Mumbai", "All", 0, "All", "All"],
    ],
)
def test_dashboard_filter_totals(db, dims):
    cells = json.loads(Path("docs/summary.json").read_text())["cells"]
    matches = [r[5:] for r in cells if r[:5] == dims]
    assert len(matches) == 1
    filters = [
        (k, v)
        for k, v in zip(["city", "band", "wk", "arm", "store_id"], dims)
        if v not in ("All", 0)
    ]
    where = " AND ".join(k + "=?" for k, v in filters) or "true"
    row = db.execute(
        f"""WITH chosen AS (
       SELECT *, count(*) OVER(PARTITION BY customer_id) AS visits
       FROM ledger WHERE {where})
       SELECT count(*),sum(gmv),sum(cm),countif(ontime),
       count(distinct customer_id),count(distinct customer_id) FILTER(WHERE visits>=2),
       sum(refund),sum(fixed) FROM chosen""",
        [v for k, v in filters],
    ).fetchone()
    assert matches[0] == pytest.approx(list(map(float, row)), abs=0.0051)


def test_dashboard_profile_switch():
    app = AppTest.from_file("docs/app.py").run(timeout=15)
    assert not app.exception and app.metric[0].value == "29,343"
    app.selectbox[0].select("Hyderabad").run()
    assert not app.exception and app.metric[0].value == "5,061"
    assert app.metric[3].value == "−₹52.14"
    app.selectbox[1].select("Day").run()
    assert not app.exception and app.metric[0].value == "25,581"


def test_chat_keeps_filter_context_and_exact_sql():
    app = AppTest.from_file("docs/app.py").run(timeout=15)
    app.text_input[0].input("What was the total margin?")
    app.button[0].click().run()
    assert "631,513.43" in app.session_state["questions"][0][-1]
    app.selectbox[0].select("Hyderabad").run()
    app.text_input[0].input("orders in Mumbai")
    app.button[0].click().run()
    assert "Change the filters" in app.session_state["questions"][0][-1]
    assert app.session_state["questions"][1][1].startswith("All · Night")
    app.text_input[0].input("Q12")
    app.button[0].click().run()
    assert not app.exception and "lift_pct" in app.code[0].value
    assert app.table[0].value.iloc[0].tolist() == ["0.746706", "0.650129", "14.8550"]
