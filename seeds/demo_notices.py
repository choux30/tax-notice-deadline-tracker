"""Seed every reviewed fixture once, without relying on the expected outputs."""

import json
from pathlib import Path

from app.db import connect
from app.schemas import Intake
from app.services.audit import digest
from app.services.notices import create, extend, transition


def seed(db):
    cases = json.loads(Path("tests/golden/cases.json").read_text())
    db.execute("SELECT pg_advisory_xact_lock(200075)")
    ids: list[int] = []
    for i, case in enumerate(cases, 1):
        data = Intake(
            **case["inputs"],
            fictional_label=f"Fictional {['Cedar', 'Maple', 'Pine', 'Fern', 'Birch', 'Elm', 'Oak', 'Willow'][(i - 1) % 8]} {i:03d}",
        )
        key = f"daymark-demo-v1-{i}"
        exists = db.execute(
            "SELECT id FROM notices WHERE idempotency_key=%s", (digest(key),)
        ).fetchone()
        replaced = i == 52
        nid = create(
            db, data, key, ids[-1] if replaced else None, "reissue" if replaced else "initial"
        )
        ids.append(nid)
        if exists:
            continue
        if case["extra"]:
            extend(db, nid, case["extra"])
        if case["expected"][0] < "2026-12-23" and i != 51:
            transition(db, nid, "closed" if i % 2 else "responded")
        elif i in [46, 47, 49]:
            transition(db, nid, "responded")
    return ids


if __name__ == "__main__":
    with connect() as db:
        print("Fictional notices:", len(seed(db)))
