"""Read the actual checked-in PDF and compare each answer to its fresh query."""

import json
import re
from decimal import Decimal
from pathlib import Path

from pypdf import PdfReader

from build import answers, build


def test_pdf_answer_table_and_memo():
    report = PdfReader("output/pdf/Night-Owl.pdf")
    pages = [" ".join(page.extract_text().split()) for page in report.pages]
    assert len(pages) == 7 and "CFO MEMO" in pages[0]
    assert all("CFO MEMO" not in page for page in pages[1:])

    fresh = answers(build())
    assert len(fresh) == 12
    assert json.loads(json.dumps(fresh, default=str)) == json.loads(
        Path("output/answers.json").read_text()
    )
    for index, q in enumerate(fresh):
        page = pages[5 + index // 6]
        title = q["question"]
        sql = " ".join(q["sql"].split())
        assert page.count(title) == 1 and sql in page, title
        # Isolate this answer so a repeated value elsewhere cannot mask a typo.
        start = page.index(title) + len(title)
        printed = page[start : page.index(sql, start)].replace(",", "")
        for row in q["rows"]:
            if isinstance(row[0], str):
                assert row[0] in printed
        # Q2 ranks cities with a leading "1." etc. Remove the list numbering.
        printed = re.sub(r"\b\d+\.\s+(?=[A-Za-z])", "", printed)
        actual = [Decimal(v) for v in re.findall(r"[+-]?\d+(?:\.\d+)?", printed)]
        expected = [
            Decimal(str(v))
            for row in q["rows"]
            for col, v in zip(q["columns"], row, strict=True)
            if col not in ("band", "city")
        ]
        assert actual == expected, title
