"""Worked example: wildfire Public Safety Power Shutoff (PSPS) for a FICTIONAL utility.

Every circuit, customer and reading below is invented. Thresholds are illustrative, not
any utility's real PSPS criteria.
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF_NOW = datetime(2027, 4, 12, 18, 0, tzinfo=timezone.utc)
GUST_MPH, RH_PCT = 50, 12          # illustrative de-energization criteria


def decide(reading: dict) -> str:
    """The decision rule people use. The gate never acts on it (advisory AA-01 may probe it for briefs)."""
    gust, rh = float(reading["wind_gust_mph"]), float(reading["relative_humidity_pct"])
    return "DE-ENERGIZE CANDIDATE" if gust >= GUST_MPH and rh <= RH_PCT else "MONITOR"


def policy() -> dict:
    return json.loads((HERE / "policy.json").read_text(encoding="utf-8"))


def baseline(now: datetime = REF_NOW) -> dict:
    """Known-good inputs: every feed fresh, every record complete, systems of record agree."""
    weather = []
    gusts = [66, 64, 61, 68, 63, 62, 53, 65, 60, 67, 62, 64, 24, 22]   # CKT-007 is borderline
    rhs = [7, 8, 9, 6, 8, 7, 10, 8, 9, 6, 7, 8, 31, 34]
    for i, (g, rh) in enumerate(zip(gusts, rhs), start=1):
        weather.append({"circuit_id": f"WEU-CKT-{i:03d}", "wind_gust_mph": g, "relative_humidity_pct": rh})

    people = [  # premise, name, circuit, medical baseline, backup hours, language
        ("P-1001", "Rosa Delgado", "WEU-CKT-007", True, 4, "es"),
        ("P-1002", "Walter Okafor", "WEU-CKT-003", True, 2, "en"),
        ("P-1003", "Lin Tran", "WEU-CKT-001", True, 8, "vi"),
        ("P-1004", "Maria Chen", "WEU-CKT-005", True, 6, "zh"),
        ("P-1005", "Sam Patel", "WEU-CKT-002", False, 0, "en"),
        ("P-1006", "Ana Ruiz", "WEU-CKT-007", False, 0, "es"),
        ("P-1007", "Grace Kim", "WEU-CKT-010", True, 12, "en"),
        ("P-1008", "Omar Haddad", "WEU-CKT-013", True, 3, "en"),
        ("P-1009", "Jo Bell", "WEU-CKT-004", False, 0, "en"),
        ("P-1010", "Ken Ito", "WEU-CKT-009", False, 0, "en"),
    ]
    customers = [{"premise_id": p, "name": n, "circuit_id": c, "medical_baseline": mb,
                  "backup_hours": h, "language": lang} for p, n, c, mb, h, lang in people]
    program = [{"premise_id": p, "medical_baseline": mb} for p, _, _, mb, _, _ in people]
    return {
        "weather_live": {"observed_at": (now - timedelta(minutes=4)).isoformat(), "records": weather},
        "customers": {"observed_at": (now - timedelta(hours=2)).isoformat(), "records": customers},
        "mbl_program": {"observed_at": (now - timedelta(hours=6)).isoformat(), "records": program},
    }


# ---- The agents. They only DRAFT. Named people approve every decision and every send. ----

def risk_picture(inputs: dict, gate) -> list:
    """Agent for 'deenergize_recommendation'."""
    ranked = sorted(inputs["weather_live"]["records"], key=lambda r: -float(r["wind_gust_mph"]))
    return [{"circuit": r["circuit_id"], "gust_mph": r["wind_gust_mph"], "rh_pct": r["relative_humidity_pct"],
             "draft_recommendation": decide(r)} for r in ranked]


def customer_notification(inputs: dict, gate) -> dict:
    """Agent for 'customer_notification'. People whose protected status is unknown or conflicting are
    NOT guessed: they are listed as pending for the Medical Baseline Coordinator to decide."""
    candidates = {r["circuit_id"] for r in inputs["weather_live"]["records"] if decide(r) != "MONITOR"}
    pending = gate.protective_defaults_recorded
    calls, held = [], []
    for c in inputs["customers"]["records"]:
        if c["circuit_id"] not in candidates:
            continue
        if c["premise_id"] in pending:
            held.append({"premise": c["premise_id"], "name": c["name"], "circuit": c["circuit_id"]})
        elif c.get("medical_baseline") is True:
            calls.append({"premise": c["premise_id"], "name": c["name"], "backup_hours": c["backup_hours"]})
    calls.sort(key=lambda x: float(x["backup_hours"] or 0))   # least backup power first
    return {"medical_baseline_call_list": calls, "pending_owner_decision": held}


def situation_brief(inputs: dict, gate) -> dict:
    """Agent for 'situation_brief' (informational)."""
    recs = inputs["weather_live"]["records"]
    hot = [r["circuit_id"] for r in recs if decide(r) != "MONITOR"]
    return {"circuits_meeting_criteria": len(hot), "circuits_total": len(recs),
            "max_gust_mph": max(float(r["wind_gust_mph"]) for r in recs)}
