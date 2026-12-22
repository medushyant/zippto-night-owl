import streamlit as st
from pathlib import Path
import json
import re

st.set_page_config(page_title="Night Owl · Zippto", page_icon="🌙", layout="wide")
source = json.loads(Path(__file__).with_name("summary.json").read_text())
cells = source["cells"]
a = source["analysis"]
st.markdown(
    """<style>
.block-container{padding-top:3rem;max-width:1340px}
[data-testid=stMetricValue]{font-weight:680;letter-spacing:-1px;font-size:1.65rem}
[data-testid=stMetric]{padding:14px;background:#eff6f3;border-radius:12px;color:#12372d}
[data-testid=stMetricLabel] p{color:#245048} h1,h2,h3{letter-spacing:-.03em}
</style>""",
    unsafe_allow_html=True,
)
st.caption(
    "ZIPPTO    /    OPERATIONS                                     28 SEP – 22 NOV 2026    ·    IST"
)
st.title("Night Owl")
st.write(
    "Explore delivery economics across four cities. Night runs from midnight to 4 am."
)
cols = st.columns(4)
cities = sorted({r[0] for r in cells if r[0] != "All"})
city = cols[0].selectbox("City", ["All"] + cities)
band = cols[1].selectbox("Hour band", ["Night", "Day", "All"])
week = cols[2].selectbox(
    "Week",
    list(range(9)),
    format_func=lambda i: [
        "All",
        "1 · Sep 28",
        "2 · Oct 5",
        "3 · Oct 12",
        "4 · Oct 19",
        "5 · Oct 26",
        "6 · Nov 2",
        "7 · Nov 9",
        "8 · Nov 16",
    ][i],
)
arm = cols[3].selectbox(
    "Experiment",
    ["All", "control", "free_delivery"],
    format_func=lambda s: s.replace("_", " ").title(),
)


def select(c=city, b=band, w=week, g=arm, s="All"):
    return next((r for r in cells if r[:5] == [c, b, w, g, s]), None)


def cash(x):
    return ("−" if x < 0 else "") + "₹" + format(abs(x), ",.2f")


def metrics(r):
    n, gmv, cm, t, unique, repeats, refund, store = r[5:]
    return {
        "Orders": f"{n:,}",
        "GMV": cash(gmv),
        "AOV": cash(gmv / n),
        "CM / order": cash(cm / n),
        "Repeat": f"{100 * repeats / unique:.2f}%",
        "On time": f"{100 * t / n:.2f}%",
    }


row = select()
if not row:
    st.info("No deliveries here. Try another week or city.")
    st.stop()
kpi = metrics(row)
for col, (k, v) in zip(st.columns(3), list(kpi.items())[:3]):
    col.metric(k, v)
for col, (k, v) in zip(st.columns(3), list(kpi.items())[3:]):
    col.metric(k, v)
st.caption(
    "Repeat counts customers with 2+ orders inside the selection. Shared costs follow each order. Weeks start on Mondays."
)
ops, trial, ask = st.tabs(["Explore", "Fee experiment", "Ask the data"])
with ops:
    st.subheader("Where the money went")
    st.write(
        f"{cash(row[7])} total contribution after {cash(row[12])} of store costs. Refunds came to {cash(row[11])}, reported separately under the supplied cost formula."
    )
    series = [select(w=w) for w in range(1, 9)]
    measure = st.radio(
        "Weekly trend across all eight weeks",
        ["CM / order", "Orders", "AOV"],
        horizontal=True,
    )
    ix = {"Orders": 5, "AOV": 6, "CM / order": 7}[measure]
    values = [round(r[ix] / (1 if ix == 5 else r[5]), 2) if r else None for r in series]
    st.bar_chart(
        {"Week": ["W" + str(i) for i in range(1, 9)], measure: values},
        x="Week",
        y=measure,
        color="#087f73",
    )
    st.subheader("City to store")

    def breakdown(rows, key, idx):
        st.dataframe([{key: r[idx], **metrics(r)} for r in rows if r], hide_index=True)

    breakdown([select(c=c) for c in cities if city in ("All", c)], "City", 0)
    drill = st.selectbox("Open stores in", cities if city == "All" else [city])
    breakdown(
        [r for r in cells if r[:4] == [drill, band, week, arm] and r[4] != "All"],
        "Store",
        4,
    )
with trial:
    st.subheader("Did free delivery pay off?")
    st.write(
        "All 42,000 assignments, including non-buyers. This comparison stays fixed when you filter the order view."
    )
    st.write(
        "Orders rose by 14.86% while variable night contribution fell by ₹12.48 per assigned user. The week-eight difference was indistinguishable from zero."
    )
    st.dataframe(
        [
            {
                "Metric": k,
                "Control": f"{c:.4f}",
                "Free": f"{f:.4f}",
                "Δ": f"{d:+.4f}",
                "95% CI": f"{lo:.4f} to {hi:.4f}",
                "p": f"{p:.3g}",
            }
            for k, (c, f, d, lo, hi, p) in a["metrics"].items()
        ],
        hide_index=True,
    )
    st.line_chart(
        {
            "Week": list(range(1, 9)),
            "Control": [x[0] for x in a["weekly"]],
            "Free": [x[1] for x in a["weekly"]],
        },
        x="Week",
        y=["Control", "Free"],
    )
    st.caption(
        "Night orders per assigned user each week. Intervals are pointwise. See the report for estimation and attribution limits."
    )
with ask:
    st.write(
        "Ask about the current filters, e.g. “What was the repeat rate?” Or type Q1 through Q12 for the full study and SQL."
    )
    query = st.text_input("Question").lower().strip()
    if query:
        m = re.fullmatch(r"q\s*(1[0-2]|[1-9])", query)
        if m:
            record = source["answers"][int(m[1]) - 1]
            st.write(record["question"])
            st.table([dict(zip(record["columns"], r)) for r in record["rows"]])
            st.code(record["sql"], language="sql")
        elif any(v in query for v in ["why", "tomorrow", "future", "predict"]) or any(
            v.lower() in query
            for v in cities + ["Day", "Night"]
            if v not in [city, band]
        ):
            st.info(
                "Ask about the selected slice only. Change the filters for a different city or time band."
            )
        else:
            matches = [
                k
                for k, pattern in zip(
                    kpi,
                    [
                        r"orders?",
                        r"gmv",
                        r"aov|average order",
                        r"margin|profit|\bcm\b",
                        r"repeat",
                        r"on.time",
                    ],
                )
                if re.search(pattern, query)
            ]
            st.write(
                " · ".join(f"{k} {kpi[k]}" for k in matches)
                or "I can report orders, GMV, AOV, margin per order, repeat or on-time rates."
            )
