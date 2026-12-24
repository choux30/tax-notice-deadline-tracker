"""Owner-only bootstrap for a new, dedicated local Compose database."""

import os

from psycopg import sql

from app.db import connect, migrate
from seeds.demo_notices import seed


def grant(db):
    db.execute("GRANT USAGE ON SCHEMA public TO daymark_runtime")
    db.execute(
        "GRANT SELECT ON notices,notice_templates,holiday_calendar_versions,holidays,deadline_computations,audit_log,reminders TO daymark_runtime"
    )
    db.execute(
        "GRANT INSERT ON notices,deadline_computations,audit_log,reminders TO daymark_runtime"
    )
    db.execute("GRANT UPDATE(status) ON notices,reminders TO daymark_runtime")
    db.execute("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO daymark_runtime")


def provision(db, password):
    if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='daymark_runtime'").fetchone():
        db.execute(
            sql.SQL("CREATE ROLE daymark_runtime LOGIN PASSWORD {}").format(sql.Literal(password))
        )
    grant(db)


if __name__ == "__main__":
    with connect() as db:
        migrate(db)
        seed(db)
        provision(db, os.environ["RUNTIME_PASSWORD"])
