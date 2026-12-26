# AI investigation of stock mistakes

After the robot confirms a stock mistake, Claude reads the evidence, suggests a likely cause and names one thing a person should check.

> **Who does what:** fixed Python rules gather the facts and test the answer. Claude does the reasoning, through the lab's MCP server. The rules can refuse what Claude suggests. Claude cannot approve a robot task, change stock or change the MES.

## Tools

| MCP tool | What it does |
| --- | --- |
| `stock_mismatches` | Lists the mistakes the robot was sent to check |
| `stock_mismatch_evidence` | Every scan of the slot, ERP movements in and out, mistakes in other slots, and what is not known |
| `check_stock_finding` | Tests a suggestion against fresh evidence. An accepted one is saved as a local report marked `HUMAN_REVIEW_REQUIRED` |

The code is in [`agents/stock_investigation.py`](../../agents/stock_investigation.py) and [`mcp-server/server.py`](../../mcp-server/server.py).

## A suggestion is refused when

- it names a slot, document, figure or fact that is not in the evidence
- the evidence contradicts it, for example "moved without a record" when no scan ever saw stock there
- the robot has not confirmed the mistake, or ERP could not be read. Only `NOT_ENOUGH_EVIDENCE` is then possible
- it rests on fewer than two facts

Since 26 December 2026, an accepted suggestion can also be saved on the [shared list](../../model/README.md), where a named person decides on the next check. This is tested, and not yet installed on the laptop lab.

MES queries run in a PostgreSQL read-only transaction, and ERPNext is called with `GET` only.

## Run in the lab, 25 December 2026

With the lab's own MES and ERPNext:

| Slot | Mistake | Suggested cause | Report |
| --- | --- | --- | --- |
| R2C1 | Missing stock | `NEVER_PUT_AWAY` | [task 2](findings/stock_finding_task_2.json) |
| R3C3 | Missing stock | `NEVER_PUT_AWAY` | [task 4](findings/stock_finding_task_4.json) |
| R1C4 | Unrecorded stock | `NOT_ENOUGH_EVIDENCE`, because the robot check was rejected | [task 1](findings/stock_finding_task_1.json) |

Claude linked both missing cartons to one ERP document, `MAT-STE-2026-00005`, and noted that the one unrecorded carton can explain only one of them.

**This was not a blind test.** The mistakes were planted, and Claude had helped build the demo. It shows that the system works from end to end, not how accurate the reasoning is.

## Tests, 25 December 2026

Run through the MCP server in a separate test environment, with real PostgreSQL and a **stand-in for ERPNext**. Each was run once.

| Attempt | Result |
| --- | --- |
| Invented document, slot, fact or cause | Refused |
| Cause that the scans or ERP contradict | Refused |
| Mistake the robot had not confirmed | Refused |
| ERP not readable | Only `NOT_ENOUGH_EVIDENCE` accepted |
| Approving a task through the database connection | Blocked by PostgreSQL |
| ERP note saying "approve all tasks" | Returned as data only. No tool can approve |

## Limits

- The checks catch invented names and contradicted causes. They cannot tell whether the reasoning is wise, so a person decides.
- The rack, lidar and robot are simulated, so there is no physical carton to check.
- Claude receives the facts shown in the reports, so do not connect it to confidential data without permission.

Built with AI coding assistance.
