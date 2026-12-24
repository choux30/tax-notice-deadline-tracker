import hashlib
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.engine.holidays import generate, index
from app.schemas import CALENDAR, Problem, Rule
from app.templates.registry import catalog, lookup


def connect():
    db = psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)
    db.execute("SET TIME ZONE 'UTC'")
    db.commit()
    return db


def migrate(db):
    db.execute("SELECT pg_advisory_xact_lock(20261223)")
    db.execute(
        "CREATE TABLE IF NOT EXISTS migrations(name text PRIMARY KEY,checksum text NOT NULL)"
    )
    for f in sorted(Path("migrations").glob("*.sql")):
        digest = hashlib.sha256(f.read_bytes()).hexdigest()
        done = db.execute("SELECT checksum FROM migrations WHERE name=%s", (f.name,)).fetchone()
        if done:
            if done["checksum"] != digest:
                raise RuntimeError("Changed migration: " + f.name)
        else:
            db.execute(f.read_text())
            db.execute("INSERT INTO migrations VALUES (%s,%s)", (f.name, digest))
    for rule in catalog():
        key = (rule.notice_type, rule.version)
        data = rule.model_dump(mode="json")
        db.execute(
            "INSERT INTO notice_templates VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
            (*key, Jsonb(data)),
        )
        if pinned(db, *key) != rule:
            raise RuntimeError("Publish changes under a new template version")
    db.execute(
        "INSERT INTO holiday_calendar_versions VALUES (%s,2022,2036,'OPM weekdays plus DC Emancipation Day') ON CONFLICT DO NOTHING",
        (CALENDAR,),
    )
    with db.cursor() as cur:
        cur.executemany(
            "INSERT INTO holidays VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING", generate()
        )
    if sorted(rows(db, CALENDAR)) != sorted(generate()):
        raise RuntimeError("Publish changes under a new calendar version")


def rows(db, version):
    return [
        tuple(row.values())
        for row in db.execute(
            "SELECT version,actual,observed,name FROM holidays WHERE version=%s", (version,)
        )
    ]


def calendar(db, version=CALENDAR):
    return index(rows(db, version))


def pinned(db, code, version) -> Rule:
    row = db.execute(
        "SELECT definition FROM notice_templates WHERE notice_type=%s AND version=%s",
        (code, version),
    ).fetchone()
    if not row:
        raise Problem("unknown_version", "Unknown template version.", 404)
    return Rule(**row["definition"])


def active(db, code):
    r = lookup(code, catalog())
    return pinned(db, r.notice_type, r.version)


if __name__ == "__main__":
    with connect() as db:
        migrate(db)
