import json
import re
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Night Owl · Zippto", page_icon="🌙", layout="wide")
source = json.loads(Path(__file__).with_name("summary.json").read_text())
cells = source["cells"]
a = source["analysis"]
st.markdown(
    """
<style>
[data-testid=stHeader]{display:none}
[data-testid=stAppViewContainer], [data-testid=stApp]{background:#f4f6fb}
.block-container{padding:1.1rem clamp(12px,3vw,42px) 4rem!important;max-width:1240px}
[data-testid=stVerticalBlock]{gap:.72rem}
.owl{margin-bottom:14px;position:relative;isolation:isolate;overflow:hidden;background:linear-gradient(112deg,#101830,#213565 72%,#37518d);color:#fff;border-radius:18px;padding:20px 24px}
.owl:after{content:"";position:absolute;width:80px;height:80px;right:6%;top:-7px;border-radius:50%;box-shadow:-16px 16px 0 1px #ffdf96, -119px 45px 0 -38px white, 35px 85px 0 -38px #b1fff1, -158px -9px 0 -38px #fff;z-index:-1}
.owl strong{color:#8cf8dc;font-size:11px;letter-spacing:.14em}
.owl h1{color:white;font-size:clamp(29px,4vw,40px);line-height:1.1;padding:6px 0 10px;letter-spacing:-.045em}
.owl a{color:white!important;font-size:14px;text-underline-offset:4px;margin-right:18px}
[data-testid=stMetric]{padding:12px 15px;background:white;border:1px solid #dce3ee;border-radius:14px;color:#172343;font-variant-numeric:tabular-nums}
[data-testid=stMetricValue]{font-weight:720;letter-spacing:-.04em;font-size:clamp(18px,2.65vw,29px)}
[data-testid=stMetricValue] div{white-space:normal;overflow-wrap:anywhere}
[data-testid=stMetricLabel] p{color:#435575;font-weight:600}
[data-testid=stCaptionContainer]{opacity:1}
[data-testid=stCaptionContainer] p{color:#495b75}
[data-testid=stTabs]{background:white;border-radius:16px;border:1px solid #dce3ee;padding:4px 20px 16px}
[data-testid=stTabs] h2{font-size:22px;letter-spacing:-.03em;padding:.6rem 0}
[data-baseweb=tab-list]{gap:18px}
[data-baseweb=tab] p{font-weight:650}
@media(max-width:1150px){
[data-testid=stHorizontalBlock]{flex-wrap:wrap!important;gap:8px!important}
[data-testid=stHorizontalBlock]>:is([data-testid=stColumn],[data-testid=column]){min-width:0!important;flex:1 1 calc(50% - 8px)!important}
[data-testid=stHorizontalBlock]:has([data-testid=stMetric])>:is([data-testid=stColumn],[data-testid=column]){flex:1 1 28%!important}
[data-testid=stMetric]{padding:9px}
[data-testid=stTabs]{padding:2px 10px 12px}
[data-baseweb=tab-list]{gap:12px}
[data-baseweb=tab] p{font-size:13px}
.owl{padding:14px 16px}
.owl:after{width:46px;height:46px;right:4%;top:12px;box-shadow:-10px 10px 0 #ffdf96}
}
@media(min-width:680px) and (max-width:1150px){
[data-testid=stHorizontalBlock]:has([data-testid=stSelectbox])>:is([data-testid=stColumn],[data-testid=column]){flex:1 1 21%!important}
}
@media(max-width:360px){
[data-testid=stMetricValue]{font-size:15px}
}
@media(max-width:560px){
[data-testid=stHorizontalBlock]:has([data-testid=stMetric])>:is([data-testid=stColumn],[data-testid=column]){flex:1 1 calc(50% - 8px)!important}
.owl strong{font-size:10px;letter-spacing:.06em}
.owl a{font-size:13px;margin-right:10px}
}
</style>
<div class="owl">
<strong>ZIPPTO &nbsp; / &nbsp; 28 SEP – 22 NOV 2026</strong>
<h1>Night Owl</h1>
<a href="https://github.com/medushyant/zippto-night-owl/blob/main/output/pdf/Night-Owl.pdf" target="_blank" rel="noopener">CFO report ↗</a>
<a href="https://github.com/medushyant/zippto-night-owl" target="_blank" rel="noopener">SQL &amp; methods ↗</a>
</div>
""",
    unsafe_allow_html=True,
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


def answer_rows(record):
    # Streamlit rounds floats to four decimals by default, hiding the last two
    # digits of the experimental rates. Keep SQL precision for the answer table.
    decimals = {
        "free": 6,
        "control": 6,
        "lift_pct": 4,
        "pct": 4,
        "net_gmv": 2,
        "aov": 2,
        "margin": 2,
    }
    return [
        {
            k: f"{v:.{decimals[k]}f}" if k in decimals else str(v)
            for k, v in zip(record["columns"], row)
        }
        for row in record["rows"]
    ]


def metrics(r):
    n, gmv, cm, t, unique, repeats, _refund, _store = r[5:]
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
for col, (k, v) in zip(st.columns([1, 1.7, 1, 1, 1, 1]), kpi.items()):
    col.metric(k, v)
st.caption(
    "Night is midnight to 4 am IST. Repeat counts buyers with 2+ orders in the selection."
)
ops, trial, ask = st.tabs(["Explore", "Fee experiment", "Ask the data"])
with ops:
    st.header("Delivery economics")
    st.markdown(
        f"**{cash(row[7])}** total contribution · **{cash(row[7] / row[5])}** per order"
    )
    st.write(
        f"Includes {cash(row[12])} of store costs. Refunds of {cash(row[11])} are reported separately."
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
        height=220,
        color="#087f73",
    )
    st.header("City to store")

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
    st.header("Did free delivery pay off?")
    st.write(
        "All 42,000 assignments, including non-buyers. This comparison stays fixed when you filter the order view."
    )
    st.write(
        "Orders rose by 14.855% while variable night contribution fell by ₹12.48 per assigned user. The week-eight difference was indistinguishable from zero."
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
    history = st.session_state.setdefault("questions", [])
    with st.form("ask", clear_on_submit=True):
        question = st.text_input("Question", max_chars=180)
        sent = st.form_submit_button("Ask")
    if sent and question.strip():
        query = question.strip().lower()
        request = re.fullmatch(r"q(?:uestion)?\s*(1[0-2]|[1-9])", query)
        wrong_filter = any(
            re.search(r"\b" + name.lower() + r"\b", query)
            for name in cities + ["Day", "Night", "control", "free delivery"]
            if name not in [city, band, arm.replace("_", " ")]
        )
        specified = re.search(r"\bw(?:eek)?\s*(\d+)\b", query)
        label = (
            f"{city} · {band} · "
            + (f"Week {week}" if week else "All weeks")
            + " · "
            + arm.replace("_", " ")
        )
        if request:
            reply = int(request[1])
            label = "Full study"
        elif wrong_filter or (specified and int(specified[1]) != week):
            reply = "Change the filters to match this question, then ask it again."
        elif re.search(
            r"\b(why|tomorrow|future|predict|caused?|compare|versus|vs)\b", query
        ):
            reply = "I can look up a metric for the selected filters. See the full report for comparisons and the forecast."
        elif "refund" in query:
            reply = f"Refunds came to {cash(row[11])}, or {100 * row[11] / row[6]:.2f}% of GMV."
        elif "net gmv" in query:
            reply = f"GMV less refunds was {cash(row[6] - row[11])}."
        elif re.search(r"\b(total|overall) (contribution|profit|margin|cm)", query):
            reply = f"Total contribution was {cash(row[7])}."
        else:
            patterns = [
                r"(?<!average )\borders?\b(?! value| margin)",
                r"\bgmv\b",
                r"aov|average order",
                r"margin|profit|contribution|\bcm\b",
                r"repeat",
                r"on.time",
            ]
            reply = (
                " · ".join(
                    f"{k} {kpi[k]}"
                    for k, pat in zip(kpi, patterns)
                    if re.search(pat, query)
                )
                or "Ask about orders, GMV, AOV, margin, refunds, repeat or on-time rate."
            )
        history.insert(0, (question, label, reply))
        del history[6:]
    if history and st.button("Clear conversation"):
        history.clear()
    for question, label, reply in history:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.caption(label)
            if isinstance(reply, int):
                record = source["answers"][reply - 1]
                st.write(record["question"])
                st.table(answer_rows(record))
                st.code(record["sql"], language="sql")
            else:
                st.write(reply)
