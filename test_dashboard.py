"""Compare the public aggregate cells to fresh direct SQL including distinct buyers."""

import json
import re
from itertools import product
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
    assert app.session_state["questions"][1][1].startswith("All cities · Night")
    app.text_input[0].input("Q12")
    app.button[0].click().run()
    assert not app.exception and "lift_pct" in app.code[0].value
    assert app.table[0].value.iloc[0].tolist() == ["0.746706", "0.650129", "14.8550"]


def test_every_overview_filter_has_one_cell_and_reconciles_to_stores():
    cells = json.loads(Path("docs/summary.json").read_text())["cells"]
    indexed = {tuple(r[:5]): r for r in cells}
    assert len(indexed) == len(cells)
    cities = sorted({r[0] for r in cells if r[0] != "All"})
    assert len(cities) == 4
    for city, band, week, arm in product(
        ["All"] + cities,
        ["All", "Day", "Night"],
        range(9),
        ["All", "free_delivery", "control"],
    ):
        total = indexed[city, band, week, arm, "All"]
        stores = [
            r
            for r in cells
            if r[0] != "All"
            and city in ("All", r[0])
            and r[1:4] == [band, week, arm]
            and r[4] != "All"
        ]
        # Buyers can visit multiple stores. Only additive measures roll up.
        for i in (5, 8):
            assert sum(r[i] for r in stores) == total[i]
        for i in (6, 7, 11, 12):
            assert sum(r[i] for r in stores) == pytest.approx(
                total[i], abs=0.005 * (1 + len(stores))
            )


def test_combined_filters_and_store_breakdown():
    app = AppTest.from_file("docs/app.py").run(timeout=15)
    for i, value in enumerate(("Hyderabad", "Day", 3, "free_delivery")):
        app.selectbox[i].select(value).run()
    assert not app.exception
    assert [m.value for m in app.metric][:2] == ["1,575", "₹910,614.68"]
    assert any(
        re.search(r"SHYD00</td><td[^>]*>207</td>", m.value) for m in app.markdown
    )
    next(b for b in app.button if b.label == "Compare cities").click().run()
    _, label, answer = app.session_state["questions"][0]
    assert label == "All cities · Day · Week 3 · 12 Oct 2026 · Free delivery"
    assert "Hyderabad ₹97.95" in answer


def test_margin_explanation_and_clear():
    app = AppTest.from_file("docs/app.py").run(timeout=15)
    next(b for b in app.button if b.label == "Explain margin").click().run()
    answer = app.session_state["questions"][0][-1]
    assert all(amount in answer for amount in ["₹48.71", "₹70.23", "−₹21.52"])
    next(b for b in app.button if b.label == "Clear conversation").click().run()
    assert not app.exception and not app.session_state["questions"]


def test_shift_comparisons_and_ranked_store_chart():
    app = AppTest.from_file("docs/app.py").run(timeout=15)

    def cards():
        return [m.value for m in app.markdown if 'class="delta ' in m.value]

    def chart():
        return next(m.value for m in app.markdown if 'class="marginplot"' in m.value)

    assert len(cards()) == 6
    assert "16.9%" in cards()[0]
    assert "−₹118.70" in cards()[3] and "vs day" in cards()[3]
    assert "+13.73 pp" in cards()[5]
    assert chart().index("Bengaluru") < chart().index("Hyderabad")
    assert chart().count('class="place"') == 4
    app.selectbox[1].select("Day").run()
    assert "+₹118.70" in cards()[3] and "vs night" in cards()[3]
    app.selectbox[0].select("Hyderabad").run()
    assert "SHYD00" in chart() and chart().count('class="place"') == 7
    app.selectbox[1].select("All").run()
    assert not app.exception and not cards()


def test_bonus_findings_and_chat_scope():
    app = AppTest.from_file("docs/app.py").run(timeout=15)
    app.selectbox[0].select("Hyderabad").run()
    content = " ".join(element.value for element in app.markdown)
    assert "23 Nov" in content and "14 Dec" in content and "14,152" in content
    assert "8,968" in content and "33,032" in content
    for prompt, expected in [
        ("Do night users order more during the day too?", ["3.439", "3.437"]),
        ("Forecast night orders for the next four weeks", ["3,538", "14,152"]),
        ("Did free delivery work?", ["14.855%", "₹12.48", "₹10.80", "₹14.16"]),
        ("Forecast night orders in Hyderabad", ["across all cities"]),
    ]:
        app.text_input[0].input(prompt)
        app.button[0].click().run()
        assert not app.exception
        _, label, response = app.session_state["questions"][0]
        assert label.startswith("Full study")
        for phrase in expected:
            assert phrase in response
