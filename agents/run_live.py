"""Runs the rule-based modules on live ERP and MES data. Usage: run_live.py <work order>"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agents.lab import LabError, check_id, read_erp
from agents.live_adapter import snapshot
from agents.orchestrator import Supervisor


def read_erp_order(work_order):
    """The ERPNext work order. None when ERPNext answers but does not know it."""
    wo = check_id(work_order)
    found = read_erp("Work Order", ["name", "production_item", "qty", "produced_qty", "status"], [["name", "=", wo]])
    return found[0] if found else None


def build_report(mes, erp, erp_problem=None):
    p = mes["progress"][0]
    report = Supervisor().run({
        "work_order": mes["work_order"], "target_quantity": p["target_quantity"], "mes_good": p["good_quantity"],
        "mes_rejected": p["rejected_quantity"], "machine_good": p.get("last_machine_good"),
        "erp_manufactured_qty": erp["produced_qty"] if erp else None,
        "batches": [{k: b.get(k) for k in ("batch_id", "quantity", "status", "erp_stock_entry")} for b in mes["batches"]],
    })
    report["source"] = "LIVE_ERPNEXT_AND_MES" if erp else "LIVE_MES_ONLY"
    report["data_provenance"] = {
        "erp_source": "LIVE_ERPNEXT_API", "mes_source": "LIVE_POSTGRESQL",
        "erp_quantity_verified": erp is not None,
        "erp_problem": erp_problem if erp is None else None,
        "erp_target": erp["qty"] if erp else None,
        "erp_status": erp["status"] if erp else None, "erp_product": erp["production_item"] if erp else None,
        "mes_status": p["status"], "mes_last_updated": p.get("updated_at"),
        "investigation_time_utc": datetime.now(timezone.utc).isoformat(), "time_windows_reconciled": False,
    }
    report["operational_warning"] = ("ERP and MES quantities are real snapshots but their counter baselines and "
                                     "production periods have not been independently reconciled.")
    return report


def live_report(work_order):
    mes = snapshot(work_order)
    try:
        erp, problem = read_erp_order(work_order), None
        if erp is None:
            problem = f"ERPNext has no work order {mes['work_order']}"
    except LabError as error:       # the MES half is still useful, and the report says the ERP half is missing
        erp, problem = None, str(error)
    return mes, build_report(mes, erp, problem)


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    mes, report = live_report(sys.argv[1])
    out = ROOT / "reconciliation"
    (out / "live_snapshot.json").write_text(json.dumps(mes, indent=2), encoding="utf-8")
    (out / "live_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\n=== LIVE ERP + MES INVESTIGATION ===")
    print("Work order:", mes["work_order"])
    print("ERP manufactured:", report["agents"][0]["evidence"]["manufactured_quantity"] or report["data_provenance"]["erp_problem"])
    print("MES good:", mes["progress"][0]["good_quantity"])
    print("Findings:", report["supervisor_summary"]["total_findings"])
    print("Decision:", report["governance"]["decision"])
    print("ERP writes:", report["governance"]["erp_write_performed"])


if __name__ == "__main__":
    try:
        main()
    except LabError as error:
        raise SystemExit(str(error))
