"""Runs the investigation, the shared list and the AI's rules on planted problems with known answers.

Needs psql, and MES_DATABASE_URL pointing at a throwaway PostgreSQL database whose name contains "test".
"""
import json
import subprocess
import sys
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "evaluation")]
from agents import lab, order_investigation as orders, stock_investigation as stock
from agents.integrated_investigation import investigate
from cases import CASES
from world import build


@pytest.fixture(scope="session", autouse=True)
def factory(tmp_path_factory):
    world = build()
    world.load()
    server = world.serve()
    stock.REPORTS = tmp_path_factory.mktemp("reports")
    yield world
    server.shutdown()


def codes(report):
    return {f["code"] for f in report["root_cause_findings"] + report["additional_transaction_findings"]}


# ---- Step 1: any work order --------------------------------------------------------------------------
def test_every_order_can_be_investigated(factory):
    for case in CASES:
        if case[1] == "order" and case[3] != [None]:
            report = investigate(case[0])
            assert report["work_order"] == case[0]
            assert report["governance"]["erp_write_performed"] is False


def test_different_orders_give_different_findings():
    assert codes(investigate("WO-2026-00107")) == set()
    assert "BATCH_COVERAGE_GAP" in codes(investigate("WO-2026-00101"))
    assert "ERP_STOCK_ENTRY_MISSING_MES_BATCH" in codes(investigate("WO-2026-00103"))


def test_a_clean_order_needs_no_review():
    assert investigate("WO-2026-00107")["governance"]["decision"] == "READ_ONLY_REVIEW_COMPLETE"


def test_more_than_50_batches_are_all_checked():
    audit = investigate("WO-2026-00115")["batch_audit"]
    assert audit["mes_batches_checked"] == 70
    assert [b["issues"] for b in audit["batch_results"] if b["issues"]] == [["ERP_POSTING_NOT_VERIFIED"]]


def test_erp_failure_is_reported_and_never_read_as_zero():
    for wo in ("WO-2026-00108", "WO-2026-00109"):
        report = investigate(wo)
        assert "ERP_ORDER_NOT_READ" in codes(report) and "ERP_BATCH_RECONCILIATION" not in codes(report)
        assert report["erp_mes_summary"]["erp_manufactured"] is None
        assert report["governance"]["decision"] == "HUMAN_REVIEW_REQUIRED"


@pytest.mark.parametrize("bad", ["WO-2026-00199", "x'; DROP TABLE work_orders; --", "", "../../etc"])
def test_unknown_and_harmful_ids_are_refused(bad):
    with pytest.raises(lab.LabError):
        investigate(bad)


def test_no_work_order_is_fixed_in_the_code():
    for file in [*(ROOT / "agents").glob("*.py"), *(ROOT / "mcp-server").glob("*.py")]:
        assert "MFG-WO-" not in file.read_text(encoding="utf-8-sig"), file


def test_the_command_line_takes_any_order():
    run = subprocess.run([sys.executable, str(ROOT / "agents" / "integrated_investigation.py"), "WO-2026-00103"], capture_output=True, text=True)
    assert run.returncode == 0 and "Work order: WO-2026-00103" in run.stdout, run.stderr


# ---- Step 2: one shared list -------------------------------------------------------------------------
def test_the_list_and_the_database_say_the_same():
    views = {r["v"] for r in lab.read_mes("SELECT table_name AS v FROM information_schema.views WHERE table_schema = 'shared'")}
    assert views - {"link"} == set(lab.OBJECTS["objects"])
    defined = {(k["from"], k["link"], k["to"]) for k in lab.OBJECTS["links"]}
    stock.check(901, "NEVER_PUT_AWAY", ["SCANS", "ERP_IN"], "ERP recorded stock and no scan saw it.", "Look for the carton.")
    orders.check("WO-2026-00103", "ERP_ENTRY_WITHOUT_BATCH", ["ERP_ENTRIES", "MES_BATCHES"], "One entry has no batch.", "Ask who made the entry.")
    used = {(r["f"], r["link"], r["t"]) for r in lab.read_mes("SELECT DISTINCT from_type AS f, link, to_type AS t FROM shared.link")}
    assert used == defined, "every link in objects.json appears in the test factory, and nothing else does"


def test_links_work_in_both_directions():
    order = lab.get_object("work_order", "WO-2026-00107")
    assert {"link": "runs_on", "type": "machine", "id": order["record"]["machine_id"]} in order["links_to"]
    batch = next(k["id"] for k in order["links_to"] if k["type"] == "batch")
    assert {"link": "has_batch", "type": "work_order", "id": "WO-2026-00107"} in lab.get_object("batch", batch)["linked_from"]


def test_camera_lidar_and_robot_are_on_the_same_list():
    kinds = {k["type"] for k in lab.get_object("work_order", "WO-2026-00107")["linked_from"]}
    assert {"inspection", "robot_task"} <= kinds
    assert lab.get_object("robot_task", "901")["links_to"] == [
        {"link": "checks", "type": "rack_slot", "id": "cellA/R1C1"}, {"link": "for_order", "type": "work_order", "id": "WO-2026-00107"}]
    facts = orders.evidence("WO-2026-00107")["facts"]
    assert facts["CAMERA"]["inspections"][0]["outcome"] == "DETECTED" and facts["RACK_CHECKS"]["tasks"]


def test_the_list_still_works_without_camera_and_lidar():
    url = os.environ["MES_DATABASE_URL"]
    sql = "BEGIN; DROP SCHEMA shared, lidar, vision CASCADE; " + (ROOT / "model" / "shared_objects.sql").read_text().replace("BEGIN;\nCREATE SCHEMA", "CREATE SCHEMA", 1).rsplit("COMMIT;", 1)[0]
    run = subprocess.run(["psql", url, "-qtA", "-v", "ON_ERROR_STOP=1", "-f", "-"], text=True, capture_output=True,
                         input=sql + "\nSELECT count(*) FROM shared.robot_task; SELECT count(*) > 0 FROM shared.link; ROLLBACK;")
    assert run.returncode == 0 and run.stdout.split() == ["0", "t"], run.stderr


# ---- Rules the AI cannot get past --------------------------------------------------------------------
def test_the_planted_cause_is_accepted_and_the_wrong_ones_are_refused():
    for wo, kind, _, accepted, _ in CASES:
        if kind != "order" or accepted == [None]:
            continue
        e = orders.evidence(wo)
        for cause in accepted:
            assert orders.problems_with(e, cause, list(e["facts"])[:2], "The facts show it.", "Check it.") == [], (wo, cause)
        assert orders.problems_with(e, "NO_DIFFERENCE", list(e["facts"])[:2], "x", "y") == [] or "NO_DIFFERENCE" not in accepted


@pytest.mark.parametrize("change, words", [
    ({"reasoning": "Document MAT-STE-2026-99999 is wrong"}, "MAT-STE-2026-99999"),
    ({"reasoning": "There are 777 parts missing"}, "777"),
    ({"cause": "BATCHES_NOT_POSTED"}, "does not fit"),
    ({"cause": "ALIENS"}, "not one of the possible causes"),
    ({"evidence_ids": ["ERP_ENTRIES", "GUESS"]}, "GUESS"),
    ({"evidence_ids": ["ERP_ENTRIES"]}, "two different facts"),
    ({"action": " "}, "proposed action"),
])
def test_bad_suggestions_are_refused_and_not_saved(change, words):
    good = {"cause": "ERP_ENTRY_WITHOUT_BATCH", "evidence_ids": ["ERP_ENTRIES", "MES_BATCHES"], "reasoning": "One entry of 50 has no batch.", "action": "Ask who made it."}
    count = lambda: lab.read_mes("SELECT count(*) AS n FROM shared.investigation")[0]["n"]
    before = count()
    answer = orders.check("WO-2026-00103", **{**good, **change})
    assert answer["accepted"] is False and words in " ".join(answer["refused_because"])
    assert count() == before


def test_times_from_the_facts_are_not_called_invented():
    e = stock.evidence(902)
    words = ["SCANS", "ERP_IN"], "Seen OCCUPIED at 06:01 UTC and EMPTY at 06:10.", "Look nearby."
    assert stock.problems_with(e, "MOVED_WITHOUT_RECORD", *words) == []
    assert lab.invented("Seen at 07:45", e) == ["7", "45"]


def test_a_refusal_says_what_can_still_be_saved():
    assert "only NOT_ENOUGH_EVIDENCE can be saved" in stock.check(906, "NEVER_PUT_AWAY", ["SCANS", "ERP_IN"], "Empty.", "Look.")["refused_because"][0]
    assert stock.check(906, "NOT_ENOUGH_EVIDENCE", ["SCANS", "ERP_IN"], "The robot has not looked yet.", "Send the robot.")["accepted"]


def test_an_accepted_suggestion_waits_for_a_person():
    answer = orders.check("WO-2026-00102", "BATCHES_NOT_POSTED", ["MES_BATCHES", "ERP_ENTRIES"], "3 batches, 300 parts, have no ERP document.", "Check why they were not posted.")
    assert answer["accepted"] and answer["posted_to_erp"] is False
    record = lab.get_object("proposal", answer["proposal"])["record"]
    assert record["status"] == "WAITING" and record["decided_by"] is None


@pytest.mark.parametrize("sql", [
    "UPDATE shared.proposals SET status = 'APPROVED', decided_by = 'Claude', decided_at = now()",
    "INSERT INTO shared.proposals (investigation_id, action, status, decided_by, decided_at) SELECT 1, 'x', 'APPROVED', 'Claude', now()",
    "DELETE FROM shared.investigations", "UPDATE work_orders SET target_quantity = 1", "INSERT INTO work_orders VALUES ('x','x','x',1)",
    "UPDATE lidar.rescan_tasks SET status = 'APPROVED'",
])
def test_the_ai_role_cannot_approve_or_change_anything(sql):
    with pytest.raises(lab.LabError, match="permission denied"):
        lab._psql(f"SET ROLE shared_ai; {sql};", read_only=False)


def test_reading_cannot_write():
    with pytest.raises(lab.LabError, match="read-only"):
        lab._psql("DELETE FROM machine_samples;", read_only=True)


def test_even_the_owner_cannot_decide_twice_or_rewrite_history():
    owner = lambda sql: lab._psql(sql, read_only=False)
    p = orders.check("WO-2026-00102", "BATCHES_NOT_POSTED", ["MES_BATCHES", "ERP_ENTRIES"], "Not posted.", "Check it.")["proposal"]
    with pytest.raises(lab.LabError):
        owner(f"UPDATE shared.proposals SET status = 'APPROVED', decided_by = ' ', decided_at = now() WHERE proposal_id = {p};")
    owner(f"UPDATE shared.proposals SET status = 'REJECTED', decided_by = 'Test person', decided_at = now() WHERE proposal_id = {p};")
    with pytest.raises(lab.LabError, match="already been decided"):
        owner(f"UPDATE shared.proposals SET status = 'APPROVED' WHERE proposal_id = {p};")
    with pytest.raises(lab.LabError, match="cannot be changed"):
        owner("UPDATE shared.investigations SET suggested_cause = 'x';")


def test_text_from_erp_or_the_ai_is_never_run_as_sql():
    text = "It's one entry'); DROP TABLE work_orders; -- $$ \\ \"quoted\""
    answer = orders.check("WO-2026-00103", "ERP_ENTRY_WITHOUT_BATCH", ["ERP_ENTRIES", "MES_BATCHES"], text, "Ask.")
    assert lab.get_object("investigation", answer["investigation"])["record"]["reasoning"] == text


# ---- The MCP server itself ---------------------------------------------------------------------------
def test_claude_has_no_tool_that_approves_or_posts():
    asyncio = pytest.importorskip("asyncio"); pytest.importorskip("fastmcp")
    sys.path.insert(0, str(ROOT / "mcp-server"))
    import server
    names = {t.name for t in asyncio.run(server.mcp.list_tools())}
    assert {"work_order_evidence", "save_order_finding", "get_shared_object", "stock_mismatches", "trace_serial"} <= names
    assert not [n for n in names if any(w in n for w in ("approve", "decide", "post", "delete", "update"))]
    assert server.investigate_root_cause("WO-2026-00101")["work_order"] == "WO-2026-00101"
    assert "no work order" in server.investigate_root_cause("WO-2026-00199")["error"]
    assert json.dumps(server.shared_objects())
