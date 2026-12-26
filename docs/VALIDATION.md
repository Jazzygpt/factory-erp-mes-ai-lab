# Validation record - 11 December 2026

## Passed before delivery

| Layer | Evidence |
|---|---|
| OPC UA Python | 11 unittest tests passed |
| Vision Python | Six helper tests passed: JPEG framing, presence rules, durable recording, duplicate suppression, invalid camera data and confirmation state |
| Vision Node-RED functions | Seven validation/acknowledgement checks passed; Python sources also compiled |
| OPC UA protocol | Real asyncua 1.1.8 server/client ran locally; browsed eight variables, received a data-change subscription, and rejected a client write |
| MQTT protocol | Real local AMQTT test broker and Paho 2.1.0 client; missing application acknowledgement timed out and retained the event; a test responder then acknowledged retry and replay |
| SQLite outbox | Persistence across reopen, duplicate suppression, conflicting-payload rejection, sequence gaps, session reset, capacity handling and acknowledgement checks |
| ERP HTTP request | Mocked response verified GET-only access and selected response fields; redirects are rejected to prevent forwarding credentials; no live ERP credentials used |
| OPC UA Node-RED functions | 10 JavaScript checks passed, including parameterization, invalid-data rejection, acknowledgement gating and imported-flow consistency |
| SQL engine | Six scenarios passed in PGlite 0.6.3's embedded PostgreSQL engine: repeat migration, initial insert, identical replay, one-row identity, changed payload with same ID, and same sequence under another ID. Verification SQL also executed |
| Packaging | Python compilation, YAML parse, flow JSON parse, archive inventory and one-page PDF render reviewed |

The MQTT test responder is explicitly a test fixture. Its acknowledgement does not prove a database write. SQL semantics were tested separately in embedded PostgreSQL. No combined Node-RED/MQTT/PostgreSQL deployment has been claimed.

## Still requires the user's laptop

- Docker image build and Compose startup (Docker is unavailable in the preparation environment).
- Installed Node-RED 0.16.2 connector and existing PostgreSQL 16 working together with local credentials.
- Live source -> collector -> existing Mosquitto -> Node-RED -> manufacturing database -> acknowledgement.
- Live ERPNext read-only work-order report using the correct Frappe site URL and permissions.
- Interruption/recovery checks on the laptop and evidence of the new flow's actual throughput.

## Reproduce component checks

From `opcua-source`, install `tests/requirements-test.txt` in a separate Python virtual environment; run `python -m unittest discover -s tests -v`.

Run `node tests/test_node_red.cjs` for flow/function checks. For embedded PostgreSQL checks, run `npm install --prefix tests`, then `npm test --prefix tests` (Node.js required). These install test dependencies only.

From `vision`, run `python -m unittest -v` and `node test_node_red.cjs`. These helper checks do not need a camera, model download or an inference-stack installation.

The PDF source requires ReportLab and DejaVu Sans regular/bold TTF files. Set `ZEBLINE_FONT_DIR` to the directory containing those files to regenerate it on another operating system. The delivered PDF embeds the fonts and needs no installation to view.

## Known boundaries

Simulation is explicit. No physical PLC, safety function, production OEE accuracy, ISA-95 certification, OPC UA ISA-95 companion-model conformance, automatic ERP posting, or end-to-end exactly-once delivery has been asserted.

## Laptop deployment results — 11–12 December 2026

Deployed on the existing lab without recreating ERPNext/MES services or volumes: two new containers (`opcua-source`, `opcua-collector`), one table (`opcua.telemetry_samples`) and one Node-RED tab reusing the existing broker connection.

| Check | Evidence |
|---|---|
| Live source → collector → Mosquitto → Node-RED → PostgreSQL → acknowledgement | 5,456 rows from `cell01-opcua-sim`; `MES confirmed event_id=…` collector log lines |
| MES outage | Initial database authentication failure: samples stayed queued and retried, then drained after the credential was corrected |
| Duplicate replay | Stored event re-published via `mosquitto_pub`: count for that `event_id` remained 1 |
| Collector restart | 20 s stop: resumed with `gap_before = 15` at sequence 5,473 |
| Unplanned gap | 3 samples at sequence 2,929; detected, cause under investigation |

Still not run live: ERPNext read-only work-order report (`WORK_ORDER` blank) and camera-to-MES acknowledgement.

## Lidar stock check - 25 December 2026

| Check | Where it ran | Evidence |
|---|---|---|
| Slot detector, 100 simulated racks, 3 cm noise, two objects in the aisle | Laptop | 974 of 1,200 correct, 226 `UNKNOWN`, 0 wrong |
| Edge agent failure test | Laptop | 60 sent, 60 stored, 0 missing, 0 doubled, 3 of 3 bad results blocked |
| Scans to live MES | Laptop, live lab | 20 of 20 acknowledged; 240 slot rows; 0 doubled |
| Comparison with live ERPNext stock | Laptop, live lab | 3 of 3 planted mistakes, 0 false alarms, 1 slot sent for rescan |
| Real recorded scans | Laptop | 3,326 of 6,364 labelled objects found cleanly (52.3%) in 3,277 scans |
| Larger simulated runs, MES outage and ERPNext 15 and 16 setup and undo | Separate test environment | Summarised in `lidar/README.md` |

The demo setup moved 9 x `AAL-BRACKET-001` from Finished Goods to test rack locations with `MAT-STE-2026-00005`. No work order was created or changed. The rack scans are simulated and no physical lidar sensor was used.

## Robot rescan - 25 December 2026

| Check | Where it ran | Evidence |
|---|---|---|
| Robot checks slot R2C1 | Laptop | `EMPTY`, as in the simulated rack |
| 36 slots on 3 unseen simulated racks | Separate test environment | 36 right, 0 wrong |
| Blocked view, closed aisle, wrong starting place | Separate test environment | `UNKNOWN` each time, one run each |
| Full loop: 4 tasks, 3 approved, 1 rejected | Laptop, live lab | 2 `CONFIRMED`, 1 `CLEARED`, 1 `REJECTED`; rejected slot not visited |
| MQTT, MES and ERP outages, crash, duplicate and skipped approval | Separate test environment, stand-in for ERPNext | Summarised in `lidar/rescan/README.md`, one run each |

The rescan reads ERP stock and does not change it. No work order was created or changed. The robot, warehouse and lidar are simulated.

## AI stock investigation - 25 December 2026

| Check | Where it ran | Evidence |
|---|---|---|
| 3 stock mistakes investigated | Laptop, live lab | 2 suggested causes and 1 `NOT_ENOUGH_EVIDENCE`, saved in `lidar/investigation/findings/` |
| Invented, contradicted and unconfirmed suggestions | Separate test environment, stand-in for ERPNext | Refused, one run each |
| Write attempts through the MES connection | Separate test environment | Blocked by PostgreSQL |

Not a blind test: the mistakes were planted and Claude had helped build the demo. All causes are unconfirmed suggestions.

## Any work order, shared list and AI evaluation - 26 December 2026

| Check | Where it ran | Evidence |
|---|---|---|
| Investigation on 17 planted work orders, including one with 70 batches, one ERP does not know and one where ERP does not answer | Test environment, real PostgreSQL, stand-in for ERPNext | 36 automated tests, also run in GitHub Actions |
| Shared list: same objects and links in the definition and the database, with and without the camera and lidar tables | Test environment | Part of the same tests |
| AI role cannot approve, change, delete or touch MES tables | Test environment | Refused by PostgreSQL |
| Help desk reads orders from the shared list | Test environment | Earlier order test unchanged and passing; 22 tests in total |
| AI on 23 planted problems, two models, one run each | Test environment | [Results and failures](../evaluation/README.md) |

Not done: none of this has been installed on the laptop lab or run against the live ERPNext yet. The Node-RED flow that posts to ERP by hand was not changed, and still names one fixed work order.
