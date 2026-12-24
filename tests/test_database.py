from datetime import date

import psycopg
import pytest
from psycopg.types.json import Jsonb

from app.db import calendar, migrate
from app.services import notices as svc
from app.services.audit import verify
from seeds.demo_notices import seed
from tests.test_engine_golden import CASES


def test_repeat_bootstrap(db, seeded):
    migrate(db)
    assert seed(db) == seeded


def test_replay_all(db, seeded):
    for nid, case in zip(seeded, CASES, strict=True):
        n = svc.detail(db, nid)
        assert verify(n)
        for record in n.computations:
            assert svc.replay(db, record.id).matches
        assert [
            str(c.deadline_date)
            for c in n.computations
            if c.reason != "initial" or not case["extra"]
        ] == case["expected"]


def test_version_pins(db, seeded):
    c = svc.detail(db, seeded[0]).computations[0]
    db.execute("INSERT INTO holiday_calendar_versions VALUES ('next',2022,2036,'empty')")
    db.execute(
        "INSERT INTO notice_templates VALUES ('LT11','2',%s)",
        (Jsonb({"notice_type": "LT11", "version": "2", "window_days": 5}),),
    )
    assert not calendar(db, "next")
    assert svc.replay(db, c.id).matches


@pytest.mark.parametrize(
    "table,field",
    [
        ("audit_log", "event_type"),
        ("deadline_computations", "deadline_date"),
        ("holidays", "observed"),
        ("notice_templates", "version"),
        ("holiday_calendar_versions", "version"),
    ],
)
@pytest.mark.parametrize("action", ["UPDATE", "DELETE"])
def test_immutable(db, table, field, action):
    with pytest.raises(psycopg.errors.RaiseException, match="Immutable"):
        db.execute(
            f"DELETE FROM {table}" if action == "DELETE" else f"UPDATE {table} SET {field}={field}"
        )


@pytest.mark.parametrize("field", ["calendar_version", "template_version"])
def test_foreign_keys(db, field):
    cols = [
        r["column_name"]
        for r in db.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema=current_schema() AND table_name='deadline_computations' AND column_name!='id'"
        )
    ]
    vals = ["'missing'" if name == field else name for name in cols]
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute(
            f"INSERT INTO deadline_computations({','.join(cols)}) SELECT {','.join(vals)} FROM deadline_computations WHERE reason='initial' LIMIT 1"
        )


def test_no_identifiers(db):
    cols = {
        r["column_name"]
        for r in db.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema=current_schema()"
        )
    }
    assert not cols.intersection(
        {
            "ssn",
            "ein",
            "address",
            "taxpayer_name",
            "first_name",
            "last_name",
            "tax_id",
            "phone",
            "email",
        }
    )


def test_due_job(db):
    db.execute("UPDATE reminders SET status='scheduled' WHERE status='due'")
    assert svc.mark_due(db, date(2036, 1, 1)) > 0
    assert svc.mark_due(db, date(2036, 1, 1)) == 0


def test_audit_modification_detected(db, seeded):
    n = svc.detail(db, seeded[0])
    n.audit[0].payload["reason"] = "changed"
    assert not verify(n)
