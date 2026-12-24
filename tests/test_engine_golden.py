import json
from datetime import date
from pathlib import Path

import pytest

from app.engine.compute import compute
from app.engine.holidays import generate, index
from app.schemas import CALENDAR, Dates
from app.templates.registry import catalog, lookup

CASES = json.loads(Path("tests/golden/cases.json").read_text())
HOLIDAYS = index(generate())


@pytest.mark.parametrize(
    "case", CASES, ids=[str(i + 1) + "-" + x["inputs"]["notice_type"] for i, x in enumerate(CASES)]
)
def test_golden(case):
    d = Dates(**case["inputs"])
    r = lookup(d.notice_type, catalog())
    opts = dict(
        base=date.fromisoformat(case["base"]) if case["base"] else None, extra=case["extra"]
    )
    results = compute(d, r, HOLIDAYS, CALENDAR, **opts)
    assert results == compute(d, r, HOLIDAYS, CALENDAR, **opts)
    assert [str(c.deadline_date) for c in results] == case["expected"]
    for c, steps in zip(results, case["trace"], strict=True):
        assert [
            [s.kind, str(s.date)] + ([s.reason] if s.kind != "final" else []) for s in c.trace
        ] == steps
        if r.roll_policy == "next_business_day":
            assert c.deadline_date.weekday() < 5 and c.deadline_date not in HOLIDAYS
        assert c.citations and c.engine_version and c.calendar_version and c.template_version
        assert c.deadline_date.strftime("%A") in c.summary


@pytest.mark.parametrize("r", catalog(), ids=lambda r: r.notice_type)
def test_registry(r):
    assert r.citations and all(
        s.url.startswith("https://") and s.accessed <= r.reviewed for s in r.citations
    )
    assert r.reviewed < r.review_by and r.reminder_offsets == [14, 7, 2, 0]
    assert any(x["inputs"]["notice_type"] == r.notice_type for x in CASES)
    assert lookup(r.notice_type, catalog()) == r


@pytest.mark.parametrize(
    "year,pins",
    [
        (2026, "0101 0119 0216 0525 0619 0703 0907 1012 1111 1126 1225"),
        (2027, "0101 0118 0215 0531 0618 0705 0906 1011 1111 1125 1224"),
        (2028, "0117 0221 0529 0619 0704 0904 1009 1110 1123 1225"),
    ],
)
def test_opm(year, pins):
    observed = sorted(
        d.strftime("%m%d")
        for d, n in HOLIDAYS.items()
        if d.year == year and not n.startswith("DC") and d != date(2027, 12, 31)
    )
    assert observed == pins.split()
    assert HOLIDAYS[date(2027, 12, 31)] == "New Year's Day (observed)"
