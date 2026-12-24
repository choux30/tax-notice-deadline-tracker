import hashlib
import json
from datetime import UTC, datetime

from psycopg.types.json import Jsonb


def digest(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def log(db, nid, event, payload, actor="writer"):
    last = db.execute(
        "SELECT entry_hash FROM audit_log WHERE notice_id=%s ORDER BY id DESC LIMIT 1", (nid,)
    ).fetchone()
    prev = last["entry_hash"] if last else "0" * 64
    now = datetime.now(UTC)
    h = digest([nid, event, actor, payload, prev, now])
    db.execute(
        "INSERT INTO audit_log(notice_id,event_type,actor,payload,previous_hash,entry_hash,created_at) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (nid, event, actor, Jsonb(payload), prev, h, now),
    )


def verify(notice):
    prev = "0" * 64
    for e in notice.audit:
        if e.previous_hash != prev or e.entry_hash != digest(
            [notice.id, e.event_type, e.actor, e.payload, prev, e.created_at]
        ):
            return False
        prev = e.entry_hash
    return bool(notice.audit)
