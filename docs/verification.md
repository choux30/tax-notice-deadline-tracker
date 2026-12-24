# Verification record

Local review build, Wednesday, December 23, 2026. Tested in a fresh Python 3.12 environment with FastAPI 0.168.4, Pydantic 2.14.4, psycopg 3.3.11, PostgreSQL 16.2 and icalendar 7.3.3. The test runner reported one Starlette deprecation warning about its httpx test client.

| Check | Observed result |
| --- | --- |
| Fresh schema, repeat migration, repeat seed | Passed, 52 notices |
| Python test suite | 114 passed |
| Golden dates | 52 of 52 cases, 8 rule families |
| Replay | All 56 computation results and traces matched, including three extra appointments and one original before extension |
| Audit verification | Every seeded notice, plus a negative check on a modified payload |
| OPM schedule | 2026, 2027 and 2028, including the prior-year observance of New Year's Day |
| Code quality | Ruff passed, mypy found no issues in 18 Python source files |
| Restricted role smoke test | Create, extend and close succeeded. Deleting audit rows was denied. |
| Browser | Chromium at 1330 and 390 CSS pixels, both local API and standalone HTML. Search, timeline, tabs, rule catalog, CP2000, CP75 and calendar downloads checked. |
| Standalone calculator | Checked 51 direct fixtures against the same expected dates. Extension history is precomputed by Python. |
| Calendar | Parsed exported files with icalendar. One tracked date gives five events with all four reminders active. Two dates give ten. No import into a personal calendar was performed. |

The corpus checks arithmetic against independently chosen outcomes and ordered step types, dates and roll reasons. Replay checks the complete result, including text. A passing suite cannot establish that IRS guidance has remained current. See [the dated source log](rule-sources.md).

## Repeat locally

Use an empty disposable PostgreSQL 16 database owned by a development user. Supply DATABASE_URL in the shell. Run from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
ruff check app seeds tests setup_local.py
mypy app seeds
python -m app.db
python -m seeds.demo_notices
python -m pytest -q
python -m seeds.offline Daymark.html
```

Tests create and remove a randomly named schema on a direct connection. No production database should be used. The HTML bundler expects an unchanged demo seed. It embeds all demo histories and no API key. Its queue uses a fixed Wednesday, December 23, 2026 reference day. The live service uses UTC. Event timestamps record the actual time of seeding.

The CI workflow runs migrations, seeding, lint, type checks and all tests on PostgreSQL. Docker was unavailable in the build environment. No Docker run, hosted CI status, public URL, signed-out hosting verification or personal review sign-off is claimed.
