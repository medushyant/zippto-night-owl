"""Check the published dashboard snapshot without downloading the raw dataset.

Run from the repository root: python -m unittest test_public_exports
These checks catch stale or malformed exports; they do not replace the
ledger and dashboard tests that rebuild the data from SQL.
"""

import json
import unittest
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(path):
    return json.loads((ROOT / path).read_text(), parse_float=Decimal)


class PublicExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = load("docs/summary.json")

    def test_answers_and_experiment_match_separate_exports(self):
        expected = load("output/answers.json")
        actual = self.snapshot["answers"]
        self.assertEqual(len(actual), 12)
        self.assertEqual(len(actual), len(expected))
        for dashboard, exported in zip(actual, expected):
            with self.subTest(question=exported["question"]):
                # The dashboard serializes DuckDB Decimal net GMV as numbers;
                # the standalone answer file serializes those values as strings.
                def normalize(record):
                    return {
                        **record,
                        "rows": [
                            [
                                Decimal(str(value)) if column == "net_gmv" else value
                                for column, value in zip(record["columns"], row, strict=True)
                            ]
                            for row in record["rows"]
                        ],
                    }
                self.assertEqual(normalize(dashboard), normalize(exported))
        self.assertEqual(self.snapshot["analysis"], load("output/experiment.json"))

    def test_every_filter_cell_has_valid_denominators(self):
        seen = set()
        self.assertTrue(self.snapshot["cells"])
        for row in self.snapshot["cells"]:
            self.assertEqual(len(row), 13)
            city, band, week, arm, store, orders, gmv, _cm, on_time, buyers, repeat, refunds, fixed = row
            key = (city, band, week, arm, store)
            with self.subTest(filters=key):
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertIn(band, ("All", "Day", "Night"))
                self.assertIn(week, range(9))
                self.assertIn(arm, ("All", "control", "free_delivery"))
                self.assertGreater(orders, 0)
                self.assertGreater(gmv, 0)
                self.assertGreater(buyers, 0)
                self.assertTrue(0 <= on_time <= orders)
                self.assertTrue(0 <= repeat <= buyers <= orders)
                self.assertLessEqual(buyers + repeat, orders)
                self.assertGreaterEqual(refunds, 0)
                self.assertGreaterEqual(fixed, 0)
                if band == "Day":
                    self.assertEqual(fixed, 0)

    def test_launch_metrics_agree_with_answer_rows(self):
        cells = {tuple(row[:5]): row[5:] for row in self.snapshot["cells"]}
        answers = self.snapshot["answers"]

        def rounded(value, places):
            return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)

        def value_for(question, band):
            return dict(answers[question - 1]["rows"])[band]

        for band in ("Day", "Night"):
            orders, gmv, cm, on_time, _buyers, _repeat, refunds, _fixed = (
                cells["All", band, 0, "All", "All"]
            )
            with self.subTest(band=band):
                self.assertEqual(rounded(gmv / orders, 2), value_for(4, band))
                self.assertEqual(rounded(100 * Decimal(on_time) / orders, 4), value_for(5, band))
                self.assertEqual(rounded(cm / orders, 2), value_for(6, band))
                self.assertEqual(rounded(100 * refunds / gmv, 4), value_for(9, band))
        night_orders, _, _, _, night_buyers, repeats, _, _ = cells["All", "Night", 0, "All", "All"]
        all_orders = cells["All", "All", 0, "All", "All"][0]
        self.assertEqual(rounded(100 * Decimal(night_orders) / all_orders, 4), answers[2]["rows"][0][0])
        self.assertEqual(rounded(100 * Decimal(repeats) / night_buyers, 4), answers[7]["rows"][0][0])


if __name__ == "__main__":
    unittest.main()
