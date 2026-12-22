"""Evidence Fitness Label v0.1: a short card that travels with every agent output.

It answers four questions a reviewer should not have to dig for:
  what decision is this for, how old is the evidence against THIS decision's limit,
  what is the agent allowed to do, and who owns it if the answer is not 'fit'.
"""
from .constraints import _fmt
from .model import GateResult, Outcome

HARD = ["HC-01", "HC-02", "HC-03", "HC-04", "HC-05"]
NAMES = {"HC-01": "presence", "HC-02": "integrity", "HC-03": "completeness", "HC-04": "freshness", "HC-05": "protected"}
SAYS = {
    Outcome.FIT_FOR_DRAFTING: "Agent may draft. A named person approves.",
    Outcome.ADVISORY_ONLY: "Advisory brief only, marked not for action.",
    Outcome.ESCALATE: "Draft for everyone else; held people wait for the owner.",
    Outcome.REFUSE: "No draft. Reasons sent to the owner.",
}


def label_dict(r: GateResult) -> dict:
    failed = {f.constraint for f in r.findings}
    return {
        "label_version": "0.1",
        "decision": r.decision_label,
        "consequential": r.consequential,
        "outcome": r.outcome.value,
        "allowed": SAYS[r.outcome],
        "owner": r.owner,
        "evidence": [{"source": e.source, "age": _fmt(e.age_min) if e.age_min is not None else e.status.lower(),
                      "limit_for_this_decision": _fmt(e.limit_min), "status": e.status} for e in r.evidence],
        "hard_constraints": {c: ("not applicable" if c not in r.checked else ("FAIL" if c in failed else "pass"))
                             for c in HARD},
        "reasons": r.reasons(),
        "advisories": [f"{a.check}{'' if a.validated else ' (unvalidated)'}: {a.detail}" for a in r.advisories],
        "protective_defaults_recorded_not_applied": r.protective_defaults_recorded,
    }


def fitness_label(r: GateResult) -> str:
    d = label_dict(r)
    w = 76
    lines = ["+" + "-" * (w - 2) + "+",
             _row("EVIDENCE FITNESS LABEL v0.1", w),
             "+" + "-" * (w - 2) + "+",
             _row(f"Decision : {d['decision']} ({'consequential' if d['consequential'] else 'informational'})", w),
             _row(f"Outcome  : {d['outcome']}", w),
             _row(f"Allowed  : {d['allowed']}", w),
             _row(f"Owner    : {d['owner'] or '- (fit; approver signs as usual)'}", w),
             _row("Evidence (age / limit for THIS decision):", w)]
    for e in d["evidence"]:
        mark = {"OK": "ok", "STALE_ADVISORY": "advisory only", "STALE": "TOO OLD"}.get(e["status"], e["status"])
        lines.append(_row(f"  {e['source']:<16} {e['age']:>9} / {e['limit_for_this_decision']:<8} {mark}", w))
    hc = "  ".join(f"{c} {v if v != 'not applicable' else 'n/a'}" for c, v in d["hard_constraints"].items())
    lines.append(_row(f"Hard checks: {hc}", w))
    for reason in d["reasons"]:
        for chunk in _wrap("  - " + reason, w - 4):
            lines.append(_row(chunk, w))
    if d["advisories"]:
        lines.append(_row("Notes (cannot authorize anything):", w))
        for a in d["advisories"]:
            for chunk in _wrap("  * " + a, w - 4):
                lines.append(_row(chunk, w))
    if d["protective_defaults_recorded_not_applied"]:
        rec = ", ".join(f"{k}={v}" for k, v in d["protective_defaults_recorded_not_applied"].items())
        lines.append(_row(f"Protective default recorded, not applied: {rec}", w))
    lines.append("+" + "-" * (w - 2) + "+")
    return "\n".join(lines)


def _row(text: str, w: int) -> str:
    return "| " + text[: w - 4].ljust(w - 4) + " |"


def _wrap(text: str, width: int) -> list:
    words, out, cur = text.split(), [], ""
    indent = "    "
    for word in words:
        if len(cur) + len(word) + 1 > width:
            out.append(cur)
            cur = indent + word
        else:
            cur = f"{cur} {word}" if cur else word
    if cur:
        out.append(cur)
    return out
