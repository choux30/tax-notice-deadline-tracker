"""Bundle only the 52 fictional demo records from an isolated fixture database."""

import json
import sys
from datetime import date
from pathlib import Path

from app.db import calendar, connect
from app.export.ics import export
from app.services.audit import verify
from app.services.notices import detail
from app.templates.registry import catalog


def build(db, path):
    day = date(2026, 12, 23)
    from app.services.audit import digest

    items = []
    for i in range(1, 53):
        nid = db.execute(
            "SELECT id FROM notices WHERE idempotency_key=%s", (digest(f"daymark-demo-v1-{i}"),)
        ).fetchone()["id"]
        n = detail(db, nid, day)
        assert verify(n)
        for record in n.computations:
            for reminder in record.reminders:
                if reminder.status in ("scheduled", "due"):
                    reminder.status = "due" if reminder.remind_on <= day else "scheduled"
        item = n.model_dump(mode="json")
        if n.days_remaining is not None:
            item["ics"] = export(n).decode()
        items.append(item)
    data = dict(
        day=str(day),
        rules=[r.model_dump(mode="json") for r in catalog()],
        notices=items,
        holidays={str(d): s for d, s in calendar(db).items()},
    )
    html = Path("app/web/index.html").read_text()
    path.write_text(
        html.replace(
            "/*DATA*/ null",
            json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c"),
        )
    )


if __name__ == "__main__":
    with connect() as db:
        build(db, Path(sys.argv[1]))
