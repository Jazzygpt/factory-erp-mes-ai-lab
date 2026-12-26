"""Reads what the MES knows about one work order. Usage: live_adapter.py <work order>"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agents.lab import LabError, check_id, read_mes


def snapshot(work_order):
    wo = check_id(work_order)
    progress = read_mes(f"""SELECT w.work_order_id, w.target_quantity, w.status, w.machine_id,
        coalesce(p.good_quantity, 0) AS good_quantity, coalesce(p.rejected_quantity, 0) AS rejected_quantity,
        p.last_machine_good, p.last_machine_rejected, p.updated_at, p.work_order_id IS NOT NULL AS has_production
        FROM public.work_orders w LEFT JOIN public.work_order_progress p USING (work_order_id) WHERE w.work_order_id = '{wo}'""")
    if not progress:
        raise LabError(f"The MES has no work order {wo}")
    # Every batch, not only the newest: a cut-off list would report false gaps.
    batches = read_mes(f"""SELECT batch_id, quantity, mes_good_start, mes_good_end, status, erp_stock_entry, posted_at
        FROM public.erp_production_batches WHERE work_order_id = '{wo}' ORDER BY created_at, batch_id""")
    baseline = read_mes(f"""SELECT mes_good_baseline, erp_manufactured_baseline, captured_at
        FROM public.erp_production_baselines WHERE work_order_id = '{wo}'""")
    return {"work_order": wo, "source": "LIVE_POSTGRESQL_MES", "mode": "READ_ONLY", "progress": progress, "batches": batches,
            "baseline": baseline[0] if baseline else None}


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    result = snapshot(sys.argv[1])
    (ROOT / "reconciliation" / "live_snapshot.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("LIVE MES SNAPSHOT CREATED")
    print("Work order:", result["work_order"])
    print("Batch rows:", len(result["batches"]))


if __name__ == "__main__":
    try:
        main()
    except LabError as error:
        raise SystemExit(str(error))
