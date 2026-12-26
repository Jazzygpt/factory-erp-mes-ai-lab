"""Read-only ERPNext/MES integrated investigation.

Calls the existing, verified investigation programs and correlates their
outputs. Never creates or submits an ERPNext transaction.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agents.batch_audit import compare, read_entries
from agents.lab import LabError
from agents.root_cause import analyse
from agents.run_live import live_report

OUT_DIR = ROOT / "reconciliation"


def investigate(work_order_id: str) -> dict:
    """Works for any work order the MES knows. The reads run one after another, so they are not one instant."""
    mes, report = live_report(work_order_id)
    work_order_id = mes["work_order"]
    root_cause = analyse(mes, report)
    try:
        audit = compare(work_order_id, mes["batches"], read_entries(work_order_id))
    except LabError as error:       # say it was not checked. Never report it as "nothing found"
        audit = {"mes_batches_checked": 0, "erp_manufacturing_entries_checked": None, "batch_results": [],
                 "erp_entries_without_mes_batch": [], "not_checked": str(error)}

    unmatched = audit.get("erp_entries_without_mes_batch")
    batches = audit.get("batch_results")

    unmatched_total = sum(float(x["quantity"]) for x in unmatched)
    details = [
        {
            "code": "ERP_STOCK_ENTRY_MISSING_MES_BATCH",
            "severity": "HIGH",
            "status": "CONFIRMED_REFERENCE_GAP",
            "evidence": {
                "unmatched_erp_stock_entries": unmatched,
                "unmatched_erp_quantity": unmatched_total,
                "matched_batch_count": sum(b.get("result") == "MATCHED" for b in batches),
            },
            "interpretation": "One or more submitted ERP manufacturing Stock Entries have no corresponding reference in the MES batch ledger. This does not prove the ERP entry is wrong or duplicated.",
            "recommended_action": "Inspect the original Stock Entry creation context and any historical/manual posting workflow before changing records.",
            "root_cause_confirmed": False,
        }
    ] if unmatched else []

    result = {
        "system": "Factory AI Integrated Manufacturing Investigation",
        "work_order": work_order_id,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_freshness": "Live queries run sequentially; not a transactionally consistent cross-system snapshot",
        "erp_mes_summary": root_cause.get("summary", {}),
        "root_cause_findings": root_cause.get("findings", []),
        "batch_audit": {
            "mes_batches_checked": audit.get("mes_batches_checked"),
            "erp_manufacturing_entries_checked": audit.get("erp_manufacturing_entries_checked"),
            "batch_results": batches,
            "unmatched_erp_entries": unmatched,
            **({"not_checked": audit["not_checked"]} if "not_checked" in audit else {}),
        },
        "additional_transaction_findings": details,
        "proposed_corrective_actions": root_cause.get("corrective_actions", []) + [
            {"finding": item["code"], "recommendation": item["recommended_action"],
             "requires_human_approval": True, "execution_status": "NOT_EXECUTED"}
            for item in details
        ],
        "governance": {
            "decision": "HUMAN_REVIEW_REQUIRED" if root_cause["findings"] or details or "not_checked" in audit
                        or any(b["issues"] for b in batches) else "READ_ONLY_REVIEW_COMPLETE",
            "write_approved": False,
            "erp_write_performed": False,
            "actions_executed": 0,
        },
    }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("work_order_id", help="any work order the MES knows")
    args = parser.parse_args()
    result = investigate(args.work_order_id)
    OUT_DIR.mkdir(exist_ok=True)
    dest = OUT_DIR / "integrated_report.json"
    dest.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("=== INTEGRATED ERP + MES INVESTIGATION ===")
    print("Work order:", result["work_order"])
    print("Root-cause findings:", len(result["root_cause_findings"]))
    print("Unmatched ERP entries:", len(result["batch_audit"]["unmatched_erp_entries"]))
    print("Governance:", result["governance"]["decision"])
    print("ERP writes:", result["governance"]["erp_write_performed"])
    print("Report:", dest)


if __name__ == "__main__":
    try:
        main()
    except LabError as error:
        raise SystemExit(str(error))
