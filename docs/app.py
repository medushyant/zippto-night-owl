"""Zippto Night Owl. Local Streamlit and stlite use the same aggregate cells."""

import csv
import json
import re
from base64 import b64encode
from html import escape
from io import StringIO
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Night Owl · Zippto", page_icon="🌙", layout="wide")
root = Path(__file__).parent
source = json.loads((root / "summary.json").read_text())
cells = source["cells"]
cube = {tuple(r[:5]): r for r in cells}
a = source["analysis"]
repo = "https://github.com/medushyant/zippto-night-owl"
report = repo + "/blob/main/output/pdf/Night-Owl.pdf"
dates = ["28 Sep", "5 Oct", "12 Oct", "19 Oct", "26 Oct", "2 Nov", "9 Nov", "16 Nov"]
cities = sorted({r[0] for r in cells if r[0] != "All"})
colors = ["#ae94ff", "#6adcc4", "#7fb5ff", "#ff9f98", "#f3be72", "#70d6ed"]


def html(markup):
    # Avoid Markdown indentation in HTML. Only trusted assets and formatted aggregates.
    st.markdown(
        "".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True
    )


def image(svg):
    return "data:image/svg+xml;base64," + b64encode(svg.encode()).decode()


def icon(path):
    return image(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="none" stroke="white" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.9" d="{path}"/></svg>'
    )


# Inline vector masks keep icons sharp in the offline Python app as well.
icons = {
    "doc": "M5 3h9l5 5v13H5z M14 3v6h5M9 13h6m-6 4h4",
    "code": "M7 7l-5 5 5 5m10-10 5 5-5 5M14 4l-4 16",
    "overview": "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "flask": "M8 3h8m-6 0v6l-6 10q-1 2 1 2h14q2 0 1-2L14 9V3M8 14h8",
    "ask": "M10 3q0 9 9 9-9 0-9 9 0-9-9-9 9 0 9-9ZM19 2v6m-3-3h6",
    "pin": "M20 10q0 5-8 12-8-7-8-12a8 8 0 0 1 16 0M15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
    "clock": "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2",
    "calendar": "M3 5h18v16H3zM3 10h18M8 3v4m8-4v4",
    "orders": "M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M8 4l9 5",
    "gmv": "M20 7H4a2 2 0 0 1 0-4h14v4M2 5v13q0 2 2 2h16V7M21 11h-5a2 2 0 1 0 0 5h5z",
    "aov": "M5 3l3 2 4-2 4 2 3-2v18l-3-2-4 2-4-2-3 2zM9 9h6m-6 5h4",
    "cm": "M3 18l6-7 4 4 8-10m-6 0h6v6",
    "repeat": "M3 11V9q0-3 3-3h14l-3-3m3 3-3 3M21 13v2q0 3-3 3H4l3 3m-3-3 3-3",
}
assets = {
    name: image((root / f"{name}.svg").read_text()) for name in ("owl", "skyline")
}
assets.update({key: icon(path) for key, path in icons.items()})
variables = "".join(f'--{k}:url("{v}");' for k, v in assets.items())
html(
    "<style>:root{" + variables + "}" + (root / "night.css").read_text() + "</style>"
    f'''<div class="mast">
       <div class="brand"><i></i>Night Owl<small>Zippto</small></div>
       <nav><a href="{repo}" target="_blank" rel="noopener"><i></i>SQL<span> &amp; methods</span></a>
       <a href="{report}" target="_blank" rel="noopener"><i></i>CFO report</a></nav>
     </div>'''
)
ops, trial, ask = st.tabs(["Overview", "Fee experiment", "Ask the data"])
# Filters are shared across Overview and Ask. The randomized experiment has
# its own denominator and deliberately lives outside the filter container.
with ops:
    banner = st.empty()
    with st.container(key="filters"):
        cols = st.columns(4)
        city = cols[0].selectbox(
            "City",
            ["All"] + cities,
            format_func=lambda v: "All cities" if v == "All" else v,
        )
        band = cols[1].selectbox(
            "Hour band",
            ["Night", "Day", "All"],
            format_func=lambda v: "All hours" if v == "All" else v,
        )
        week = cols[2].selectbox(
            "Week",
            list(range(9)),
            format_func=lambda v: f"W{v} · {dates[v - 1]}" if v else "All weeks",
        )
        arm = cols[3].selectbox(
            "Experiment",
            ["All", "control", "free_delivery"],
            format_func=lambda v: (
                "Both groups" if v == "All" else v.replace("_", " ").capitalize()
            ),
        )


def select(c=city, b=band, w=week, g=arm, s="All"):
    return cube.get((c, b, w, g, s))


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
kpi = metrics(row)
series = [select(w=w) for w in range(1, 9)]
period = f"Week {week} · {dates[week - 1]} 2026" if week else "28 Sep – 22 Nov 2026"
window = {"Night": "00:00 – 04:00", "Day": "04:00 – 00:00", "All": "24 hours"}[band]
shift = {"Night": "Night shift", "Day": "Day shift", "All": "All hours"}[band]
scope = " · ".join(
    [
        city if city != "All" else "All cities",
        band if band != "All" else "All hours",
        period,
        "Both groups" if arm == "All" else arm.replace("_", " ").capitalize(),
    ]
)
n, gmv, cm, _, _, _, refunds, fixed = row[5:]
variable = (cm + fixed) / n
margin = cm / n
banner.markdown(
    f'<div class="scene"><div class="eyebrow">{shift} <b>·</b> {window} IST</div>'
    f'<div class="headline">{cash(cm)}</div><div class="subtitle">Total contribution <b>·</b> {period}</div></div>',
    unsafe_allow_html=True,
)


def values(r):
    n, g, c, t, u, rep = r[5:11]
    return (n, g, g / n, c / n, 100 * rep / u, 100 * t / n)


def comparisons():
    """Use shares for unequal time windows and absolute differences for rates."""
    if band == "All":
        return []
    other = "Day" if band == "Night" else "Night"
    total = values(select(b="All"))
    baseline = values(select(b=other))
    result = []
    for i, v in enumerate(values(row)):
        if i < 2:
            result.append(("share", f"{100 * v / total[i]:.1f}%", "of 24h total"))
        else:
            delta = v - baseline[i]
            sign = "−" if delta < 0 else "+"
            size = cash(abs(delta)) if i < 4 else f"{abs(delta):.2f} pp"
            result.append(
                ("down" if delta < 0 else "up", sign + size, "vs " + other.lower())
            )
    return result


def export_stores(records):
    """A single grain per file. Counts remain numeric and margins retain their sign."""
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "city",
            "hour_band",
            "week",
            "experiment",
            "store",
            "orders",
            "gmv_inr",
            "contribution_inr",
            "on_time_orders",
            "buyers",
            "repeat_buyers",
            "refunds_inr",
            "store_cost_inr",
            "aov_inr",
            "cm_per_order_inr",
            "repeat_pct",
            "on_time_pct",
        ]
    )
    for record in records:
        writer.writerow(
            [
                *record[:2],
                record[2] or "All",
                *record[3:],
                *(f"{v:.2f}" for v in values(record)[2:]),
            ]
        )
    return buf.getvalue()


def margin_plot(records, index):
    """Rank the current selection around a common zero, including negative margins."""
    margins = [(r[index], r[7] / r[5]) for r in records]
    scale = max(abs(v) for _, v in margins) or 1
    bars = []
    for name, v in margins:
        width = abs(v) * 50 / scale
        start = 50 - width if v < 0 else 50
        color = "#ff9f98" if v < 0 else "#6adcc4"
        bars.append(
            f'<div class="place"><span>{escape(name)}</span><div aria-hidden="true">'
            f'<i style="background:{color};left:{start:.4f}%;width:{width:.4f}%"></i></div>'
            f'<strong style="color:{color}">{cash(v)}</strong></div>'
        )
    html(
        '<div class="marginplot"><div class="scale"><span>Loss</span>₹0<span>Profit</span></div>'
        + "".join(bars)
        + "</div>"
    )


def curve(data, color, lo, hi, fill=True):
    """A continuous line through eight weekly observations with no interpolation overshoot."""
    ys = [round(97 - 94 * (v - lo) / (hi - lo or 1), 2) for v in data]
    line = f"M0 {ys[0]}" + "".join(
        f"C{i * 100 - 50} {ys[i - 1]} {i * 100 - 50} {y} {i * 100} {y}"
        for i, y in enumerate(ys)
        if i
    )
    area = f'<path d="{line}V101H0Z" fill="url(#area)"/>' if fill else ""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 100" preserveAspectRatio="none">
    <defs><linearGradient id="area" x2="0" y2="1"><stop stop-color="{color}" stop-opacity=".30"/>
    <stop offset="1" stop-color="{color}" stop-opacity="0"/></linearGradient></defs>{area}
    <path d="{line}" fill="none" stroke="{color}" vector-effect="non-scaling-stroke" stroke-width="2.2"/></svg>"""
    return f'<img class="curve" src="{image(svg)}" alt=""/>'


def plot(lines, fmt, selected=0):
    all_y = [v for _, ys, _ in lines for v in ys]
    low, high = min(all_y), max(all_y)
    pad = (high - low) * 0.15 or 1
    lo, hi = low - pad, high + pad
    markup = '<div class="plot money">' if high > 100000 else '<div class="plot">'
    for i in range(5):
        y = lo + (hi - lo) * i / 4
        markup += f'<div class="gridline" style="bottom:{3 + 94 * i / 4}%"><span>{fmt(y)}</span></div>'
    for name, ys, color in lines:
        markup += curve(ys, color, lo, hi, len(lines) == 1)
    for i, date in enumerate(dates):
        title = f"W{i + 1} · {date}"
        tip = "".join(
            f'<span style="color:{c}">{name} {fmt(ys[i])}</span>'
            for name, ys, c in lines
        )
        dots = "".join(
            f'<i style="bottom:{3 + 94 * (ys[i] - lo) / (hi - lo)}%;background:{c}"></i>'
            for _, ys, c in lines
        )
        pick = " picked" if i + 1 == selected else ""
        markup += f'<div class="point{pick}" tabindex="0" style="left:{100 * i / 7}%">{dots}<span>W{i + 1}</span><div>{title}{tip}</div></div>'
    html(markup + "</div>")


def section(title, caption):
    html(f'<div class="section-title">{title}</div><div class="muted">{caption}</div>')


def table(headers, rows):
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = ""
    for values_row in rows:
        body += "<tr>"
        for v in values_row:
            tone = "loss" if str(v).startswith("−₹") else ""
            body += f'<td class="{tone}">{escape(str(v))}</td>'
        body += "</tr>"
    html(
        f'<div class="scroll" tabindex="0"><table class="ledger"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
    )


with ops:
    comparisons_by_metric = comparisons()
    with st.container(key="metrics"):
        columns = st.columns([1, 1.36, 1, 1, 1, 1])
        for i, (title, value) in enumerate(kpi.items()):
            with columns[i]:
                st.metric(title, value)
                ys = [values(r)[i] for r in series]
                html(
                    '<div class="spark">'
                    + curve(ys, colors[i], min(ys), max(ys))
                    + "</div>"
                )
                if comparisons_by_metric:
                    tone, amount, reference = comparisons_by_metric[i]
                    html(f'<div class="delta {tone}"><b>{amount}</b> {reference}</div>')
    with st.container(key="insights"):
        trend, bridge = st.columns([1.8, 1])
        with trend:
            section(
                "Weekly performance",
                "All eight weeks · Select a point for the exact value",
            )
            measure = st.radio(
                "Trend metric",
                ["CM / order", "Orders", "AOV", "GMV", "Repeat", "On time"],
                horizontal=True,
                label_visibility="collapsed",
            )
            idx = list(kpi).index(measure)
            ys = [values(r)[idx] for r in series]
            fmt = [
                lambda v: f"{v:,.0f}",
                cash,
                cash,
                cash,
                lambda v: f"{v:.2f}%",
                lambda v: f"{v:.2f}%",
            ][idx]
            plot([(measure, ys, colors[idx])], fmt, week)
        with bridge:
            section("Margin per order", "After discounts, rider and packaging costs")
            scale = max(abs(variable), fixed / n, abs(margin), 1)
            for label, v, color in [
                ("Before store costs", variable, "#6adcc4"),
                ("Night store costs", -fixed / n, "#f3be72"),
                ("Contribution", margin, "#ff9f98" if margin < 0 else "#6adcc4"),
            ]:
                html(
                    f'<div class="cost">{label}<strong style="color:{color}">{cash(v)}</strong></div><div class="track"><div style="width:{100 * abs(v) / scale}%;background:{color}"></div></div>'
                )
            html(
                f'<div class="muted">Refunds of {cash(refunds)} represent {100 * refunds / gmv:.2f}% of GMV and are reported separately.</div>'
            )
    with st.container(key="breakdown"):
        section(
            "Contribution per order",
            "Ranked by city. Select one city in the overview to compare its stores."
            if city == "All"
            else f"{city} stores · Highest to lowest margin",
        )
        local = sorted(
            [select(c=c) for c in cities if city in ("All", c)],
            key=lambda r: r[7] / r[5],
            reverse=True,
        )
        if city == "All":
            margin_plot(local, 0)
        else:
            ranked = sorted(
                (
                    r
                    for r in cells
                    if r[:4] == [city, band, week, arm] and r[4] != "All"
                ),
                key=lambda r: r[7] / r[5],
                reverse=True,
            )
            margin_plot(ranked, 4)
        table(["City", *kpi], [[r[0], *metrics(r).values()] for r in local])
        drill = st.selectbox("Open stores in", cities if city == "All" else [city])
        stores = [
            r for r in cells if r[:4] == [drill, band, week, arm] and r[4] != "All"
        ]
        table(["Store", *kpi], [[r[4], *metrics(r).values()] for r in stores])
        st.download_button(
            "Download store CSV",
            data=export_stores(stores),
            file_name=f"night-owl-{drill}-{band}-{'W' + str(week) if week else 'all-weeks'}-{arm}.csv",
            mime="text/csv",
            icon=":material/download:",
            on_click="ignore",
        )
    st.caption(
        "Shares use the same filters across all hours. Rate changes are in percentage points (pp). Repeat counts buyers with two or more orders in the selection. Each sparkline shows weeks 1–8. Store costs include open nights without orders. GMV is before refunds. CM means contribution margin and AOV means average order value."
    )

non_night, night_buyers = a["cohorts"]
window, prediction, forecast_error = a["forecast"]
day_effect = a["metrics"]["Day orders / user"]
day_comparison = (
    f"Night buyers averaged {night_buyers[0]:.3f} daytime orders each, "
    f"compared with {non_night[0]:.3f} for everyone else. "
    "Customers chose when to shop, so this comparison cannot establish a habit."
)
forecast_text = (
    f"Expect {prediction:,} night orders a week, or {4 * prediction:,} over four weeks, "
    "if the fee mix stays the same. Only eight weeks of history are available."
)
orders = a["metrics"]["Orders / user"]
waiver = a["metrics"]["Variable CM / user"]
fee_summary = (
    f"Free delivery lifted night orders per assigned customer by {(orders[1] / orders[0] - 1) * 100:.3f}% "
    f"but reduced variable contribution by ₹{-waiver[2]:.2f} per customer."
)

with trial:
    with st.container(key="study"):
        html(
            '<div class="eyebrow">Randomized test · 42,000 assigned customers</div>'
            '<div class="lead">More orders, lower contribution</div>'
            f'<div class="summary">{fee_summary}</div>'
        )
        st.caption(
            "20,902 control · 21,098 free delivery · Includes non-buyers. Overview filters do not change the experiment."
        )
    with st.container(key="compare"):
        section("The initial lift faded", "Night orders per 1,000 assigned customers")
        html('<div class="legend"><span>Free delivery</span><span>Control</span></div>')
        plot(
            [
                ("Free", [r[1] * 1000 for r in a["weekly"]], colors[0]),
                ("Control", [r[0] * 1000 for r in a["weekly"]], colors[1]),
            ],
            lambda v: f"{v:.2f}",
        )
        st.caption(
            f"The weekly gap shrank by {-1000 * a['novelty'][2]:.2f} orders per 1,000 users from weeks 1–4 to weeks 5–8 "
            f"(95% interval for the decline, {-1000 * a['novelty'][4]:.2f} to {-1000 * a['novelty'][3]:.2f}). "
            "By week 8 the gap was close to zero. Its 95% interval spans −6.32 to +6.27 per 1,000."
        )
    with st.container(key="effects"):
        section(
            "Experiment results",
            "Differences are free delivery minus control. Rate differences use percentage points.",
        )
        table(
            ["Metric", "Control", "Free", "Difference", "95% interval", "p-value"],
            [
                [
                    k,
                    f"{c:.4f}",
                    f"{f:.4f}",
                    f"{d:+.4f}",
                    f"{lo:.4f} to {hi:.4f}",
                    f"{p:.3g}",
                ]
                for k, (c, f, d, lo, hi, p) in a["metrics"].items()
            ],
        )
        st.caption(
            "AOV and order frequency among buyers depend on who converted. Use contribution per assigned customer to assess the waiver. See the report for balance checks and uncertainty."
        )

        st.caption(
            f"Balance checks found no clear imbalance in the 50/50 split (p = {a['balance'][0]:.3f}), "
            f"city mix (p = {a['balance'][1]:.3f}) or prior orders (p = {a['metrics']['Prior orders / user'][5]:.3f})."
        )
    with st.container(key="daytime"):
        section("Do night buyers order more by day?", day_comparison)
        table(
            [
                "Customer group",
                "People",
                "Pre-launch orders / user",
                "Day orders / user since launch",
            ],
            [
                [name, f"{size:,.0f}", f"{prior:.3f}", f"{day:.3f}"]
                for name, (day, prior, size) in zip(
                    ["No night orders", "At least one night order"], a["cohorts"]
                )
            ],
        )
        st.caption(
            f"The randomized fee test also found no clear change in daytime demand. "
            f"The estimated difference was {day_effect[2]:+.3f} orders per assigned user "
            f"(95% interval {day_effect[3]:.3f} to {day_effect[4]:.3f})."
        )
    with st.container(key="outlook"):
        section("Four-week night forecast", forecast_text)
        table(
            ["Week starting in 2026", "Forecast orders", "Running total"],
            [
                [date, f"{prediction:,}", f"{prediction * step:,}"]
                for step, date in enumerate(("23 Nov", "30 Nov", "7 Dec", "14 Dec"), 1)
            ],
        )
        st.caption(
            f"A {window}-week lookback gave the smallest mean absolute error "
            f"across four one-week forecasts for weeks 5–8. It missed by {forecast_error:g} orders on average, "
            f"compared with {a['mae']['2']:g} for a two-week average and {a['mae']['4']:g} for four weeks. "
            "Reforecast if the waiver ends."
        )

with ask:
    history = st.session_state.setdefault("questions", [])
    with st.container(key="assistant"):
        html(
            '<div class="assistant-logo"></div><div class="lead">Ask the data</div>'
            '<div class="summary">Explore this selection or open any of the 12 study answers with its SQL.</div>'
        )
        st.caption("Overview filters · " + scope)
        with st.form("ask", clear_on_submit=True, border=False):
            question = st.text_input(
                "Question",
                max_chars=180,
                placeholder="What was the margin?",
                label_visibility="collapsed",
            )
            sent = st.form_submit_button("Ask")
        with st.container(key="suggestions"):
            quick = st.columns(3)
            for col, prompt in zip(
                quick, ["Explain margin", "Compare cities", "Q12 · Fee lift"]
            ):
                if col.button(prompt, use_container_width=True):
                    question = prompt.split(" · ")[0]
                    sent = True
        with st.container(key="study_prompts"):
            prompts = [
                ("Day orders", "Do night buyers order more by day?"),
                ("Forecast", "4-week forecast"),
                ("Fee impact", "Did free delivery work?"),
            ]
            for col, (title, prompt) in zip(st.columns(3), prompts):
                if col.button(title, use_container_width=True):
                    question = prompt
                    sent = True
        with st.expander("All 12 questions and SQL"):
            pick = st.selectbox(
                "Study question", source["answers"], format_func=lambda r: r["question"]
            )
            if st.button("Show answer"):
                question = "Q" + pick["question"][:2].lstrip("0")
                sent = True
        st.caption(
            "Local lookup from verified aggregates. No external model or data upload. Change filters in Overview."
        )
    if sent and question.strip():
        query = question.strip().lower()
        request = re.fullmatch(r"q(?:uestion)?\s*0?(1[0-2]|[1-9])", query)
        wrong_filter = any(
            re.search(r"\b" + name.lower() + r"\b", query)
            for name in cities + ["Day", "Night", "control", "free delivery"]
            if name not in [city, band, arm.replace("_", " ")]
        )
        specified = re.search(r"\bw(?:eek)?\s*(\d+)\b", query)
        label = scope
        local_request = (
            specified
            or re.search(r"\b(store|city|cities|selected|selection)\b", query)
            or any(c.lower() in query for c in cities)
        )
        if request:
            reply = int(request[1])
            label = "Full study"
        elif "forecast" in query:
            label = "Full study · Night demand"
            if local_request or re.search(
                r"daytime|\bday\b|free delivery|control|margin|gmv|aov", query
            ):
                reply = "The forecast covers night orders across all cities and both fee groups only."
            else:
                reply = forecast_text
        elif not local_request and (
            query == "daytime demand"
            or re.search(r"night[- ]+(buyers|users|customers|shoppers)", query)
            and re.search(r"\bday(time)?\b", query)
        ):
            label = "Full study · Daytime demand"
            reply = day_comparison
        elif (
            not local_request
            and re.search(r"free delivery|fee waiver", query)
            and re.search(r"work|impact|effect|worth|lift|successful|control", query)
        ):
            label = "Full study · Fee experiment"
            reply = (
                fee_summary
                + f" The 95% interval for the loss was ₹{-waiver[4]:.2f} to ₹{-waiver[3]:.2f} per user."
            )
        elif re.search(
            r"night[- ]+(buyers|users|customers|shoppers)", query
        ) and re.search(r"\bday(time)?\b", query):
            reply = "The daytime comparison covers the whole study. Choose Day orders for that result."
            label = "Full study · Daytime demand"
        elif wrong_filter or (specified and int(specified[1]) != week):
            reply = "Change the filters to match this question, then ask it again."
        elif "compare cities" in query or "best city" in query or "worst city" in query:
            label = "All cities · " + " · ".join(scope.split(" · ")[1:])
            ranked = sorted(
                cities, key=lambda c: select(c=c)[7] / select(c=c)[5], reverse=True
            )
            reply = "Contribution per order, highest first. " + " · ".join(
                c + " " + metrics(select(c=c))["CM / order"] for c in ranked
            )
        elif (
            "store cost" in query
            or "explain margin" in query
            or "why" in query
            and any(s in query for s in ["margin", "loss", "losing"])
        ):
            reply = f"Each order contributed {cash(variable)} before store costs. Subtracting {cash(fixed / n)} per order leaves {cash(margin)}. Across {n:,} orders, store costs totaled {cash(fixed)}."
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
        with st.chat_message("user", avatar=":material/person:"):
            st.text(question)
        with st.chat_message("assistant", avatar=assets["owl"]):
            st.caption(label)
            if isinstance(reply, int):
                record = source["answers"][reply - 1]
                st.write(record["question"])
                st.table(answer_rows(record))
                st.code(record["sql"], language="sql")
            else:
                st.write(reply)
