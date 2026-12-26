"""Run from the repository root. Only aggregate outputs leave the local database."""

import json
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

import duckdb

URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip"
DIGEST = "51695f151f550dbf3268389acac242c2fae7973002977125c353b34df342946e"


def build():
    path = Path("data/zippto.zip")
    path.parent.mkdir(exist_ok=True)
    if not path.exists():
        path.write_bytes(urlopen(URL, timeout=60).read())
    if sha256(path.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("Unexpected archive, check v1.1")
    with ZipFile(path) as z:
        for name in [
            "customers.csv",
            "experiment_assignment.csv",
            "stores.csv",
            "orders.csv",
            "cost_sheet.json",
            "cost_rider_by_hour.csv",
            "riders.csv",
        ]:
            (path.parent / name).write_bytes(z.read(name))
    db = duckdb.connect()
    db.execute(Path("sql/ledger.sql").read_text())
    checks = {
        "conflicting events": "select count(*)-count(distinct order_id) from normal",
        "lost delivery": "select (select count(*) from delivered)-(select count(*) from priced)",
        "unlinked refund": "select count(*) from normal a anti join delivered b on a.order_id=b.order_id||'-R' where status='REFUNDED'",
        "unknown source": "select count(*) from raw where (source_system='legacy_pos') != ends_with(created_at,'Z')",
        "assignment collisions": "select count(*)-count(distinct customer_id) from arms",
        "missing outcomes": "select count(*) from priced where ontime is null or variable_cm is null or arm is null",
        "night ledger gap": "select abs((select sum(fixed) from ledger)-(select sum(charge) from nights))>0.001",
        "incorrect store calendar": "select count(*)<>896 from nights",
        "unreconciled cohort": "select count(*)<>42000 from users",
        "invalid night store": "select count(*) from launched where band='Night' and not night_enabled",
    }
    for label, q in checks.items():
        if db.sql(q).fetchall()[0][0]:
            raise ValueError(label)
    return db


def answers(db):
    results = []
    for stmt in Path("sql/answers.sql").read_text().split(";"):
        if not stmt.strip():
            continue
        title, q = stmt.strip().split("\n", 1)
        table = db.sql(q)
        results.append(
            {
                "question": title[3:],
                "sql": q,
                "columns": table.columns,
                "rows": table.fetchall(),
            }
        )
    return results


if __name__ == "__main__":
    db = build()
    rows = answers(db)
    Path("output").mkdir(exist_ok=True)
    Path("output/answers.json").write_text(
        json.dumps(rows, indent=2, default=str) + "\n"
    )
    for x in rows:
        print(x["question"], x["rows"])
    print(db.sql("select count(*) from nights where orders=0").fetchall())
