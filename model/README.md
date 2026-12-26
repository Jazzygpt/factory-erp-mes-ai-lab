# The shared list of factory objects

One list says what a work order, batch, serial, machine, stock document, investigation and proposal are, and how they link. The AI tools and the help desk both read it, so they give the same figures for the same order.

```mermaid
flowchart LR
    WO["Work order"] -- runs on --> M["Machine"]
    WO -- has batch --> B["Batch"]
    B -- contains --> S["Serial"]
    B -- posted as --> ST["Stock document"]
    INV["Investigation"] -- about --> WO
    INV -- suggests --> P["Proposal"]
    P -.-> H["A named person decides"]
    CAM["Camera inspection"] -- looked at --> WO
    CAM -- looked at --> S
    R["Robot task"] -- for order --> WO
    R -- checks --> RS["Rack slot"]
    INV -- about --> R
```

| File | Job |
| --- | --- |
| [objects.json](objects.json) | What each object means, where it comes from, what is simulated, and every link |
| [shared_objects.sql](shared_objects.sql) | The same list as read-only database views, plus the two tables for investigations and proposals |
| [setup_model.cmd](setup_model.cmd) | Adds it to the lab. It creates one new schema and changes no existing table |

A test compares the two files, so they cannot drift apart.

## What is real, what is simulated

| Object | State |
| --- | --- |
| Work order, batch, serial, stock document | Real records in the MES and ERPNext. The parts are simulated |
| Machine | Simulated |
| Investigation, proposal | Real records |
| Camera inspection | Tested with photos. The live phone camera to MES link is not confirmed |
| Rack slot, robot task | Real approval record. The lidar, rack and robot are simulated |

## Rules the database enforces

- The AI signs in as `shared_ai`. It can read, and add a suggestion. It cannot approve, change or delete one, or touch an MES table.
- A proposal starts as `WAITING`, needs a person's name to be decided, and can be decided once.
- An investigation cannot be rewritten.
- Approving records a decision. It does not post to ERP, change stock or start a machine.

## Limits

- **Checked in a test environment on 26 December 2026**, with real PostgreSQL and a stand-in for ERPNext. It has not been installed on the laptop lab yet.
- A stock document that no batch mentions is not on the list. The investigation finds it by asking ERPNext.
- OPC UA samples are not on the list yet.
- The person's name is typed, not checked by a sign-in.
