"""Recompute all twelve published answers without using DuckDB or its ledger."""

import json
from pathlib import Path

import pandas as pd
import pytest

from build import build


def reconcile(folder):
    def csv(name):
        return pd.read_csv(folder / (name + ".csv"))

    orders = csv("orders")
    answers = [
        item["rows"] for item in json.loads(Path("output/answers.json").read_text())
    ]
    assert len(answers) == 12
    utc = orders.created_at.str.endswith("Z")
    assert answers[10] == [[utc.sum()]]
    local = pd.to_datetime(orders.loc[~utc, "created_at"])
    converted = pd.to_datetime(orders.loc[utc, "created_at"], utc=True)
    orders["time"] = pd.concat(
        [local, converted.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)]
    )
    assert answers[9] == [[orders.order_id.duplicated().sum()]]
    events = orders.drop_duplicates("order_id").set_index("order_id")
    events = events[~events.is_test]
    delivered = events[events.status == "DELIVERED"]
    assert answers[0] == [[len(delivered)]]
    d = delivered[delivered.time >= "2026-09-28"].copy()
    stores = csv("stores").set_index("store_id")
    d["city"] = d.store_id.map(stores.city)
    refunds = events[events.status == "REFUNDED"].gmv
    refunds.index = refunds.index.str.removesuffix("-R")
    assert refunds.index.isin(delivered.index).all() and (refunds < 0).all()
    d["returned"] = -refunds.reindex(d.index, fill_value=0)
    city_net = (d.gmv - d.returned).groupby(d.city).sum().sort_values(ascending=False)
    assert answers[1] == [[city, f"{value:.2f}"] for city, value in city_net.items()]
    night = d.time.dt.hour < 4
    assert answers[2] == [[round(100 * night.mean(), 4)]]

    costs = json.loads((folder / "cost_sheet.json").read_text())
    rider = csv("cost_rider_by_hour").set_index("hour").rider_cost_per_order
    d["variable"] = (
        (d.gmv - d.discount) * costs["gross_margin_on_goods"]
        + d.delivery_fee
        - d.time.dt.hour.map(rider)
        - costs["packaging_cost_per_order"]
    )
    assert d.variable.notna().all()
    # Subtract the full calendar bill directly, independent of per-order allocations.
    bill = (
        stores.night_enabled.groupby(stores.city).sum()
        * 56
        * costs["night_store_cost_per_store_per_night_inr"]
    )
    for i, (label, part, fixed) in enumerate(
        [("Day", d[~night], 0), ("Night", d[night], bill.sum())]
    ):
        assert answers[3][i] == [label, round(part.gmv.mean(), 2)]
        assert answers[4][i] == [
            label,
            round(100 * (part.delivered_minutes <= part.promised_minutes).mean(), 4),
        ]
        assert answers[5][i] == [
            label,
            round((part.variable.sum() - fixed) / len(part), 2),
        ]
        assert answers[8][i] == [
            label,
            round(100 * part.returned.sum() / part.gmv.sum(), 4),
        ]
    nights = d[night]
    by_city = nights.groupby("city").variable
    cm = (by_city.sum() - bill) / by_city.size()
    assert answers[6] == [[cm.idxmin(), round(cm.min(), 2)]]
    counts = nights.customer_id.value_counts()
    assert answers[7] == [[round(100 * (counts >= 2).mean(), 4)]]

    groups = csv("experiment_assignment").set_index("customer_id").experiment_group
    assert groups.index.is_unique and nights.customer_id.isin(groups.index).all()
    rate = nights.customer_id.map(groups).value_counts() / groups.value_counts()
    f, c = rate.free_delivery, rate.control
    assert answers[11] == [[round(f, 6), round(c, 6), round(100 * (f / c - 1), 4)]]
    variable = (
        nights.groupby("customer_id").variable.sum().reindex(groups.index, fill_value=0)
    )
    stats = variable.groupby(groups).agg(["mean", "sem"])
    diff = stats.loc["free_delivery", "mean"] - stats.loc["control", "mean"]
    span = 1.96 * (stats["sem"] ** 2).sum() ** 0.5
    study = json.loads(Path("output/experiment.json").read_text())
    assert study["metrics"]["Variable CM / user"][2:5] == pytest.approx(
        [diff, diff - span, diff + span], abs=0.0001
    )


def test_source_reconciliation():
    folder = Path("data")
    if not (folder / "orders.csv").exists():
        build().close()
    reconcile(folder)
