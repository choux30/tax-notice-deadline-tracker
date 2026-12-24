import os
import secrets
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends, FastAPI, Header, Query, Response, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.security import APIKeyHeader

from app.db import active, calendar, connect, pinned
from app.engine.compute import compute, warnings_at
from app.export.ics import export
from app.schemas import (
    CALENDAR,
    ENGINE,
    LIMIT,
    Dates,
    Extension,
    Intake,
    Notice,
    Preview,
    Problem,
    Replay,
    Rule,
)
from app.services import notices as svc
from app.services.audit import log, verify
from app.templates.registry import catalog, lookup

app = FastAPI(title="Daymark | Tax Notice Deadline Tracker", version=ENGINE, description=LIMIT)
key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def keys():
    reader, writer = os.getenv("READER_KEY", ""), os.getenv("WRITER_KEY", "")
    if min(len(reader), len(writer)) < 24 or reader == writer:
        raise Problem(
            "configuration", "Configure two different API keys of at least 24 characters.", 503
        )
    return reader, writer


def reader(key=Security(key_header)):
    for role, value in zip(("reader", "writer"), keys()):
        if key and secrets.compare_digest(key.encode(), value.encode()):
            return role
    raise Problem("unauthorized", "Supply a valid X-API-Key.", 401)


def writer(role=Depends(reader)):
    if role != "writer":
        raise Problem("forbidden", "A writer key is required.", 403)


def session(role=Depends(reader)):
    with connect() as db:
        if role == "reader":
            db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        yield db


DB = Annotated[Any, Depends(session)]
Write = [Depends(writer)]
Key = Annotated[str, Header(alias="Idempotency-Key", min_length=8, max_length=128)]


@app.middleware("http")
async def stamps(request, call_next):
    response = await call_next(request)
    response.headers.update(
        {
            "X-Engine-Version": ENGINE,
            "X-Calendar-Version": CALENDAR,
            "X-Template-Versions": ",".join(sorted({r.version for r in catalog()})),
            "Cache-Control": "no-store",
        }
    )
    return response


@app.exception_handler(Problem)
async def problem(req, exc):
    return JSONResponse(
        {"code": exc.code, "message": exc.message, "limits": LIMIT}, status_code=exc.status
    )


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    return JSONResponse(
        {
            "code": "invalid_request",
            "message": "Check dates, required fields and fictional label. Use Fictional Cedar 001 or a listed pattern. Extra fields are rejected.",
            "limits": LIMIT,
        },
        status_code=422,
    )


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def home():
    import json

    return (
        Path("app/web/index.html")
        .read_text()
        .replace("/*DATA*/ null", json.dumps({"reader": keys()[0]}).replace("<", "\\u003c"))
    )


@app.get("/health")
def health():
    with connect() as db:
        active(db, "CP2000")
    return {"status": "ready", "limits": LIMIT}


@app.get("/templates")
def templates(db: DB) -> list[Rule]:
    return [active(db, r.notice_type) for r in catalog()]


@app.get("/templates/{notice_type}")
def template(notice_type: str, db: DB, version: str | None = None) -> Rule:
    rule = active(db, notice_type)
    return pinned(db, rule.notice_type, version) if version else rule


@app.post("/compute")
def preview(data: Dates, db: DB) -> Preview:
    data.notice_type = data.notice_type.upper().strip()
    r = active(db, data.notice_type)
    return Preview(
        template=r,
        results=compute(data, r, calendar(db), CALENDAR),
        warnings=warnings_at(data, r, svc.today()),
    )


@app.get("/notices")
def notices(
    db: DB,
    status: Literal["open", "extended", "closed", "responded", "superseded"] | None = None,
    notice_type: str | None = None,
    within_days: int | None = Query(None, ge=0, le=9999),
) -> list[Notice]:
    if notice_type:
        lookup(notice_type, catalog())
    ids = db.execute(
        "SELECT id FROM notices WHERE (%s::text IS NULL OR status=%s) AND (%s::text IS NULL OR notice_type=upper(%s))",
        (status, status, notice_type, notice_type),
    )
    data = [svc.detail(db, n["id"]) for n in ids]
    if within_days is not None:
        data = [
            n for n in data if n.days_remaining is not None and 0 <= n.days_remaining <= within_days
        ]
    return sorted(
        data, key=lambda n: (n.days_remaining is None, n.next_date or n.notice_date, n.id)
    )


@app.get("/notices/{nid}")
def notice(nid: int, db: DB) -> Notice:
    return svc.detail(db, nid)


@app.post("/notices", dependencies=Write)
def create(data: Intake, db: DB, key: Key) -> Notice:
    return svc.detail(db, svc.create(db, data, key))


@app.post("/notices/{nid}/extend", dependencies=Write)
def extend(nid: int, data: Extension, db: DB) -> Notice:
    svc.extend(db, nid, data.additional_days)
    return svc.detail(db, nid)


@app.post("/notices/{nid}/supersede", dependencies=Write)
def supersede(
    nid: int, data: Intake, db: DB, key: Key, reason: Literal["reissue", "correction"] = "reissue"
) -> Notice:
    return svc.detail(db, svc.create(db, data, key, nid, reason))


@app.post("/notices/{nid}/respond", dependencies=Write)
def respond(nid: int, db: DB) -> Notice:
    svc.transition(db, nid, "responded")
    return svc.detail(db, nid)


@app.post("/notices/{nid}/close", dependencies=Write)
def close(nid: int, db: DB) -> Notice:
    svc.transition(db, nid, "closed")
    return svc.detail(db, nid)


@app.get("/notices/{nid}/calendar.ics")
def calendar_file(nid: int, db: DB):
    return Response(
        export(svc.detail(db, nid)),
        media_type="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="fictional-{nid}.ics"'},
    )


@app.get("/computations/{cid}/replay")
def replay(cid: int, db: DB) -> Replay:
    return svc.replay(db, cid)


@app.get("/notices/{nid}/verify")
def verify_events(nid: int, db: DB) -> dict[str, bool]:
    return {"verified": verify(svc.detail(db, nid))}


@app.post("/reminders/due", dependencies=Write)
def due(db: DB) -> dict[str, int]:
    return {"marked_due": svc.mark_due(db, svc.today())}


@app.post("/notices/{nid}/acknowledge/{rid}", dependencies=Write)
def acknowledge(nid: int, rid: int, db: DB) -> Notice:
    svc.lock(db, nid)
    row = db.execute(
        """UPDATE reminders SET status='acknowledged' WHERE id=%s AND status IN ('scheduled','due') AND
        computation_id IN (SELECT id FROM deadline_computations WHERE notice_id=%s) RETURNING id""",
        (rid, nid),
    ).fetchone()
    if not row:
        raise Problem("inactive_reminder", "No active reminder with that ID on this notice.", 409)
    log(db, nid, "acknowledged", {"reminder": rid})
    return svc.detail(db, nid)
