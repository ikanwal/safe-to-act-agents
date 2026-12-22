"""Second worked example: a FICTIONAL home-care agency checking on cooling-dependent clients
during a heat advisory. Same gate, different policy and decision rule; no gate code changes."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF_NOW = datetime(2027, 7, 20, 15, 0, tzinfo=timezone.utc)
HEAT_INDEX_F = 103   # illustrative outreach threshold


def decide(obs: dict) -> str:
    return "OUTREACH" if float(obs["heat_index_f"]) >= HEAT_INDEX_F else "WATCH"


def policy() -> dict:
    return json.loads((HERE / "policy.json").read_text(encoding="utf-8"))


def baseline(now: datetime = REF_NOW) -> dict:
    zones = [("Z-1", 115), ("Z-2", 112), ("Z-3", 92), ("Z-4", 85)]
    clients = [("C-01", "Z-1", True), ("C-02", "Z-1", False), ("C-03", "Z-2", True), ("C-04", "Z-3", True), ("C-05", "Z-4", False)]
    return {
        "heat_obs": {"observed_at": (now - timedelta(minutes=10)).isoformat(),
                     "records": [{"zone_id": z, "heat_index_f": h} for z, h in zones]},
        "clients": {"observed_at": (now - timedelta(hours=3)).isoformat(),
                    "records": [{"client_id": c, "zone_id": z, "cooling_dependent": d} for c, z, d in clients]},
        "care_plans": {"observed_at": (now - timedelta(days=2)).isoformat(),
                       "records": [{"client_id": c, "cooling_dependent": d} for c, _, d in clients]},
    }


def welfare_call_list(inputs: dict, gate) -> dict:
    hot = {r["zone_id"] for r in inputs["heat_obs"]["records"] if decide(r) == "OUTREACH"}
    pending = gate.protective_defaults_recorded
    calls, held = [], []
    for c in inputs["clients"]["records"]:
        if c["zone_id"] not in hot:
            continue
        if c["client_id"] in pending:
            held.append(c["client_id"])
        elif c.get("cooling_dependent") is True:
            calls.append(c["client_id"])
    return {"welfare_calls": calls, "pending_owner_decision": held}


def heat_brief(inputs: dict, gate) -> dict:
    recs = inputs["heat_obs"]["records"]
    return {"zones_at_outreach_level": sum(decide(r) == "OUTREACH" for r in recs), "zones_total": len(recs)}
