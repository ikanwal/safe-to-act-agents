"""The fitness gate. Asked about ONE decision at a time. Runs before the agent. Fails closed."""
from datetime import datetime
from typing import Callable, Optional

from . import advisories as aa
from . import constraints as hc
from .model import Finding, GateResult, Outcome, State, most_restrictive


def validate_policy(policy: dict) -> None:
    """A policy that could produce a silent stop, or let stale data authorize action, is rejected."""
    for name, d in policy["decisions"].items():
        for k in ("label", "consequential", "route_to", "evidence"):
            if k not in d:
                raise ValueError(f"decision '{name}' is missing '{k}'")
        if not str(d["route_to"]).strip():
            raise ValueError(f"decision '{name}' has no named owner (route_to); a stop must never be silent")
        if not d["evidence"]:
            raise ValueError(f"decision '{name}' lists no evidence")
        for src, spec in d["evidence"].items():
            if src not in policy["sources"]:
                raise ValueError(f"decision '{name}' uses unknown source '{src}'")
            if d["consequential"] and "advisory_max_age_min" in spec:
                raise ValueError(f"decision '{name}' is consequential; it may not have an advisory age window")
    if any(d.get("protected_check") for d in policy["decisions"].values()):
        if not policy.get("protected", {}).get("route_to"):
            raise ValueError("protected check needs a named owner (protected.route_to)")


class FitnessGate:
    def __init__(self, policy: dict, decide: Optional[Callable[[dict], str]] = None):
        """decide: the decision rule people use. Used ONLY by advisory AA-01 for non-consequential
        briefs. It never sets an outcome."""
        validate_policy(policy)
        self.policy = policy
        self.decide = decide

    def evaluate(self, decision: str, inputs: dict, now: datetime) -> GateResult:
        if decision not in self.policy["decisions"]:
            raise KeyError(f"unknown decision '{decision}'")
        d = self.policy["decisions"][decision]
        findings, advisories, ages, recorded, known_counts, checked = [], [], [], {}, {}, []

        def run(cid, fn):
            checked.append(cid)
            try:
                return fn()
            except Exception as exc:  # fail closed: a constraint that cannot run is a REFUSE
                findings.append(Finding(cid, "*", State.GATE_ERROR, Outcome.REFUSE,
                                        f"{cid} could not run ({type(exc).__name__}: {exc}); failing closed."))
                return None

        r = run("HC-01", lambda: hc.hc01_presence(d, inputs));                   findings.extend(r or [])
        r = run("HC-02", lambda: hc.hc02_integrity(d, inputs, now));             findings.extend(r or [])
        r = run("HC-03", lambda: hc.hc03_completeness(self.policy, d, inputs));  findings.extend(r or [])
        r = run("HC-04", lambda: hc.hc04_freshness(d, inputs, now))
        if r:
            findings.extend(r[0]); ages = r[1]
        if d.get("protected_check"):
            r = run("HC-05", lambda: hc.hc05_protected(self.policy, inputs))
            if r:
                findings.extend(r[0]); recorded, known_counts = r[1], r[2]

        outcome = most_restrictive(f.outcome_floor for f in findings)  # advisories never enter here

        # Advisories: annotation only. A failing advisory is dropped, never escalated into an outcome.
        try:
            advisories += aa.aa02_headroom(ages)
            if d.get("protected_check"):
                advisories += aa.aa03_single_source(self.policy, known_counts)
            if not d["consequential"] and outcome == Outcome.ADVISORY_ONLY:
                advisories += aa.aa01_decision_stability(self.policy, d, inputs, ages, self.decide)
        except PermissionError:
            raise
        except Exception:
            pass

        route = d["route_to"]
        if outcome == Outcome.ESCALATE:
            route = self.policy["protected"]["route_to"]
        return GateResult(self.policy["name"], decision, d["label"], d["consequential"], now.isoformat(),
                          outcome, route, findings, advisories, ages, recorded, checked)
