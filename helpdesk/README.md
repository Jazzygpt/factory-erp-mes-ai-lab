# Factory help desk

A small web app that lets operators and supervisors answer their own questions, on top of the MES in this repository. The aim is fewer questions that need a support person, and the app counts them.

![Work orders](docs/orders.png)

**[Watch the 90-second demo](docs/demo.mp4)** (captions, no sound)

| Screen | What it does |
| --- | --- |
| Orders | Shows each work order, what is wrong with it and what to do next |
| Ask | Answers "where is order 102?" from live MES data, with the figures it used |
| Handover | Drafts a shift handover. A named person corrects and approves it |
| Suppliers | Drafts a message about late material. Nothing is sent by the app |
| Investigations | Shows causes the AI suggested. A named person approves or rejects the proposed action. Nothing is posted to ERP |
| Repeated questions | Groups questions nobody has answered. Once a person writes a guide, the app answers them |

## Try it

You need Docker. No accounts, keys or paid services.

```
cd helpdesk
docker compose up --build
```

Open http://localhost:8090. All demo data is invented, and it is reset each time you start.

### Let Claude write the drafts

With the demo running, add this to `mcpServers` in the Claude Desktop config file, then restart Claude Desktop:

```json
"factory-helpdesk": {
  "command": "docker",
  "args": ["exec", "-i", "factory-helpdesk-demo-app-1", "node", "server/mcp.ts"]
}
```

Then ask Claude: "Write the shift handover and save it as a draft." It appears on the Handover screen for a person to approve.

## How it is built

React and TypeScript screens, a TypeScript API (Node.js, Fastify) and PostgreSQL.

```mermaid
flowchart LR
    OP["Operator or supervisor"] --> WEB["React screens"] --> API["Node.js API"]
    CD["Claude Desktop"] --> MCP["MCP server"] --> API
    API -- "read only" --> MES["MES tables"]
    API -- "read and write" --> HD["Help desk tables"]
```

| File | Job |
| --- | --- |
| `server/orders.ts` | Reads the MES and decides which orders have a problem |
| `server/objects.ts` | Reads the [shared list of factory objects](../model/README.md), the same one the AI tools use |
| `server/investigations.ts` | Lists suggested causes and records a person's decision |
| `server/questions.ts` | Matches a question to an order or a guide, and groups repeats |
| `server/drafts.ts` | Collects facts, writes and checks drafts, records decisions |
| `server/mcp.ts` | The five tools Claude can use |
| `sql/005_helpdesk.sql` | New tables, the approval rule and the restricted sign-in |

## Where AI is used, and where it is not

- **Order status, answers and problem checks are fixed rules.** No AI is involved.
- **Drafts can be written by Claude**, through Claude Desktop and the MCP server. Without Claude, fixed rules write a plainer draft. Each draft says which one wrote it.
- **Every draft keeps the facts it was written from.** A draft with a figure that is not in those facts is refused.
- **That check has limits.** It cannot see a real figure used in the wrong place, or a number written as a word. That is why a person approves every draft.
- **Claude has no approve tool**, and no database sign-in.

## Safety

- The app signs in to PostgreSQL as `helpdesk_app`, which can read production tables but not change them. A test proves this.
- The database refuses a draft that skips approval, is decided twice, or has its original text changed.

## Tests

There are 22 tests: 7 check the rules on their own, 11 run against a real PostgreSQL database, and 4 use a browser to cover the main jobs. GitHub Actions runs all of them, and starts the demo with the command above, on every pull request.

```
npm ci
npm run typecheck
OWNER_DATABASE_URL=postgres://... npm test    # a throwaway database with ../database/schema.sql loaded
npm run e2e                                   # with the demo running
```

## Not done yet

- **No sign-in.** People type their name. A real site needs company sign-in before approvals mean anything.
- **The investigation in the demo is an invented example.** In the lab, Claude saves them through the lab's MCP server. That link is tested, but not yet installed on the laptop lab.
- **Supplier orders are sample rows**, not read from ERPNext.
- **Order matching is simple.** It uses the order number and keywords, not language understanding.
- **Not used in a real factory.** This is a portfolio project with simulated data.
