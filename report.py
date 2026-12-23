"""Regenerate the seven-page decision report from the pinned case data."""

import json
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen.canvas import Canvas

from analysis import analyse
from build import answers, build

db = build()
db.execute(Path("sql/diagnostics.sql").read_text())
qa = answers(db)
study = analyse(db)
if json.loads(json.dumps(qa, default=str)) != json.loads(
    Path("output/answers.json").read_text()
):
    raise ValueError("Refresh output/answers.json with python build.py")
rows = db.sql("SELECT * FROM economics ORDER BY market,band").fetchall()
paid = db.sql("SELECT * FROM paid_scenario ORDER BY cm DESC").fetchall()
audit = db.sql("FROM audit").fetchall()[0]
out = Path("output/pdf/Night-Owl.pdf")
out.parent.mkdir(exist_ok=True, parents=True)
W, H = A4
c = Canvas(str(out), pagesize=A4)
c.setTitle("Zippto Night Owl | Contribution and the delivery fee")
c.setAuthor("Night Owl analytics")
navy = "#0B302F"
green = "#007864"
pale = "#E6F5EF"
ink = "#153B39"
muted = "#45615F"
rule = "#D6E6E1"
red = "#AE402F"
white = "#FFFFFF"
regular = "Helvetica"
bold = "Helvetica-Bold"
mono = "Courier"
left = 38
right = W - left
width = right - left
dashboard = "https://medushyant.github.io/zippto-night-owl/"
repo = "https://github.com/medushyant/zippto-night-owl"


def rect(x, y, w, h, col):
    c.setFillColor(HexColor(col))
    c.rect(x, H - y - h, w, h, stroke=0, fill=1)


def txt(x, y, s, size=10, col=ink, font=regular, align="left"):
    s = str(s)
    length = c.stringWidth(s, font, size)
    assert (
        x + length <= W - 25 if align == "left" else x - length >= 25
    ) and y < H - 14, (s, length, y)
    c.setFont(font, size)
    c.setFillColor(HexColor(col))
    (c.drawString if align == "left" else c.drawRightString)(x, H - y, s)


def para(y, s, x=left, w=width, size=10.5, col=ink, leading=15):
    for line in simpleSplit(s, regular, size, w):
        txt(x, y, line, size, col)
        y += leading
    return y


def title(y, s):
    txt(left, y, s, 14, navy, bold)


def page(i, area, headline, sub):
    if i > 1:
        c.showPage()
    c.bookmarkPage(f"p{i}")
    c.addOutlineEntry(area, f"p{i}")
    rect(0, 0, W, 6, green)
    txt(left, 37, "ZIPPTO    /    NIGHT OWL", 10, green, bold)
    txt(right, 37, area.upper(), 9, muted, bold, "right")
    txt(left, 81, headline, 24, navy, bold)
    txt(left, 104, sub, 10, muted)
    rect(left, 792, width, 1, rule)
    txt(left, 811, "Zippto v1.1    /    IST    /    INR", 9, muted)
    for x, s, link in [(255, "Dashboard", dashboard), (329, "Source & SQL", repo)]:
        txt(x, 811, s, 9, green, bold)
        c.linkURL(link, (x, H - 815, x + 68, H - 798), relative=0)
    txt(right, 811, f"{i:02}   /   07", 9, muted, bold, "right")


def table(y, head, data, proportions, h=24, size=9.3, nleft=1):
    assert sum(proportions) == 100
    for i, row in enumerate([head, *data]):
        rect(left, y, width, h, navy if not i else ("#F0F7F5" if i % 2 else white))
        x = left
        for j, (s, f) in enumerate(zip(row, proportions, strict=True)):
            w = f * width / 100
            s = str(s)
            font = bold if not i or not j else regular
            assert c.stringWidth(s, font, size) < w - 8, (s, w)
            color = white if not i else red if s.startswith("-") else ink
            txt(
                x + 6 if j < nleft else x + w - 6,
                y + h * 0.5 + size * 0.32,
                s,
                size,
                color,
                font,
                "left" if j < nleft else "right",
            )
            x += w
        y += h
    rect(left, y, width, 0.7, rule)
    return y


def note(y, label, body, h=83):
    rect(left, y, width, h, pale)
    rect(left, y, 3, h, green)
    txt(left + 15, y + 21, label, 11, green, bold)
    end = para(y + 40, body, left + 15, width - 30, 10, ink, 14)
    assert end - 8 <= y + h, (label, end, y + h)


def pval(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


page(
    1,
    "CFO memo",
    "End blanket free delivery at night",
    "Decision for operations and growth     /     Eight launch weeks from 28 Sep to 22 Nov 2026",
)
rect(left, 128, width, 93, navy)
txt(left + 17, 151, "RECOMMENDATION", 9, "#78DFC2", bold)
txt(
    left + 17, 177, "Keep a paid pilot in Bengaluru. Freeze expansion.", 16, white, bold
)
para(
    198,
    "Test fewer open stores in Hyderabad and Gurugram. Keep Mumbai under review.",
    left + 17,
    width - 30,
    10.5,
    white,
)
for i, (number, label) in enumerate(
    [
        ("-631,513", "INR night contribution"),
        ("-21.52", "INR per night order"),
        ("+97.17", "INR per day order"),
    ]
):
    x = left + i * 177
    txt(x, 261, number, 22, red if i < 2 else green, bold)
    txt(x, 279, label, 9.6, muted)
for i, (heading, body) in enumerate(
    [
        (
            "Store coverage costs more than night demand supports",
            "After riders and packaging, one night order contributes INR 48.71. Store costs absorb INR 70.23. At this mix, each open store needs 47.2 orders per night to break even. It gets 32.7 on average.",
        ),
        (
            "The fee waiver bought orders at a loss",
            "Free delivery increased night orders per assigned user by 14.855%. Variable contribution fell by INR 12.48 per user (95% interval from -14.16 to -10.80). The order advantage faded by week eight.",
        ),
        (
            "Only Bengaluru shows a clear path at the regular fee",
            "Applying paid-user results to each city at current capacity suggests eight-week contribution of INR 75,430 in Bengaluru. Even at the regular fee, Hyderabad and Gurugram would each lose over INR 200,000.",
        ),
    ]
):
    y = 320 + i * 85
    txt(left, y, f"0{i + 1}", 13, green, bold)
    txt(left + 35, y, heading, 12.4, navy, bold)
    para(y + 19, body, left + 35, width - 36, 10.5)
title(581, "Risks to the decision")
para(
    603,
    "Closing a store saves money only if staffing costs can be avoided. Fewer stores could lengthen routes, hurt service or shift orders to daytime. The fee test cannot establish what closing nights would do. Repeat use alone does not prove that night delivery creates a habit.",
)
note(
    675,
    "Next decision in four weeks",
    "Randomize comparable store areas to full or reduced night coverage at the regular fee. Retain coverage where total incremental contribution after avoidable costs is positive. Track daytime sales, refunds and on-time delivery alongside it.",
    95,
)

page(
    2,
    "Unit economics",
    "The shortfall comes from store costs",
    "Per delivered order, INR     /     Day runs from 04:00 to midnight. Night runs from 00:00 to before 04:00.",
)
title(143, "From basket value to contribution")
table(
    159,
    [
        "Market",
        "Band",
        "Orders",
        "GMV",
        "Disc.",
        "Fee",
        "Rev.",
        "Rider",
        "Pack",
        "Store",
        "CM",
    ],
    [[m, b, f"{n:,}", *[f"{v:.2f}" for v in vals[:8]]] for m, b, n, *vals in rows],
    [13, 8, 10, 10, 8, 8, 10, 8, 7, 9, 9],
    21,
    8.35,
    2,
)
para(
    411,
    "Revenue equals 22% of (GMV less discount) plus the collected delivery fee. Deduct the rider rate at the local order hour, INR 7 packaging and the allocated night bill. CM is contribution before any other overhead. Rows use unrounded totals.",
    size=10,
)
para(
    463,
    "Each of 16 enabled stores costs INR 2,300 on each of 56 nights. The date grid bills all 896 store-nights, including idle ones. None was empty. The INR 2,060,800 total is spread within each store-night. Only SBEN01 finished above zero, by INR 637 over eight weeks.",
    size=10,
)
title(529, "What if every user paid the INR 25 fee?")
table(
    544,
    ["Market", "Orders", "Full CM", "Estimated 95% range"],
    [
        [market, f"{n:,.0f}", f"{cm:,.0f}", f"{cm - h:,.0f} to {cm + h:,.0f}"]
        for market, n, cm, h in paid
    ],
    [24, 17, 20, 39],
    21,
    9.5,
)
para(
    671,
    "Multiply each city’s control mean variable CM by its assigned population, then subtract the actual city bill. The four cities would still lose about INR 368,029. Ranges use 1.96 control standard errors scaled to city size. They omit capacity changes, spillovers and future shifts in demand.",
    size=10,
)
para(
    739,
    "Refund sensitivity. The cost sheet accounts for refunds in net GMV separately. Reversing another 22% of refunded GMV would change night CM to -24.36 and day CM to +94.88 per order.",
    size=10,
    col=muted,
)

page(
    3,
    "Randomized fee test",
    "Order frequency rose. Margin fell.",
    "Control had 20,902 assignments and 13,589 night orders. Free delivery had 21,098 and 15,754.",
)
title(142, "Did assignment look balanced?")
para(
    164,
    "One assignment per customer. A 50/50 split test gives p = 0.339. City mix gives p = 0.492 by chi-square. Prior orders differed by -0.007 per user (p = 0.826). All observed night fees match assignment. These checks cannot rule out spillovers or hidden imbalances.",
)
title(232, "Free delivery minus control")


def metricrow(name, vals):
    a, b, d, lo, hi, p = vals
    return [name, f"{a:.3f}", f"{b:.3f}", f"{d:+.3f}", f"{lo:.3f} to {hi:.3f}", pval(p)]


table(
    250,
    ["Outcome", "Control", "Free", "Change", "95% interval", "p"],
    [metricrow(k, v) for k, v in study["metrics"].items()],
    [25, 13, 13, 13, 25, 11],
    25,
    9.2,
)
para(
    521,
    "Conversion means at least one delivered night order. Its change is in percentage points. Frequency and AOV cover night orders unless labelled otherwise. All CM includes both day and night. Money is in INR.",
    size=9.6,
    col=muted,
    leading=13,
)
note(
    577,
    "The primary comparison includes all 42,000 assigned users",
    "The lift was 0.0966 extra orders per user. The conversion interval covers zero, as does the AOV interval. Buyers in the free arm ordered more often. Buyer status can change with treatment, so the buyer-only comparison is descriptive.",
    94,
)
title(704, "How to read the intervals")
para(
    725,
    "Each user contributes one observation, including zero orders. Ratio estimates use the delta method on user-level totals. Tests are two-sided normal approximations with pointwise intervals. Interpret secondary outcomes cautiously. Shared fixed costs make loaded CM comparisons descriptive.",
    size=10,
)

page(
    4,
    "Demand and repeat use",
    "The early increase faded",
    "Weekly difference in delivered night orders per 1,000 assigned users. Lines show pointwise 95% intervals.",
)
for v in [-5, 0, 10, 20, 30, 40]:
    y = 303 - 4 * v
    rect(73, y, 473, 0.9, muted if v == 0 else rule)
    txt(63, y + 3, str(v), 9, muted, regular, "right")
for i, (_, _, m, lo, hi, _) in enumerate(study["weekly"]):
    x = 100 + i * 60
    a, b, mid = 303 - 4000 * hi, 303 - 4000 * lo, 303 - 4000 * m
    rect(x - 1, a, 2, b - a, green)
    for v in (a, b):
        rect(x - 5, v, 10, 1, green)
    c.setFillColor(HexColor(navy))
    c.circle(x, H - mid, 4, stroke=0, fill=1)
    txt(x - 9, 346, f"W{i + 1}", 9, ink, bold)
    txt(x - 11, a - 9, f"{m * 1000:+.2f}", 9, green, bold)
para(
    375,
    "For each user, subtract the weekly average in weeks 1-4 from the average in weeks 5-8. The difference in these changes between arms was -11.9 orders per 1,000 users per week (95% interval -15.9 to -7.9, p < 0.001). This is consistent with novelty. Other time-varying responses could also explain it.",
    size=10.2,
)
title(450, "Do night buyers also order more during the day?")
table(
    467,
    ["Customer group", "Users", "Pre-launch orders / user", "Day orders / user"],
    [
        [name, f"{n:,.0f}", f"{prior:.3f}", f"{day:.3f}"]
        for name, (day, prior, n) in zip(
            ["No night orders", "Night buyers"], study["cohorts"]
        )
    ],
    [27, 16, 31, 26],
    22,
)
para(
    554,
    "Of 8,968 night buyers, 7,687 repeated at night. Their daytime use was almost identical to everyone else’s. This grouping is self-selected. The randomized fee comparison also shows no clear daytime lift (+0.033 orders per user, p = 0.275).",
    size=10.2,
)
title(628, "Four-week demand forecast at the existing fee mix")
table(
    644,
    ["Week starting", "23 Nov", "30 Nov", "7 Dec", "14 Dec", "Total"],
    [
        [
            "Night deliveries",
            *([f"{study['forecast'][1]:,}"] * 4),
            f"{4 * study['forecast'][1]:,}",
        ]
    ],
    [25, 15, 15, 15, 15, 15],
    22,
)
para(
    710,
    "For weeks 5-8, predict each week using only earlier weeks. Using the previous week gave mean absolute error of 55 orders versus 77.5 for a two-week mean and 89.1 for four weeks. Hold week 8 flat for planning. Four validation points cannot establish seasonal accuracy or reliable multi-week bounds.",
    size=10.2,
)

page(
    5,
    "Data quality and AI use",
    "From raw rows to delivered orders",
    "Source archive v1.1     /     3 Aug to 22 Nov 2026     /     The launch cutoff is 28 Sep at midnight IST.",
)
raw, city, utc, changed, event, tests, cancel, refund, n, post = audit


def cnt(label, before, affected, after):
    return [label, *[f"{i:,}" for i in (before, affected, after)]]


table(
    137,
    ["Operation", "Before", "Affected", "After"],
    [
        cnt("Use store city for spelling variants", raw, city, raw),
        cnt("Convert legacy UTC to IST", raw, utc, raw),
        cnt("Collapse duplicate events", raw, raw - event, event),
        cnt("Exclude test activity", event, tests, event - tests),
        cnt(
            "Exclude non-test cancellations",
            event - tests,
            cancel,
            event - tests - cancel,
        ),
        cnt("Separate and link refund credits", event - tests - cancel, refund, n),
        cnt("Restrict to launch period", n, n - post, post),
    ],
    [52, 16, 16, 16],
    25,
)
para(
    359,
    "City and clock flags overlap. The store ID resolves labels such as BLR and Bangalore. Legacy timestamps ending in Z get 330 minutes added. App times already use IST. Skipping conversion would switch 17,710 raw rows between day and night.",
    size=10.4,
)
para(
    423,
    "Remove source metadata and collapse equal normalized records. A raw distinct would remove only 1,133 rows. Check that every event ID is now unique. The 900 test events include 870 delivered and 30 cancelled records.",
    size=10.4,
)
para(
    485,
    "Strip the -R suffix from negative refund records and join the positive refund amount to its original delivery. All 10,005 matched. A credit changes net GMV and the refund share. It cannot create an order, rider payment or new packaging charge.",
    size=10.4,
)
title(559, "Where AI helped and where it was wrong")
para(
    583,
    "Codex helped draft the SQL, statistical comparisons, dashboard, tests and report. A first query used a conditional count on a left join. Customers without deliveries had null counts, so averaging silently dropped 4,420 assigned people. That overstated the free arm at 0.83434 orders per user.",
    size=10.4,
)
note(
    655,
    "Check the denominator independently",
    "A filtered count returns zero for each non-buyer. Dividing 15,754 by 21,098 gives 0.746706. Dividing 13,589 by 20,902 gives 0.650129. Regression tests require all 42,000 counts, match the store calendar to the bill and compare selected dashboard cells with direct SQL.",
    105,
)


def result_lines(i, rows):
    if i == 2:
        return [
            f"{rank}. {m}    {float(v):,.2f}" for rank, (m, v) in enumerate(rows, 1)
        ]
    if i == 12:
        f, v, lift = rows[0]
        return [f"Free   {f:.6f}      Control   {v:.6f}      Lift   +{lift:.4f}%"]
    prec = 4 if i in (3, 5, 8, 9) else 2

    def fmt(v):
        if isinstance(v, int):
            return f"{v:,}"
        if isinstance(v, str):
            return v
        return f"{v:,.{prec}f}" + ("%" if prec == 4 else "")

    return ["       ".join("   ".join(map(fmt, r)) for r in rows)]


for start, pg in [(0, 6), (6, 7)]:
    page(
        pg,
        "Answer table  /  DuckDB",
        f"Business questions {start + 1} to {start + 6}",
        "Run sql/ledger.sql first. Questions 1, 10 and 11 use all 16 weeks. The other answers cover the launch period.",
    )
    y = 131
    for i, q in enumerate(qa[start : start + 6], start + 1):
        rect(left, y, width, 22, pale)
        txt(left + 8, y + 15, q["question"], 10.1, navy, bold)
        y += 39
        for s in result_lines(i, q["rows"]):
            txt(left + 8, y, s, 10.3, green, bold)
            y += 14
        y += 2
        for s in q["sql"].splitlines():
            txt(left + 8, y, s, 9.2, ink, mono)
            y += 12
        y += 17
    assert y < 810, y
    txt(
        left,
        773,
        "The exact SQL, column names and machine-readable answers are in output/answers.json.",
        9.4,
        muted,
    )
c.save()
print(out)
