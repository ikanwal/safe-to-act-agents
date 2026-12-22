"""Fresh enough for what? The same evidence, three decisions, three answers.

    python run_demo.py
"""
from pathlib import Path

from safetoact import AuditLog, FitnessGate, guarded
from safetoact.harness import apply_mutations
from examples.psps import domain as psps

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "out" / "audit.jsonl"


def banner(text):
    print("\n" + "=" * 76 + f"\n{text}\n" + "=" * 76)


def main():
    if LOG.exists():
        LOG.unlink()
    audit = AuditLog(LOG)
    gate = FitnessGate(psps.policy(), psps.decide)
    risk = guarded(gate, "Risk Picture", "deenergize_recommendation", audit)(psps.risk_picture)
    notify = guarded(gate, "Customer Notification", "customer_notification", audit)(psps.customer_notification)
    brief = guarded(gate, "Situation Brief", "situation_brief", audit)(psps.situation_brief)
    now, base = psps.REF_NOW, psps.baseline()

    banner("1) The weather feed is 45 minutes old. Is that fresh enough?\n   It depends on the decision.")
    stale45 = apply_mutations(base, [{"op": "age", "source": "weather_live", "minutes": 45}], now)
    for agent in (risk, notify, brief):
        out = agent(stale45, now)
        print(f"\n{out.agent}: {out.status}")
        print(out.label)

    banner("2) The weather feed is 2 hours old. Refusing everything would leave the room blind.")
    stale120 = apply_mutations(base, [{"op": "age", "source": "weather_live", "minutes": 120}], now)
    out = brief(stale120, now)
    print(f"\n{out.agent}: {out.status}")
    print(f"  {out.draft['banner']}")
    print(f"  {out.draft['brief']}")
    print(out.label)
    out = notify(stale120, now)
    print(f"\n{out.agent}: {out.status} -> {out.owner}")

    banner("3) Two systems disagree about one customer's medical-baseline status.\n   Nobody is guessed; everyone else's warning keeps moving.")
    conflict = apply_mutations(base, [{"op": "set", "source": "mbl_program", "key_field": "premise_id",
                                       "key": "P-1006", "field": "medical_baseline", "value": True}], now)
    out = notify(conflict, now)
    print(f"\n{out.agent}: {out.status} -> {out.owner}")
    for c in out.draft["medical_baseline_call_list"]:
        print(f"  call    {c['name']:<14} backup {c['backup_hours']} h")
    for c in out.draft["pending_owner_decision"]:
        print(f"  PENDING {c['name']:<14} owner decides medical-baseline status first")
    print(out.label)

    print(f"\nAudit trail: {LOG.relative_to(ROOT)} ({len(audit.read())} events). All data is fictional.")


if __name__ == "__main__":
    main()
