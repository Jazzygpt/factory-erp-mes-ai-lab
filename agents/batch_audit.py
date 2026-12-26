"""Matches MES batches to ERP manufacturing entries, one by one. Usage: batch_audit.py <work order>"""
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agents.lab import LabError, check_id, read_erp
from agents.live_adapter import snapshot


def number(v):
    return Decimal(str(v or 0))


def read_entries(work_order):
    """Every submitted manufacturing Stock Entry for the order."""
    return read_erp("Stock Entry", ["name", "work_order", "docstatus", "purpose", "fg_completed_qty", "remarks"],
                    [["work_order", "=", check_id(work_order)], ["docstatus", "=", 1], ["purpose", "=", "Manufacture"]])


def compare(work_order, batches, entries):
    erp_by_name = {e["name"]: e for e in entries}
    refs = [str(b["erp_stock_entry"]) for b in batches if b.get("erp_stock_entry")]
    used_twice = {r for r, count in Counter(refs).items() if count > 1}
    results = []
    for batch in batches:
        ref = batch.get("erp_stock_entry")
        entry = erp_by_name.get(ref)
        quantity = number(batch.get("quantity"))
        issues = []
        if not ref:
            issues.append("NO_ERP_REFERENCE")
        elif ref in used_twice:
            issues.append("DUPLICATE_ERP_REFERENCE")
        if ref and not entry:
            issues.append("ERP_POSTING_NOT_VERIFIED")
        if entry and quantity != number(entry["fg_completed_qty"]):
            issues.append("QUANTITY_MISMATCH")
        results.append({"batch_id": batch.get("batch_id"), "mes_quantity": str(quantity), "erp_reference": ref,
                        "erp_quantity": str(number(entry["fg_completed_qty"])) if entry else None,
                        "result": "MATCHED" if not issues else "REVIEW", "issues": issues})
    unmatched = [{"stock_entry": e["name"], "quantity": str(number(e["fg_completed_qty"]))}
                 for e in entries if e["name"] not in set(refs)]
    clean = not unmatched and all(r["result"] == "MATCHED" for r in results)
    return {"work_order": work_order, "audit_type": "READ_ONLY_BATCH_RECONCILIATION", "mes_batches_checked": len(results),
            "erp_manufacturing_entries_checked": len(entries), "batch_results": results,
            "erp_entries_without_mes_batch": unmatched,
            "decision": "READ_ONLY_REVIEW_COMPLETE" if clean else "HUMAN_REVIEW_REQUIRED",
            "erp_writes": False, "posting_enabled": False}


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    mes = snapshot(sys.argv[1])
    report = compare(mes["work_order"], mes["batches"], read_entries(mes["work_order"]))
    (ROOT / "reconciliation" / "batch_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("\n=== BATCH LEVEL ERP RECONCILIATION ===")
    print("Work order:", report["work_order"])
    print("MES batches:", report["mes_batches_checked"])
    print("ERP manufacturing entries:", report["erp_manufacturing_entries_checked"])
    for b in report["batch_results"]:
        print(b["batch_id"], "|", b["result"], "|", ",".join(b["issues"]) or "VERIFIED")
    for e in report["erp_entries_without_mes_batch"]:
        print("UNMATCHED:", e["stock_entry"], "Qty:", e["quantity"])
    print("Governance:", report["decision"])
    print("ERP writes:", report["erp_writes"])


if __name__ == "__main__":
    try:
        main()
    except LabError as error:
        raise SystemExit(str(error))
