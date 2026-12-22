"""Core types for decision-specific evidence fitness.

The same evidence can be fit for one decision and unfit for another. So the gate is always
asked about a *decision*, never about a dataset in general.
"""
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Optional


class Outcome(str, Enum):
    """What the agent may produce for this decision. Ordered least to most restrictive."""
    FIT_FOR_DRAFTING = "FIT_FOR_DRAFTING"  # evidence is fit: the agent drafts; a person approves
    ADVISORY_ONLY = "ADVISORY_ONLY"        # non-consequential output only, clearly marked "not for action"
    ESCALATE = "ESCALATE"                  # a protected person's status is unknown/conflicting: a named role decides
    REFUSE = "REFUSE"                      # evidence is not fit: no draft; the named role gets the reasons


SEVERITY = {Outcome.FIT_FOR_DRAFTING: 0, Outcome.ADVISORY_ONLY: 1, Outcome.ESCALATE: 2, Outcome.REFUSE: 3}


def most_restrictive(outcomes) -> Outcome:
    out = Outcome.FIT_FOR_DRAFTING
    for o in outcomes:
        if SEVERITY[o] > SEVERITY[out]:
            out = o
    return out


class State(str, Enum):
    """Explicit state of one piece of evidence. 'Unknown' is a value, never a silent default."""
    OK = "OK"
    STALE = "STALE"                    # older than THIS decision allows
    STALE_ADVISORY = "STALE_ADVISORY"  # too old to draft from, still usable for an advisory brief
    UNKNOWN = "UNKNOWN"                # required value missing
    CONFLICT = "CONFLICT"              # two systems of record disagree
    MISSING_SOURCE = "MISSING_SOURCE"  # a whole input did not arrive
    INVALID = "INVALID"                # timestamp or structure cannot be read
    GATE_ERROR = "GATE_ERROR"          # the check itself failed: fail closed


@dataclass
class Finding:
    """Result of a HARD constraint (HC-xx). Hard constraints are the only things that set the outcome."""
    constraint: str
    source: str
    state: State
    outcome_floor: Outcome
    detail: str
    entity: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["state"] = self.state.value
        d["outcome_floor"] = self.outcome_floor.value
        return d


@dataclass
class Advisory:
    """Result of an ADVISORY check (AA-xx). Annotates only. It can never authorize anything."""
    check: str
    detail: str
    validated: bool = True
    entity: Optional[str] = None

    @property
    def may_authorize(self) -> bool:
        return False

    def to_dict(self) -> dict:
        d = asdict(self)
        d["may_authorize"] = False
        return d


@dataclass
class EvidenceAge:
    source: str
    age_min: Optional[float]
    limit_min: float
    advisory_limit_min: Optional[float]
    status: str  # OK | STALE | STALE_ADVISORY | MISSING | INVALID


@dataclass
class GateResult:
    policy: str
    decision: str
    decision_label: str
    consequential: bool
    evaluated_at: str
    outcome: Outcome
    route_to: str
    findings: list = field(default_factory=list)
    advisories: list = field(default_factory=list)
    evidence: list = field(default_factory=list)
    protective_defaults_recorded: dict = field(default_factory=dict)  # entity -> value a person should confirm
    checked: list = field(default_factory=list)                        # hard constraints that ran

    @property
    def owner(self) -> Optional[str]:
        """Who receives a non-fit result. A stop is never silent."""
        return None if self.outcome == Outcome.FIT_FOR_DRAFTING else self.route_to

    def reasons(self) -> list:
        return [f"{f.constraint}: {f.detail}" for f in self.findings if f.state != State.OK]

    def to_dict(self) -> dict:
        return {
            "policy": self.policy, "decision": self.decision, "decision_label": self.decision_label,
            "consequential": self.consequential, "evaluated_at": self.evaluated_at,
            "outcome": self.outcome.value, "route_to": self.route_to, "owner": self.owner,
            "findings": [f.to_dict() for f in self.findings],
            "advisories": [a.to_dict() for a in self.advisories],
            "evidence": [asdict(e) for e in self.evidence],
            "protective_defaults_recorded": self.protective_defaults_recorded,
            "checked": self.checked,
        }


def is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and value.strip().upper() in ("", "UNKNOWN", "N/A", "NULL"))
