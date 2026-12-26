# Factory MES and AI Lab

**Operator tools | ERP and MES integration | AI with human approval**

**[Watch the full project demo (2:43)](docs/demos/full-project.mp4)** or [see all demo videos](docs/demos/README.md).

## Start here: the factory help desk

[![Factory help desk](helpdesk/docs/orders.png)](helpdesk/README.md)

A web app that lets operators find order status, hand over a shift, chase late material and answer repeated questions without waiting for a support person. Built with React, TypeScript, Node.js and PostgreSQL. Claude can draft, fixed rules check the figures, and a person approves.

You only need Docker, and it runs on invented data:

```
cd helpdesk
docker compose up --build
```

Then open http://localhost:8090. [Watch the 90-second demo](helpdesk/docs/demo.mp4), or read [how it works, how it is tested and what is not done yet](helpdesk/README.md).

## Lidar and robot stock check

When a lidar scan of the rack disagrees with ERP stock, the MES raises a task. A person approves it, a simulated ROS 2 robot checks the slot, and the result goes back to the MES. ERP is never changed automatically.

| The simulated robot checks a slot | The detector against the right answers |
| --- | --- |
| [![Simulated robot scanning a warehouse rack](lidar/robot/images/robot.gif)](lidar/rescan/README.md) | [![Simulated rack scan with the detector result for each slot](lidar/images/simulated_rack.png)](lidar/README.md) |

Built with C++, Rust, Python and ROS 2. The rack, sensor and robot are simulated. [How the lidar check works, including its results on real recorded scans](lidar/README.md).

## One shared list, and an AI that is tested

The AI tools and the help desk read the same [list of factory objects](model/README.md): work order, batch, serial, machine, stock, investigation and proposal, plus the camera, rack and robot records. Claude can investigate any work order and save a suggestion. A named person decides, and nothing is posted to ERP.

**Tested on 23 planted problems:** the right cause was saved in 22 (Claude Haiku) and 21 (Claude Sonnet). First tries were right in 20 and 19, before fixed rules stepped in. [See every failure](evaluation/README.md).

## The lab behind it

A hands-on automotive assembly lab connecting an ERP system, a simulated manufacturing execution environment, shop-floor telemetry and an AI-accessible investigation layer. The project demonstrates how manufacturing data can be collected, reconciled, traced to individual transactions and presented for evidence-based human review.

> **When ERP and the shop floor disagree, which one is right — and can you prove it?**
>
> This lab connects ERP work orders, an MES database and simulated shop-floor signals so that every sample is acknowledged, de-duplicated and gap-checked before anyone, human or AI, draws a conclusion from it.

![ISA-95 functional architecture](docs/Zebline_ISA95_Architecture.png)

**Current state:** Working local prototype with verified ERP–MES batch reconciliation and a read-only investigation, in which fixed Python rules check the facts and Claude does the reasoning. The environment uses simulated production data; it is **not** a production-certified manufacturing solution.

## December additions: vision, OPC UA and ISA-95

The repository now includes source for the local camera inspection app and a Docker OPC UA extension. Both use the existing MQTT/Node-RED/PostgreSQL lab. The OPC UA extension adds simulated PLC-style signals through a real OPC UA subscription, a durable SQLite outbox, MES acknowledgements and an optional read-only ERPNext work-order report.

| Module | Start here | Verified scope |
| --- | --- | --- |
| Local camera inspection | [vision/READ_ME_FIRST.md](vision/READ_ME_FIRST.md) | Earlier DroidCam/YOLO laptop test; local helper and Node-RED function checks. Live camera-to-MES acknowledgement remains pending. |
| Docker OPC UA source | [opcua-source/README.md](opcua-source/README.md) | Deployed on the existing lab; delivery, duplicate replay and restart recovery verified live (12 Dec 2026). |
| Lidar stock check | [lidar/README.md](lidar/README.md) | Simulated rack scans stored in the live MES and compared with ERPNext stock (25 Dec 2026). Detector also tested on 3,277 real recorded scans: 52.3% of labelled objects found cleanly. No physical sensor. |
| Robot rescan | [lidar/rescan/README.md](lidar/rescan/README.md) | Stock mismatch to MES task, human approval, simulated ROS 2 robot, result back in the MES (25 Dec 2026). No physical robot. |
| Shared list of objects | [model/README.md](model/README.md) | Tested on 26 Dec 2026 with real PostgreSQL and a stand-in for ERPNext. Not installed on the laptop lab yet. |
| AI evaluation | [evaluation/README.md](evaluation/README.md) | 23 planted problems, two models, one run each. Failures published. |
| AI stock investigation | [lidar/investigation/README.md](lidar/investigation/README.md) | Claude suggests causes for confirmed stock mistakes; fixed rules can refuse them (25 Dec 2026) |
| ISA-95 mapping | [One-page architecture PDF](docs/Zebline_ISA95_Architecture.pdf) and [mapping notes](docs/ISA95_Mapping.md) | Functional activity mapping, with simulated signals and implementation limits labelled. |
| Validation | [Validation record](docs/VALIDATION.md) | Component checks and live laptop deployment results. |

The Windows runtime location is `C:\Dev\zebline-local-vision`. Copy the contents of `vision/` there and place `opcua-source/` below it. Preserve any existing local `.env`, model weights and saved results. Neither module's inspection/sample rows automatically create production counts, ERP stock entries or machinery commands. The optional work-order report uses ERP GET and a read-only MES query.

The existing [Zebline web demonstration](https://zeblinesystems.com/lab/) uses simulated data. It is separate from the local ingestion modules and is not evidence that a physical machine or camera is connected to the website.

## Verified on a live deployment (11–12 December 2026)

Simulated OPC UA cell signals → collector → existing Mosquitto → Node-RED → PostgreSQL MES → acknowledgement, on the running lab.

| What was tested | Result |
| --- | --- |
| End-to-end delivery | 5,456 samples stored over about 23 hours |
| Database-backed acknowledgement | Collector marks an event done only after a matching committed row |
| Durable queue during an MES outage | Samples queued and retried, then drained once the database connection worked |
| Duplicate replay | A stored event re-published through Mosquitto still has exactly 1 row; 0 duplicate source/session/sequence identities |
| Collector restart | Stopped 20 s; resumed with the 15 missed samples recorded as `gap_before = 15` |
| Open finding | 3 samples missing at sequence 2,929 overnight, detected and recorded; cause not yet diagnosed |

Machine signals are simulated; protocols, transport, database and failure handling are real. No physical PLC, OEE accuracy, exactly-once delivery or ISA-95 certification is claimed.

## What this project demonstrates

- **ERP and shop-floor integration:** ERPNext manufacturing work orders and Stock Entries alongside MQTT-driven production telemetry and a PostgreSQL MES data model.
- **Production visibility:** Work-order progress, good/rejected quantities, machine counters and MES batch records.
- **Traceability:** Serial-to-batch, work-order and ERP manufacturing transaction references where those links exist.
- **Deterministic reconciliation:** Comparison of ERP manufactured quantities, MES batches and submitted manufacturing Stock Entries, including unmatched transactions.
- **AI-assisted investigation:** Five rule-based Python modules check the data and propose possible causes and actions. Claude calls them through FastMCP and does the reasoning. The modules are fixed rules, not AI models.
- **Governance:** The AI reads ERPNext and MES production data and cannot change either. It can save a suggestion, which waits for a named person.

## System architecture

```mermaid
flowchart TD
    SIM["Simulated assembly line"] --> MQTT
    OPC["Simulated OPC UA cell"] --> COL["Read-only collector"] --> MQTT
    RACK["Simulated lidar rack scan"] --> EDGE["Rust edge agent"] --> MQTT
    CAM["Phone camera and YOLO"] -. "live link pending" .-> MQTT
    MQTT["MQTT broker"] --> NR["Node-RED"]
    NR --> MES[("PostgreSQL MES")]
    NR --> ERP["ERPNext"]

    MES --> STOCK["Stock check: lidar against ERP"]
    ERP --> STOCK
    MES --> RULES["Rule-based investigation"]
    ERP --> RULES
    MES -. "same tables, sample data" .-> DESK["Help desk web app"]
    CLAUDE["Claude through MCP"] <--> RULES
    CLAUDE -- "drafts" --> DESK

    STOCK -- "mismatches" --> PEOPLE["A person reviews and approves"]
    RULES -- "findings" --> PEOPLE
    DESK -- "drafts" --> PEOPLE
    PEOPLE -- "approved slots only" --> ROBOT["Simulated ROS 2 robot rescans the slot"]
    ROBOT -- "result, through the edge agent and MQTT" --> DONE["Task closed in the MES. ERP is not changed"]

    classDef systems fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef analysis fill:#ede9fe,stroke:#7c3aed,color:#4c1d95
    classDef review fill:#dcfce7,stroke:#16a34a,color:#14532d
    class SIM,OPC,COL,CAM,RACK,EDGE,ROBOT,MQTT,NR,ERP,MES,DONE systems
    class STOCK,RULES,CLAUDE,DESK analysis
    class PEOPLE review
```

The Node-RED integration layer and the Python investigation layer have **different permissions and responsibilities**. Manufacturing transaction posting exists in the integration prototype; AI-driven investigation does not post, amend or close ERP records. The exported manufacturing-posting flow was observed to begin with a manual inject node, not a continuously scheduled batch-posting trigger.

## Technology stack

| Layer | Technology | Role |
| --- | --- | --- |
| Manufacturing ERP | ERPNext | Work orders, BOMs, manufacturing Stock Entries |
| Manufacturing execution | PostgreSQL | Production events, batch records and work-order progress |
| Shop-floor simulation | MQTT | Production and machine telemetry |
| Integration orchestration | Node-RED | Data routing and ERP/MES integration flows |
| Investigation and data access | Python | Live queries, transaction reconciliation and root-cause analysis |
| AI tool interface | FastMCP | Tools for structured manufacturing investigation |
| AI client | Claude Desktop | Natural-language interaction with the investigation tools |
| Local infrastructure | Docker | Containerised components |
| Additional PLC-style source | OPC UA / asyncua | Simulated process with real read-only subscription transport |
| Camera inspection | DroidCam / YOLO11 nano | Local object-presence results; not a validated defect classifier |
| Lidar stock check | C++ / PCL, Rust, Python | Simulated rack scans, acknowledged delivery to MES, read-only comparison with ERP stock |
| Help desk web app | React, TypeScript, Node.js, Fastify, PostgreSQL | Order status, handover and supplier drafts, repeated questions; runs on sample data |
| Robot rescan | ROS 2 Jazzy, Nav2, Gazebo, Python, PostgreSQL | Simulated robot checks approved slots; approval and task order enforced in the database |

## Implemented capabilities

### ERP and MES integration

- Read ERPNext work-order data and inspect submitted manufacturing Stock Entries.
- Capture simulated production, rejection and machine-counter data in the MES environment.
- Record MES batches with ERP Stock Entry references where available.
- Trace an example serial through MES batch, manufacturing work order and ERP transaction.
- Reconcile ERP manufacturing entries against the MES batch ledger without changing source records.

### Rule-based investigation with Claude

**The modules in `agents/` are fixed Python rules, not AI models.** Claude is the AI: it calls them through the MCP server and reasons over what they return.

The investigation workflow combines role-specific analysis across production, machine data, ERP reconciliation, supporting exception analysis and governance. Its deterministic evidence checks are separated from explanatory hypotheses.

| Module | Responsibility |
| --- | --- |
| `agents/lab.py` | The one place that reads the MES and ERPNext, and saves a suggestion |
| `agents/order_investigation.py` | Gather the facts on any work order and refuse a suggested cause they do not support |
| `agents/run_live.py` | Gather live ERP and MES evidence and produce an investigation snapshot |
| `agents/root_cause.py` | Analyse discrepancies, rank findings and recommend corrective actions |
| `agents/batch_audit.py` | Match MES batches to submitted ERP manufacturing Stock Entries |
| `agents/posting_agent.py` | Produce a posting proposal and risk assessment **without executing it** |
| `agents/integrated_investigation.py` | Combine root-cause and transaction-level reconciliation outputs |
| `agents/stock_investigation.py` | Gather evidence on a stock mistake and refuse a suggested cause the evidence does not support |
| `mcp-server/server.py` | Expose investigation functions to Claude Desktop through FastMCP |

Verified MCP capabilities include `work_order_progress`, `mes_batches`, `trace_serial`, `investigate_work_order`, `investigate_root_cause`, `investigate_integrated_work_order`, `stock_mismatches`, `stock_mismatch_evidence` and `check_stock_finding`. Newer tools (`work_order_evidence`, `save_order_finding`, `shared_objects`, `list_shared_objects`, `get_shared_object`) are tested, but not yet used on the laptop lab. These tools enable both targeted queries and a combined investigation of a manufacturing work order.

## Verified demonstration: work-order reconciliation

**Work order:** `MFG-WO-2026-00003`
**Item:** `AAL-BRACKET-001`
**Environment:** Simulated automotive assembly production

In a verified investigation, ERPNext recorded **20 manufactured units** against a **1,200-unit target**, while the MES production counter was substantially higher. Transaction-level auditing explained how the 20 ERP units were recorded:

| Reconciliation evidence | Observed result |
| --- | ---: |
| ERP target quantity | 1,200 |
| ERP manufactured quantity | 20 |
| Submitted ERP manufacturing Stock Entries | 2 |
| MES batch records | 1 |
| MES-linked manufacturing quantity | 10 |
| Unmatched ERP manufacturing quantity | 10 |
| Root-cause findings generated | 5 |
| Governance decision | `HUMAN_REVIEW_REQUIRED` |
| ERP/MES writes by investigation | 0 |

**Confirmed traceability match**

```text
Serial: AAL-BRACKET-001-000826
  -> MES batch: MES-MFG-WO-2026-00003-826-835
  -> Work order: MFG-WO-2026-00003
  -> ERP Stock Entry: MAT-STE-2026-00004 (10 units)
```

**Unmatched transaction:** `MAT-STE-2026-00003` is another submitted manufacturing Stock Entry for **10 units**, created on **29 October 2026**, with no corresponding MES batch reference in the audited batch ledger.

This establishes a **traceability gap**, not proof of a duplicate, erroneous or unauthorised ERP transaction. The entry may originate from earlier test activity; its creation mechanism has not been conclusively established.

### Outstanding discrepancies and hypotheses

The integrated investigation also identified:

1. **Production target overrun:** MES good production exceeded the 1,200-unit target; simulator target-enforcement logic requires review.
2. **Batch coverage gap:** Only 10 good units were represented in the MES batch ledger during the verified run.
3. **ERP posting coverage gap:** MES batch-linked manufacturing posted to ERP covered only a small portion of MES good production.
4. **ERP transaction traceability gap:** One 10-unit Stock Entry lacked a corresponding MES batch reference.
5. **Machine counter baseline gap:** The machine good counter exceeded MES good quantity by 6,253 units, consistent with—but not proof of—a cumulative counter baseline issue.

The root-cause explanations remain **hypotheses until independently verified**. ERP, MES and machine values are queried sequentially, so the investigation is **not an atomic cross-system snapshot**. Production counters may change between reads.

## Run the investigation

With the local ERPNext, PostgreSQL MES and MCP environment already configured and running, execute from the repository root. Any work order the MES knows will do:

```powershell
py .\agents\integrated_investigation.py MFG-WO-2026-00003
```

The command combines live investigation and batch-audit results, and writes a local report to:

```text
reconciliation/integrated_report.json
```

Alternatively, use Claude Desktop with the registered FastMCP tool:

```text
Call investigate_integrated_work_order for MFG-WO-2026-00003.
Identify unmatched ERP manufacturing entries, distinguish observed
facts from root-cause hypotheses, and show the governance decision.
Do not modify ERP or MES data.
```

**Prerequisites:** Running local services, valid read access to ERPNext and PostgreSQL MES, and the project's configured Python dependencies. This README documents an already-configured lab; only the [help desk](helpdesk/README.md) has a tested one-command start. A clean-machine guide for the rest of the lab is future work.

## Governance and safety boundaries

- The integrated investigation is **read-only** against the ERP and MES source systems.
- A suggestion the AI saves goes to the shared list as `WAITING`. The database lets the AI add one, and not approve, change or delete one.
- Approving a proposal records a decision. A person carries it out.
- The posting agent generates **proposals**, not manufacturing transactions.
- `HUMAN_REVIEW_REQUIRED` is an investigation decision, **not** a completed approval workflow.
- No AI-initiated Stock Entry creation, work-order closure or automatic corrective-action execution is enabled.
- Verified observations are distinguished from inferred root causes.
- Secrets are kept in local environment configuration and must not be committed to Git.
- The manufacturing event stream and transactions are part of a **simulation / engineering lab**, not live plant operations.

## Repository map

| Location | Contents |
| --- | --- |
| `agents/` | Live investigation, batch auditing, root-cause analysis and proposal generation |
| `model/` | The shared list of objects and links, used by the AI tools and the help desk |
| `evaluation/` | Planted problems, the AI's unedited answers, and the marking |
| `mcp-server/` | FastMCP implementation and tool definitions |
| `node-red/` | Exported integration flow configuration |
| `database/` | MES database materials |
| `reconciliation/` | Local investigation outputs and reports; generated artifacts should remain untracked |
| `vision/` | Windows local camera app, MQTT delivery, Node-RED flow and additive inspection schema |
| `opcua-source/` | Docker OPC UA source/collector, outbox, telemetry schema and read-only work-order report |
| `lidar/` | Lidar rack simulator, slot detector, Rust edge agent, MES link, ERP stock check, real-scan test, simulated robot, rescan tasks and AI investigation findings |
| `helpdesk/` | Operator web app: React screens, TypeScript API, MCP server, tests and one-command demo |
| `docs/` | ISA-95 architecture, validation status and deployment/Git guidance |

## Roadmap

| Phase | Planned improvement | Status |
| --- | --- | --- |
| Integrated investigation | Read-only ERP–MES reconciliation and Claude MCP tool | **Verified in local lab** |
| Camera integration | Object-presence capture and MES acknowledgement | Source included; live acknowledgement pending |
| OPC UA extension | PLC-style source, MQTT forwarding and work-order evidence | **Verified in local lab** (12 Dec 2026) with simulated signals; no physical PLC |
| Lidar stock check | Rack scan to MES to ERP comparison | **Verified in local lab** with simulated scans; physical sensor not tested |
| Robot rescan | Mismatch to approved task to robot scan to MES result | **Verified in local lab** with a simulated robot; physical robot not tested |
| ISA-95 mapping | One-page functional architecture | Documented; no certification or companion-model conformance claimed |
| Any work order | Investigation no longer tied to one order | Tested with 17 planted orders; not yet run on the laptop lab |
| Shared list of objects | Same records for the AI, help desk, camera, lidar and robot | Tested; not yet installed on the laptop lab |
| Human approval | Named approval and a decision record | Working for robot rescans, help desk drafts and AI proposals. Carrying out an ERP correction stays manual |
| Production controls | Work-order target enforcement and counter baseline handling | Planned |
| Integration reliability | Repeatable batch generation, posting idempotency and safer retry behaviour | Planned |
| Engineering quality | Automated tests | Help desk, investigation and shared list tests run in GitHub Actions; other modules' tests are run by hand; live camera acceptance pending |

## Project context

This is an **independent engineering portfolio project** focused on manufacturing digitalisation, ERP/MES integration, production traceability and practical AI oversight. It illustrates a progression from **data collection → reconciliation → investigation → governed recommendation**. Approval execution and remediation remain future capabilities.

## Author

Built by **Jahanzeb** — mechanical and process engineer with 8+ years in UK Tier 1 automotive manufacturing (ERP: QAD, D365; MES: Siemens Opcenter), focused on making manufacturing data trustworthy enough for people and AI to act on.

[zeblinesystems.com](https://zeblinesystems.com/lab/) · [LinkedIn](https://www.linkedin.com/in/jahan-zeb-33744010b)
