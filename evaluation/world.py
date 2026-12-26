"""Builds a small invented factory in a throwaway database, with a stand-in for ERPNext.

Every problem in it is planted, so the right answer is known. Used by the tests and by the AI evaluation.
Usage: world.py            build it, then serve the ERP stand-in on port 8899 until stopped
Needs MES_DATABASE_URL to point at a throwaway PostgreSQL database whose name contains "test".
"""
import json
import os
import subprocess
import sys
import threading
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = datetime(2026, 12, 1, 6, tzinfo=timezone.utc)


class World:
    def __init__(self):
        self.sql, self.orders, self.entries, self.moves, self.down = [], {}, {}, {}, set()
        self.serial, self.count = 500, 0

    def add(self, statement, *values):
        quoted = ["NULL" if v is None else str(v) if isinstance(v, (int, float)) else "'" + str(v).replace("'", "''") + "'" for v in values]
        self.sql.append(statement.format(*quoted) + ";")

    def document(self):
        self.serial += 1
        return f"MAT-STE-2026-{self.serial:05d}"

    def order(self, wo, target, good, batches=(), extra=(), rejected=0, erp=True, produced=None, erp_target=None,
              baseline=None, production=True):
        """batches: (quantity, what ERP has). None = never posted, "MISSING" = document not in ERP, a number = quantity in ERP.
        extra: (quantity, note) manufacturing entries no batch knows about."""
        self.count += 1
        n = self.count
        machine = f"CELL-{n:02d}"
        self.add("INSERT INTO work_orders VALUES ({}, {}, {}, {}, 'IN_PROGRESS', {})", wo, f"Part {n}", machine, target, START.isoformat())
        self.add("INSERT INTO machine_active_order VALUES ({}, {})", machine, wo)
        if production:
            self.add("INSERT INTO work_order_progress VALUES ({}, {}, {}, {}, {}, {}, {})", wo, good, rejected, good, rejected, START.isoformat(), START.isoformat())
            self.add("INSERT INTO machine_samples (machine_id, sample_time, machine_status, produced, good_parts, rejected, source_protocol)"
                     " VALUES ({}, {}, 'RUNNING', {}, {}, {}, 'TEST')", machine, START.isoformat(), good + rejected, good, rejected)
        if baseline:
            self.add("INSERT INTO erp_production_baselines VALUES ({}, {}, {})", wo, *baseline)
        start, made = baseline[0] if baseline else 0, 0
        for i, item in enumerate(batches):
            quantity, in_erp, note = (*item, None)[:3]
            document = None if in_erp is None else self.document()
            batch = f"MES-{wo}-{start + 1}-{start + quantity}"
            self.add("INSERT INTO erp_production_batches VALUES ({}, {}, {}, {}, {}, {}, {}, {}, {})", batch, wo, quantity, start, start + quantity,
                     "PENDING" if document is None else "POSTED", document, (START + timedelta(minutes=i)).isoformat(),
                     None if document is None else START.isoformat())
            if document:
                self.add("INSERT INTO mes_unit_serials VALUES ({}, {}, {}, {}, {})", f"{wo}-{start + 1:06d}", batch, wo, document, START.isoformat())
            if isinstance(in_erp, int):
                self.entry(wo, document, in_erp, note)
                made += in_erp
            start += quantity
        for quantity, note in extra:
            self.entry(wo, self.document(), quantity, note)
            made += quantity
        if erp:
            self.orders[wo] = {"name": wo, "production_item": f"ITEM-{n:02d}", "qty": erp_target or target,
                               "produced_qty": made if produced is None else produced, "status": "In Process"}

    def entry(self, wo, name, quantity, note):
        self.entries[name] = {"name": name, "work_order": wo, "docstatus": 1, "purpose": "Manufacture", "fg_completed_qty": quantity, "remarks": note}

    def scan(self, cell, states, source, minute):
        event, at = str(uuid.uuid5(uuid.NAMESPACE_URL, f"{cell}{source}{minute}")), (START + timedelta(minutes=minute)).isoformat()
        self.add("INSERT INTO lidar.scans (event_id, source_id, scan_id, cell_id, scanned_at, simulated, event) VALUES ({}, {}, {}, {}, {}, true, {})",
                 event, source, f"{cell}-{source}-{minute}", cell, at, json.dumps({"schema_version": "zebline.lidar.scan.v1"}))
        for slot, state in states.items():
            self.add("INSERT INTO lidar.slot_observations VALUES ({}, {}, {}, NULL, 0, 100)", event, slot, state)
        return event

    def rack_task(self, task_id, cell, wo, slot, problem, erp_qty, first, robot, status, scan, robot_scan=None):
        """Goes through the real steps, because the database refuses a task that skips one."""
        self.add("INSERT INTO lidar.rescan_tasks (task_id, cell_id, slot_id, work_order, first_scan, first_state, problem, erp_qty)"
                 " OVERRIDING SYSTEM VALUE VALUES ({}, {}, {}, {}, {}, {}, {}, {})", task_id, cell, slot, wo, scan, first, problem, erp_qty)
        if status == "WAITING":
            return
        self.add("UPDATE lidar.rescan_tasks SET status = 'APPROVED', decided_by = 'Test person', decided_at = now() WHERE task_id = {}", task_id)
        self.add("UPDATE lidar.rescan_tasks SET status = 'RUNNING', worker = 'robot-sim-test', attempts = 1 WHERE task_id = {}", task_id)
        self.add("UPDATE lidar.rescan_tasks SET status = 'SCANNED', robot_state = {}, robot_scan = {} WHERE task_id = {}", robot, robot_scan, task_id)
        self.add("UPDATE lidar.rescan_tasks SET status = {}, conclusion = 'Checked by the simulated robot', finished_at = now() WHERE task_id = {}", status, task_id)

    def move(self, slot, quantity, note=None):
        name = self.document()
        self.moves.setdefault(slot, []).append({"posting_date": "2026-12-01", "posting_time": "05:00:00", "item_code": "ITEM-RACK",
                                                "actual_qty": quantity, "voucher_type": "Stock Entry", "voucher_no": name})
        self.entries[name] = {"name": name, "work_order": None, "docstatus": 1, "purpose": "Material Transfer", "fg_completed_qty": 0, "remarks": note}
        return name

    # ---- ERPNext stand-in: read-only ---------------------------------------------------------------
    def answer(self, doctype, filters):
        def fits(row):
            for field, how, value in filters:
                if how == "=" and row.get(field) != value or how == "in" and row.get(field) not in value:
                    return False
            return True
        if any(value in self.down for _, how, value in filters if how == "="):
            return None
        if doctype == "Work Order":
            return [o for o in self.orders.values() if fits(o)]
        if doctype == "Stock Entry":
            return [e for e in self.entries.values() if fits(e)]
        if doctype == "Warehouse":
            name = next(v for f, _, v in filters if f == "warehouse_name").removeprefix("LIDAR TEST ")
            return [{"name": name}] if name in self.moves else []
        if doctype == "Stock Ledger Entry":
            return self.moves.get(next(v for f, _, v in filters if f == "warehouse"), [])
        return []

    def serve(self, port=0):
        world = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                url = urllib.parse.urlparse(self.path)
                query = urllib.parse.parse_qs(url.query)
                rows = world.answer(urllib.parse.unquote(url.path).split("/")[-1], json.loads(query["filters"][0]))
                self.send_response(503 if rows is None else 200)
                self.end_headers()
                self.wfile.write(json.dumps({"data": rows or []}).encode())

            def log_message(self, *_):
                pass
        server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        os.environ.update(ERPNEXT_URL=f"http://127.0.0.1:{server.server_port}", ERPNEXT_API_KEY="test", ERPNEXT_API_SECRET="test")
        return server

    def load(self):
        url = os.environ["MES_DATABASE_URL"]
        if "test" not in url.rsplit("/", 1)[-1]:
            raise SystemExit("Refused: the database name must contain 'test', because everything in it is deleted")
        def run(*arguments, text=None):
            done = subprocess.run(["psql", url, "-q", "-v", "ON_ERROR_STOP=1", *arguments], input=text, text=True, capture_output=True)
            if done.returncode:
                raise RuntimeError("The test factory could not be built: " + done.stderr[:500])
        run("-c", "SET client_min_messages = warning; DROP SCHEMA IF EXISTS shared, lidar, vision, helpdesk CASCADE; DROP SCHEMA public CASCADE; CREATE SCHEMA public; GRANT USAGE ON SCHEMA public TO PUBLIC;")
        for name in ("database/schema.sql", "vision/sql/001_inspection_results.sql", "lidar/mes-link/003_lidar.sql", "lidar/rescan/004_rescan.sql",
                     "model/shared_objects.sql"):
            run("-f", str(ROOT / name))
        run("-f", "-", text="BEGIN;\n" + "\n".join(self.sql) + "\nCOMMIT;")


def build():
    from cases import plant             # beside this file
    world = World()
    plant(world)
    return world


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).parent))
    made = build()
    made.load()
    made.serve(8899)
    print(f"Ready: {len(made.orders)} ERP orders. ERP stand-in on port 8899", flush=True)
    threading.Event().wait()
