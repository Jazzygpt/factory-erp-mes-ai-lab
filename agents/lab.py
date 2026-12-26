"""The one place that talks to the MES database and ERPNext. Everything else asks this file.

Reading: PostgreSQL refuses any change on these connections, and ERPNext is only called with GET.
Saving:  one function, save_finding(). It signs in as a role that can add a suggestion and do nothing else.
"""
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATABASE = "automotive-assembly-lab-postgres-1"
OBJECTS = json.loads((ROOT / "model" / "objects.json").read_text(encoding="utf-8"))
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _./-]{0,99}")


class LabError(RuntimeError):
    """A message that is safe to show: it never holds a password or key."""


def check_id(value):
    """IDs go into SQL and web addresses, so anything unusual is refused."""
    value = str(value).strip()
    if not SAFE_ID.fullmatch(value):
        raise LabError("That is not a valid ID")
    return value


def _psql(sql, read_only):
    options = "-c default_transaction_read_only=on" if read_only else ""
    psql = ["-tA", "-q", "-v", "ON_ERROR_STOP=1", "-f", "-"]
    url, env = os.getenv("MES_DATABASE_URL"), None
    if url:                                     # tests, or a lab without Docker
        command, env = ["psql", url, *psql], {**os.environ, "PGOPTIONS": options}
    else:
        command = ["docker", "exec", "-i", "-e", f"PGOPTIONS={options}", DATABASE,
                   "psql", "-U", "factory", "-d", "manufacturing", *psql]
    try:
        result = subprocess.run(command, input=sql, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    except (OSError, subprocess.TimeoutExpired):
        raise LabError("The MES database could not be reached") from None
    if result.returncode:
        raise LabError("The MES database refused: " + result.stderr.strip()[:300])
    return result.stdout


def read_mes(sql):
    return json.loads(_psql(f"SELECT coalesce(json_agg(one_row), '[]') FROM ({sql}) one_row;", read_only=True))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):          # never send the key to another address
        return None


def read_erp(doctype, fields, filters):
    from dotenv import load_dotenv
    load_dotenv(ROOT / "mcp-server" / ".env", override=False)
    key, secret = os.getenv("ERPNEXT_API_KEY"), os.getenv("ERPNEXT_API_SECRET")
    if not key or not secret:
        raise LabError("no ERPNext key is set for the MCP server")
    base = os.getenv("ERPNEXT_URL", "http://localhost:8080").rstrip("/")
    query = urllib.parse.urlencode({"fields": json.dumps(fields), "filters": json.dumps(filters),
                                    "limit_page_length": 0, "order_by": "creation asc"})
    request = urllib.request.Request(f"{base}/api/resource/{urllib.parse.quote(doctype)}?{query}",
                                     headers={"Authorization": f"token {key}:{secret}", "Accept": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request, timeout=30) as response:
            return json.load(response)["data"]
    except urllib.error.HTTPError as error:
        raise LabError(f"ERPNext refused to show {doctype} ({error.code})") from None
    except (OSError, ValueError, KeyError):
        raise LabError("ERPNext could not be reached") from None


# ---- The shared list of objects ---------------------------------------------------------------------
def shared_ready():
    return read_mes("SELECT to_regclass('shared.link') IS NOT NULL AS ready")[0]["ready"]


def list_objects(object_type, limit=50):
    if object_type not in OBJECTS["objects"]:
        raise LabError("Unknown object. Choose one of: " + ", ".join(OBJECTS["objects"]))
    hidden = " - 'evidence'" if object_type == "investigation" else ""
    return [r["o"] for r in read_mes(f"SELECT to_jsonb(v){hidden} AS o FROM shared.{object_type} v ORDER BY id DESC LIMIT {int(limit)}")]


def get_object(object_type, object_id):
    """One object, and everything it links to in both directions."""
    if object_type not in OBJECTS["objects"]:
        raise LabError("Unknown object. Choose one of: " + ", ".join(OBJECTS["objects"]))
    object_id = check_id(object_id)
    found = read_mes(f"SELECT to_jsonb(v) AS o FROM shared.{object_type} v WHERE id = '{object_id}'")
    if not found:
        raise LabError(f"There is no {object_type} {object_id}")
    side = "ORDER BY link, id LIMIT 200"
    return {
        "type": object_type, "id": object_id, "record": found[0]["o"], "about_this_type": OBJECTS["objects"][object_type],
        "links_to": read_mes(f"SELECT link, to_type AS type, to_id AS id FROM shared.link "
                             f"WHERE from_type = '{object_type}' AND from_id = '{object_id}' {side}"),
        "linked_from": read_mes(f"SELECT link, from_type AS type, from_id AS id FROM shared.link "
                                f"WHERE to_type = '{object_type}' AND to_id = '{object_id}' {side}"),
    }


def save_finding(about_type, about_id, cause, reasoning, evidence, action):
    """Add one investigation and one waiting proposal. The database role used here cannot approve anything."""
    body = json.dumps({"about_type": about_type, "about_id": str(about_id), "suggested_cause": cause,
                       "reasoning": reasoning, "evidence": evidence, "action": action}, ensure_ascii=False)
    # Sent as hex, so no text from ERP or from the AI can ever be read as SQL.
    return json.loads(_psql("SET ROLE shared_ai;\nSELECT shared.save_finding(convert_from(decode('"
                            f"{body.encode().hex()}', 'hex'), 'UTF8')::jsonb);", read_only=False))


# ---- Checks used on every AI suggestion -------------------------------------------------------------
def invented(text, evidence):
    """IDs and figures in the text that are not in the evidence.

    It cannot see a real figure used in the wrong place, or a number written as a word. A person still has to read it.
    """
    known = json.dumps(evidence, ensure_ascii=False).upper()
    known = re.sub(r"(?<=\d)T(?=\d\d:)", " ", known)            # 2026-12-01T06:10 also holds the time 06:10
    ids = set(re.findall(r"\bR\d+C\d+\b|\b[A-Z]{2,}(?:-[A-Z0-9]+)*-\d{2,}(?:-\d+)*\b", text.upper()))
    bad = [i for i in ids if not re.search(rf"(?<![A-Z0-9-]){re.escape(i)}(?![A-Z0-9-])", known)]
    rest = text.upper()
    for i in sorted(ids, key=len, reverse=True):
        rest = rest.replace(i, " ")
    def figures(t):
        return {float(n.replace(",", "")) for n in re.findall(r"(?<![A-Z0-9_.])\d[\d,]*(?:\.\d+)?", t)}
    allowed = figures(known) | {abs(f) for f in figures(known)}
    return sorted(bad) + [f"{n:g}" for n in sorted(figures(rest) - allowed)]
