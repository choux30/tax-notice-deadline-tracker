import os
from concurrent.futures import ThreadPoolExecutor

import pytest
from icalendar import Calendar


def new(api, write, sample):
    r = api.post("/notices", headers=write, json=sample)
    assert r.status_code == 200, r.text
    return r.json()


def test_idempotency(api, write, sample):
    with ThreadPoolExecutor(max_workers=3) as pool:
        ids = list(pool.map(lambda _: new(api, write, sample)["id"], range(3)))
    assert len(set(ids)) == 1
    assert (
        api.post(
            "/notices", headers=write, json={**sample, "notice_date": "2025-01-01"}
        ).status_code
        == 409
    )


@pytest.mark.parametrize(
    "path",
    [
        "/notices",
        "/notices/1/extend",
        "/notices/1/close",
        "/notices/1/respond",
        "/notices/1/supersede",
        "/reminders/due",
        "/notices/1/acknowledge/1",
    ],
)
def test_read_only(api, read, path):
    assert api.post(path, headers=read, json={}).status_code == 403


def test_no_key(api):
    assert api.get("/notices").status_code == 401


def test_dry_run(api, read, db):
    before = db.execute("SELECT count(*) AS n FROM notices").fetchone()
    r = api.post(
        "/compute",
        headers=read,
        json={"notice_type": "CP2000", "notice_date": "2035-01-01", "received_date": "2035-02-15"},
    ).json()
    assert "future" in r["warnings"][0]
    assert "two weeks" in r["results"][0]["warnings"][0]
    assert db.execute("SELECT count(*) AS n FROM notices").fetchone() == before


@pytest.mark.parametrize(
    "change,code",
    [
        ({"notice_type": "unknown"}, "unknown_notice"),
        ({"received_date": "2026-01-01"}, "early_receipt"),
        ({"notice_type": "DEFICIENCY"}, "date_required"),
        ({"notice_type": "CP14"}, "date_required"),
        ({"ssn": "fake"}, "invalid_request"),
        ({"fictional_label": "Fictional Example Person"}, "invalid_request"),
        ({"notice_date": 1740000000}, "invalid_request"),
        ({"appointment_date": "2027-01-01"}, "unexpected_appointment"),
    ],
)
def test_validation(api, write, sample, change, code):
    r = api.post("/notices", json={**sample, **change}, headers=write)
    assert r.status_code == 422 and r.json()["code"] == code
    assert "Example Person" not in r.text


def test_mismatch(api, write, sample):
    n = new(api, write, {**sample, "printed_date": "2026-12-22"})
    assert n["next_date"] == "2026-12-22" and n["computations"][0]["trace"][-2]["kind"] == "printed"


def test_extension_and_ack(api, write, sample):
    n = new(api, write, sample)
    path = f"/notices/{n['id']}"
    first = n["computations"][0]
    rid = first["reminders"][0]["id"]
    api.post(f"{path}/acknowledge/{rid}", headers=write).raise_for_status()
    for days in [5, 9]:
        n = api.post(
            path + "/extend", json={"approved": True, "additional_days": days}, headers=write
        ).json()
    a, b, c = n["computations"]
    assert a["reminders"][0]["status"] == "acknowledged"
    assert all(r["status"] == "cancelled" for r in a["reminders"][1:] + b["reminders"])
    assert (
        b["supersedes_computation_id"] == first["id"] and c["supersedes_computation_id"] == b["id"]
    )
    assert c["current"] and not b["current"] and not a["current"]
    assert api.get(f"/computations/{a['id']}/replay", headers=write).json()["matches"]
    assert api.get(path + "/verify", headers=write).json()["verified"]


def test_forbidden_extension_rolls_back(api, write, sample):
    n = new(api, write, {**sample, "notice_type": "LT11"})
    path = f"/notices/{n['id']}"
    assert (
        api.post(
            path + "/extend", json={"approved": True, "additional_days": 10}, headers=write
        ).status_code
        == 422
    )
    assert api.get(path, headers=write).json() == n


def test_transition(api, write, sample):
    path = f"/notices/{new(api, write, sample)['id']}"
    assert api.post(path + "/respond", headers=write).json()["status"] == "responded"
    assert api.post(path + "/close", headers=write).json()["status"] == "closed"
    assert api.post(path + "/respond", headers=write).json()["code"] == "illegal_transition"
    assert api.get(path + "/calendar.ics", headers=write).status_code == 409


@pytest.mark.parametrize("reason", ["correction", "reissue"])
def test_replace(api, write, sample, reason):
    n = new(api, write, {**sample, "notice_date": "2023-01-01"})
    path = f"/notices/{n['id']}"
    write["Idempotency-Key"] += "replace"

    def replace():
        return api.post(path + "/supersede?reason=" + reason, headers=write, json=sample).json()

    update = replace()
    assert update == replace()
    assert update["supersedes_notice_id"] == n["id"]
    assert update["computations"][0]["supersedes_computation_id"] == n["computations"][0]["id"]
    assert len(update["computations"][0]["reminders"]) == 4
    old = api.get(path, headers=write).json()
    assert old["status"] == "superseded" and old["replaced_by"] == update["id"]
    assert {r["status"] for r in old["computations"][0]["reminders"]} == {"cancelled"}


def test_calendar(api, read, seeded):
    r = api.get(f"/notices/{seeded[0]}/calendar.ics", headers=read)
    events = Calendar.from_ical(r.content).walk("VEVENT")
    assert len({e["uid"] for e in events}) == 5
    assert all(
        "No tax or legal advice" in e["description"]
        and "Monday, December 28, 2026" in e["description"]
        for e in events
    )
    assert r.headers["x-engine-version"]


def test_filters(api, read):
    data = api.get("/notices?status=open&notice_type=LT11", headers=read).json()
    assert data and all(n["notice_type"] == "LT11" and n["status"] == "open" for n in data)
    dates = [n["next_date"] for n in data]
    assert dates == sorted(dates)


def test_template_alias(api, read):
    assert len(api.get("/templates", headers=read).json()) == 8
    assert api.get("/templates/CP503", headers=read).json()["notice_type"] == "CP501"


def test_home(api):
    r = api.get("/")
    assert os.environ["WRITER_KEY"] not in r.text and os.environ["READER_KEY"] in r.text


def test_cannot_submit_nonfictional_label(api, write, sample):
    result = api.post(
        "/notices", headers=write, json={**sample, "fictional_label": "Fictional Cedar 000000000"}
    )
    assert result.status_code == 422


def test_two_calendar_streams(api, write, sample):
    n = new(
        api,
        write,
        {
            **sample,
            "notice_type": "CP75",
            "printed_date": "2026-12-18",
            "appointment_date": "2026-12-16",
        },
    )
    assert n["next_date"] == "2026-12-16"
    events = Calendar.from_ical(
        api.get(f"/notices/{n['id']}/calendar.ics", headers=write).content
    ).walk("VEVENT")
    assert len(events) == 10


def test_within_filter(api, read, monkeypatch):
    from datetime import date

    from app.services import notices

    monkeypatch.setattr(notices, "today", lambda: date(2026, 12, 23))
    hits = api.get("/notices?within_days=5", headers=read).json()
    assert hits and all(0 <= n["days_remaining"] <= 5 for n in hits)
    assert any(n["days_remaining"] == 5 for n in hits)


def test_openapi(api):
    spec = api.get("/openapi.json").json()
    assert "/compute" in spec["paths"] and spec["components"]["securitySchemes"]


def test_create_future(api, write, sample):
    n = new(api, write, {**sample, "notice_date": "2035-01-01"})
    assert any("future" in w for w in n["warnings"])
