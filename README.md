**Fictional notices only. This tool tracks date arithmetic. It gives no tax or legal advice and makes no response decisions. Results depend on the dates entered and the cited rule version. For real notices, follow the printed date and consult a qualified professional.**

# Daymark | Tax Notice Deadline Tracker API

Demo: service runs locally (see Quick start). A hosted demo is an optional second Render service, not yet stood up.

A notice can arrive weeks after the date that starts its clock. Daymark keeps those dates separate, shows each step and retains the original calculation when a notice changes. The service uses Python, FastAPI and PostgreSQL. The included dashboard is read-only and runs without a sign-up.

## Run locally on a Mac

With Python 3 and Docker Desktop running, open Terminal in the extracted project directory.

```sh
python3 setup_local.py
docker compose up --build -d --wait
open http://127.0.0.1:8000
```

The first command creates private local secrets once. Keep the same file with the same database volume. The first build may take a few minutes. Use `docker compose logs bootstrap web` for startup errors and `docker compose down` to stop. The API reference is at [local Swagger UI](http://127.0.0.1:8000/docs). Public hosting is pending review.

## Two-minute walkthrough

1. The active queue sorts by the nearest tracked date. Search for **Cedar 001**. The LT11 example opens by default.
2. Follow the three skipped dates under **Calculation**. Open **Sources** to check the rule, then **History** for the stored input and event data.
3. Select **Calendar .ics** to download the deadline and its reminder events. No messages are sent.
4. Select **Check a date**, keep CP2000, choose a fictional notice date and calculate. Download the preview calendar or close to discard. This never writes a notice.
5. For an extension, search for **Fern 012**. For a replaced record, switch to **All notices** and search for **051**.

![Daymark showing a holiday calculation](docs/dashboard.png)

[Phone view](docs/mobile.png) · [Rule sources](docs/rule-sources.md) · [Verification](docs/verification.md) · [Threat model](docs/threat-model.md) · [Deployment notes](docs/deployment.md)

## Why the date moved

Fictional Cedar 001 tracks a domestic levy hearing request. The source for the start rule is [IRS collection appeal guidance](https://www.irs.gov/irm/part5/irm_05-019-008). The receipt on Monday, November 30, 2026 does not restart the count.

| What the reader sees | Selected fields from the [raw response](docs/holiday-example.json) |
| --- | --- |
| Start on Wednesday, November 25, 2026. | `{"kind":"start","date":"2026-11-25","reason":"notice date"}` |
| Add 30 calendar days to reach Friday, December 25, 2026. | `{"kind":"add","date":"2026-12-25","reason":"30"}` |
| Skip Christmas Day. | `{"kind":"roll","date":"2026-12-25","reason":"Christmas Day"}` |
| Skip Saturday, December 26, 2026. | `{"kind":"roll","date":"2026-12-26","reason":"Saturday"}` |
| Skip Sunday, December 27, 2026. | `{"kind":"roll","date":"2026-12-27","reason":"Sunday"}` |
| Track Monday, December 28, 2026. | `{"kind":"final","date":"2026-12-28","reason":"Hearing request"}` |

## Rule catalog

Version 1.0 was reviewed Wednesday, December 23, 2026. Every row is due for review Wednesday, June 23, 2027. Arithmetic is limited to domestic examples. Only the CP2000 template accepts already approved additional days. No endpoint requests an extension.

| Family and official source | Start | Planning window | Extension |
| --- | --- | --- | --- |
| [CP2000](https://www.irs.gov/taxtopics/tc652) | Notice date | 30 calendar days | Record approval |
| [CP11](https://www.irs.gov/individuals/understanding-your-cp11-notice) / [CP12](https://www.irs.gov/individuals/understanding-your-cp12-notice) | Printed disagreement date | Exact date, separate from payment | Unknown |
| [CP14](https://www.irs.gov/individuals/understanding-your-cp14-notice) | Printed payment date | Exact date | Unknown |
| [CP501](https://www.irs.gov/individuals/understanding-your-cp501-notice) / [CP503](https://www.irs.gov/individuals/understanding-your-cp503-notice) | Printed payment date | Exact date, first or second reminder | Unknown |
| [CP504](https://www.irs.gov/individuals/understanding-your-cp504-notice) | Notice date | Immediate marker only | Unknown |
| [LT11 / Letter 1058](https://www.irs.gov/irm/part5/irm_05-019-008) | Notice date | 30 calendar days | Unknown |
| [Deficiency / CP3219A](https://www.irs.gov/irm/part4/irm_04-008-009) | Explicit mailing date | 90 calendar days, professional review essential | Unavailable in model |
| [CP75](https://www.irs.gov/individuals/understanding-your-cp75-notice) | Printed response date | Exact date plus optional independent appointment | Unknown |

For calculated windows, the day after the trigger is day one. The example calendar moves a weekend or holiday forward one day at a time. An optional conflicting printed deadline produces a warning and an earlier review marker. The printed date on a real letter controls. Enter dates from 2022 through 2035. Calculated results may extend into 2036. See [all sources and exceptions](docs/rule-sources.md).

## API quick start

The root dashboard exposes only the reader key by design. Load your own generated local keys in the project directory. Never paste a writer key into the browser dashboard, source code or an issue.

```sh
. ./.env
base=http://127.0.0.1:8000
curl -sS "$base/compute" -H "X-API-Key: $READER_KEY" -H 'Content-Type: application/json' \
  -d '{"notice_type":"LT11","notice_date":"2026-11-25","received_date":"2026-11-30"}'
curl -sS "$base/notices" -H "X-API-Key: $WRITER_KEY" -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: fictional-example-101' \
  -d '{"notice_type":"CP2000","notice_date":"2026-12-01","fictional_label":"Fictional Birch 101"}'
```

Use a fresh opaque idempotency key for each distinct create or replacement. The API stores its digest. Reusing the same key and payload returns the same record in its current state. Changing the payload returns a conflict. Only retry a transition after checking its current state, especially an extension.

| Access | Endpoints |
| --- | --- |
| Public | GET /, /health, /docs, /openapi.json |
| Reader or writer | GET /templates, /templates/{type}?version=1.0, /notices?status=open&notice_type=LT11&within_days=14, /notices/{id}, /notices/{id}/calendar.ics |
| Reader or writer | POST /compute, GET /computations/{id}/replay, GET /notices/{id}/verify |
| Writer | POST /notices and /notices/{id}/supersede with Idempotency-Key. Use ?reason=correction for a correction. |
| Writer | POST /notices/{id}/extend with `{"approved":true,"additional_days":30}`, /respond or /close under the same notice |
| Writer | POST /reminders/due, /notices/{id}/acknowledge/{reminder_id} |

Use the exact alias to filter a queue. The range filter includes today through the chosen number of future days. The full queue includes overdue records. An appointment can be the next date. Changes to the number of separate date streams or the notice code require a separate record. A correction replaces the entire fictional notice while preserving its predecessor.

## Design and tradeoffs

1. The active registry is JSON. Migration stores immutable definitions in PostgreSQL keyed by type and version. A generated holiday table records actual and observed dates. Updating a version in place fails startup checks.
2. A pure function returns typed steps with separate machine dates and human explanations. The response cites the rule, holiday calendar and engine. Replay reads the snapshot and pinned data. A different engine version is refused until its replay code is available.
3. The notice date, received date, mailing date and printed deadline are distinct. Late receipt produces a warning at 14 days. The never-persisted dry run uses the same Python engine as intake. The separate standalone HTML uses a local JavaScript calculator and an exported calendar.
4. The input model rejects extra fields. Fictional labels are restricted to a fixed tree or plant name and three digits. No general free-text notes or taxpayer identifier fields exist.
5. Extensions and replacements add linked rows. Row locks serialize changes, and an append-only event chain records them. Unacknowledged reminders are cancelled on replacement or completion. The current computation keeps offsets of 14, 7, 2 and 0 calendar days. A daily writer call advances due records. The service sends nothing.

The CP2000 explainer supplied the source-first approach. The ledger and compliance projects supplied patterns for idempotency, restricted roles and append-only history. Daymark adds calendar versions, multiple date streams and replayable arithmetic.

## Failure modes

| Failure | Guardrail | Verification |
| --- | --- | --- |
| Wrong starting date | A deficiency requires a mailing date | test_validation, golden 22 |
| Holiday or weekend missed | Ordered single-day skips | test_golden, test_opm |
| Rule changes shift history | Pinned references and immutable definitions | test_version_pins, test_immutable |
| Extension overwrites original | Linked computations and PostgreSQL triggers | test_extension_and_ack, test_immutable |
| Reissue leaves stale events | Cancel unacknowledged rows in the same transaction | test_replace |
| Receipt restarts clock | Receipt is context and early receipt is rejected | test_dry_run, test_validation, golden 4 |
| Duplicate create on retry | Transaction lock and unique key digest | test_idempotency |
| A change silently drops an appointment | Separate computations and export events | test_two_calendar_streams |

## Measurement and limits

Local verification passed 114 tests, including 52 independently specified golden cases across eight families. All 56 stored computations across the 52 seeded notices replayed exactly, and three OPM holiday schedules were checked. These tests measure implementation of the example rules. Source currency depends on the dated guidance review. No legal accuracy or real-world timeliness guarantee follows from the test counts.

The demo cannot determine exceptional relief, all local closures, international periods, mailing timeliness, assessment or collection limitation periods, liability, or a response strategy. It never drafts responses, files documents, transmits data to the IRS or accepts uploads. A downloaded calendar is a static copy. Remove obsolete imports manually after a replacement.
