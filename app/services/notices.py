from datetime import UTC, date, datetime, timedelta

from psycopg.types.json import Jsonb

from app.db import active, calendar, pinned
from app.engine.compute import compute, warnings_at
from app.schemas import (
    CALENDAR,
    ENGINE,
    Dates,
    Intake,
    Notice,
    Problem,
    Record,
    Replay,
    Result,
)
from app.services.audit import digest, log

TRANSITIONS = {
    "open": {"extended", "responded", "closed", "superseded"},
    "extended": {"extended", "responded", "closed", "superseded"},
    "responded": {"closed", "superseded"},
    "closed": {"superseded"},
    "superseded": set(),
}


def today():
    return datetime.now(UTC).date()


def lock(db, nid):
    n = db.execute("SELECT * FROM notices WHERE id=%s FOR UPDATE", (nid,)).fetchone()
    if not n:
        raise Problem("not_found", "No notice found.", 404)
    return n


def detail(db, nid: int, as_of: date | None = None) -> Notice:
    n = db.execute(
        """SELECT id,fictional_label,notice_type,notice_date,received_date,status,supersedes_notice_id,created_at,
      (SELECT id FROM notices WHERE supersedes_notice_id=n.id) replaced_by FROM notices n WHERE id=%s""",
        (nid,),
    ).fetchone()
    if not n:
        raise Problem("not_found", "No notice found.", 404)
    records = []
    for row in db.execute(
        """SELECT c.*,NOT EXISTS(SELECT 1 FROM deadline_computations d WHERE d.supersedes_computation_id=c.id) AS current
      FROM deadline_computations c WHERE notice_id=%s ORDER BY id""",
        (nid,),
    ):
        code = row.pop("template_id")
        reminders = db.execute(
            "SELECT id,offset_days,remind_on,status FROM reminders WHERE computation_id=%s ORDER BY remind_on",
            (row["id"],),
        ).fetchall()
        records.append(Record(**row.pop("details"), **row, reminders=reminders))
    events = db.execute(
        "SELECT id,event_type,actor,payload,previous_hash,entry_hash,created_at FROM audit_log WHERE notice_id=%s ORDER BY id",
        (nid,),
    ).fetchall()
    as_of = as_of or today()
    due = min((c.deadline_date for c in records if c.current), default=None)
    remaining = (due - as_of).days if due and n["status"] in ("open", "extended") else None
    return Notice(
        **n,
        computations=records,
        audit=events,
        as_of=as_of,
        warnings=warnings_at(
            Dates(**records[-1].input_snapshot["dates"]),
            pinned(db, code, records[-1].template_version),
            as_of,
        ),
        next_date=due,
        days_remaining=remaining,
    )


def cancel(db, nid):
    rows = db.execute(
        """UPDATE reminders SET status='cancelled' WHERE status IN ('scheduled','due')
    AND computation_id IN (SELECT id FROM deadline_computations WHERE notice_id=%s) RETURNING id""",
        (nid,),
    ).fetchall()
    if rows:
        log(db, nid, "reminders_cancelled", {"ids": sorted(x["id"] for x in rows)})


def transition(db, nid, status):
    old = lock(db, nid)["status"]
    if status not in TRANSITIONS[old]:
        raise Problem("illegal_transition", f"Cannot change {old} to {status}.", 409)
    cancel(db, nid)
    db.execute("UPDATE notices SET status=%s WHERE id=%s", (status, nid))
    log(db, nid, "status_changed", {"from": old, "to": status})


def calculate(db, nid, d: Dates, reason, parents=(), base=None, extra=0):
    r = active(db, d.notice_type)
    results = compute(d, r, calendar(db), CALENDAR, base=base, extra=extra)
    snap = {
        "dates": d.model_dump(mode="json"),
        "base": base.isoformat() if base else None,
        "extra": extra,
    }
    if parents and len(parents) != len(results):
        raise Problem(
            "different_streams",
            "Keep the same deadline and appointment structure when replacing a notice.",
        )
    for i, result in enumerate(results):
        prior = parents[i] if parents else None
        data = result.model_dump(mode="json")
        trace = data.pop("trace")
        for key in ["template_version", "calendar_version", "engine_version", "deadline_date"]:
            data.pop(key)
        cid = db.execute(
            """INSERT INTO deadline_computations(notice_id,template_id,template_version,calendar_version,engine_version,
        input_snapshot,deadline_date,trace,details,reason,supersedes_computation_id)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
            (
                nid,
                r.notice_type,
                r.version,
                CALENDAR,
                ENGINE,
                Jsonb(snap),
                result.deadline_date,
                Jsonb(trace),
                Jsonb(data),
                reason,
                prior,
            ),
        ).fetchone()["id"]
        for offset in r.reminder_offsets:
            day = result.deadline_date - timedelta(days=offset)
            db.execute(
                "INSERT INTO reminders(computation_id,offset_days,remind_on,status) VALUES (%s,%s,%s,%s)",
                (cid, offset, day, "due" if day <= today() else "scheduled"),
            )
        log(
            db,
            nid,
            "computed",
            dict(
                computation=cid,
                reason=reason,
                prior=prior,
                template=r.notice_type,
                version=r.version,
                calendar=CALENDAR,
                engine=ENGINE,
                deadline=result.deadline_date.isoformat(),
                result_hash=digest(result.model_dump(mode="json")),
            ),
        )


def create(db, data: Intake, key: str, parent=None, reason="initial") -> int:
    data = data.model_copy(update={"notice_type": data.notice_type.strip().upper()})
    fingerprint = digest([data.model_dump(mode="json"), parent, reason])
    token = digest(key)
    db.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", (token,))
    previous = db.execute(
        "SELECT id,request_hash FROM notices WHERE idempotency_key=%s", (token,)
    ).fetchone()
    if previous:
        if previous["request_hash"] != fingerprint:
            raise Problem("key_conflict", "This key already belongs to a different request.", 409)
        return previous["id"]
    if data.received_date and data.received_date < data.notice_date:
        raise Problem("early_receipt", "Received date cannot precede the notice date.")
    active(db, data.notice_type)
    prior = []
    if parent is not None:
        original = lock(db, parent)
        if original["notice_type"] != data.notice_type:
            raise Problem("type_mismatch", "Keep the original notice type for a replacement.")
        prior = [c.id for c in detail(db, parent).computations if c.current]
        transition(db, parent, "superseded")
    nid = db.execute(
        """INSERT INTO notices(fictional_label,notice_type,notice_date,received_date,supersedes_notice_id,idempotency_key,request_hash)
        VALUES (%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
        (
            data.fictional_label,
            data.notice_type,
            data.notice_date,
            data.received_date,
            parent,
            token,
            fingerprint,
        ),
    ).fetchone()["id"]
    log(db, nid, "created", {"reason": reason, "prior_notice": parent})
    if parent:
        log(db, parent, "replaced", {"new_notice": nid, "reason": reason})
    calculate(db, nid, Dates(**data.model_dump(exclude={"fictional_label"})), reason, prior)
    return nid


def extend(db, nid, extra):
    transition(db, nid, "extended")
    current = next(c for c in detail(db, nid).computations if c.current)
    calculate(
        db,
        nid,
        Dates(**current.input_snapshot["dates"]),
        "extension",
        [current.id],
        current.deadline_date,
        extra,
    )
    log(db, nid, "extension_approved", {"additional_days": extra})


def replay(db, cid) -> Replay:
    c = db.execute("SELECT * FROM deadline_computations WHERE id=%s", (cid,)).fetchone()
    if not c:
        raise Problem("not_found", "No computation found.", 404)
    if c["engine_version"] != ENGINE:
        raise Problem("missing_engine", "This build cannot replay that engine version.", 409)
    snap = c["input_snapshot"]
    r = pinned(db, c["template_id"], c["template_version"])
    version = c["calendar_version"]
    results = compute(
        Dates(**snap["dates"]),
        r,
        calendar(db, version),
        version,
        base=date.fromisoformat(snap["base"]) if snap["base"] else None,
        extra=snap["extra"],
    )
    result = next(x for x in results if x.purpose == c["details"]["purpose"])
    stored = Result(
        **c["details"],
        template_version=r.version,
        calendar_version=version,
        trace=c["trace"],
        deadline_date=c["deadline_date"],
    )
    return Replay(matches=result == stored, result=result)


def mark_due(db, day):
    total = 0
    for n in db.execute(
        """SELECT DISTINCT notice_id FROM deadline_computations c JOIN reminders r ON c.id=r.computation_id
      WHERE status='scheduled' AND remind_on<=%s ORDER BY notice_id""",
        (day,),
    ):
        nid = n["notice_id"]
        lock(db, nid)
        changed = db.execute(
            """UPDATE reminders SET status='due' WHERE status='scheduled' AND remind_on<=%s
            AND computation_id IN (SELECT id FROM deadline_computations WHERE notice_id=%s) RETURNING id""",
            (day, nid),
        ).fetchall()
        if changed:
            log(db, nid, "reminders_due", {"ids": sorted(x["id"] for x in changed)})
        total += len(changed)
    return total
