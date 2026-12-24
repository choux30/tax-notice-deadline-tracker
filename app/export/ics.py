from datetime import timedelta

from icalendar import Calendar, Event

from app.engine.compute import pretty
from app.schemas import LIMIT, Notice, Problem


def export(n: Notice) -> bytes:
    if n.status not in ("open", "extended"):
        raise Problem("inactive", "Only active notices have calendar exports.", 409)
    cal = Calendar()
    cal.add("prodid", "-//Daymark//Fictional notices//EN")
    cal.add("version", "2.0")
    for c in n.computations:
        if not c.current:
            continue
        events = [("deadline", c.deadline_date, c.purpose)]
        events.extend(
            (str(r.offset_days), r.remind_on, f"Reminder · {c.purpose} ({r.offset_days}d)")
            for r in c.reminders
            if r.status in ("scheduled", "due")
        )
        for key, day, title in events:
            e = Event()
            e.add("uid", f"{n.id}-{c.id}-{key}@daymark.invalid")
            e.add("dtstamp", c.created_at)
            e.add("dtstart", day)
            e.add("dtend", day + timedelta(days=1))
            e.add("summary", f"{n.fictional_label} · {n.notice_type} · {title}")
            e.add(
                "description",
                f"{pretty(day)}. {c.summary} {LIMIT} Rule {c.template_version}, calendar {c.calendar_version}, engine {c.engine_version}.",
            )
            cal.add_component(e)
    return cal.to_ical()
