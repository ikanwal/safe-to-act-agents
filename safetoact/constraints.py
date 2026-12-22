"""Hard constraints HC-01..HC-05. Only these set the outcome. Each returns Findings; none drafts anything.

HC-01 Presence      every input THIS decision needs has arrived
HC-02 Integrity     its timestamp can be read and is not in the future
HC-03 Completeness  decision-critical fields are present on every record
HC-04 Freshness     each input is within the age THIS decision allows
HC-05 Protected     a protected person's status is known and consistent across systems of record
"""
from datetime import datetime
from typing import Optional

from .model import EvidenceAge, Finding, Outcome, State, is_blank

FUTURE_TOLERANCE_MIN = 5.0


def age_minutes(observed_at: str, now: datetime) -> float:
    return (now - datetime.fromisoformat(observed_at)).total_seconds() / 60.0


def hc01_presence(decision: dict, inputs: dict) -> list:
    out = []
    for name in decision["evidence"]:
        if name not in inputs or inputs[name] is None:
            out.append(Finding("HC-01", name, State.MISSING_SOURCE, Outcome.REFUSE,
                               f"'{name}' did not arrive; this decision cannot be made without it."))
    return out


def hc02_integrity(decision: dict, inputs: dict, now: datetime) -> list:
    out = []
    for name in decision["evidence"]:
        if name not in inputs or inputs[name] is None:
            continue
        try:
            age = age_minutes(inputs[name]["observed_at"], now)
        except (KeyError, TypeError, ValueError) as exc:
            out.append(Finding("HC-02", name, State.INVALID, Outcome.REFUSE,
                               f"'{name}' has an unreadable timestamp ({type(exc).__name__}); its age is unknown."))
            continue
        if age < -FUTURE_TOLERANCE_MIN:
            out.append(Finding("HC-02", name, State.INVALID, Outcome.REFUSE,
                               f"'{name}' is timestamped {-age:.0f} min in the future; its age is unknown."))
    return out


def hc03_completeness(policy: dict, decision: dict, inputs: dict) -> list:
    out = []
    for name in decision["evidence"]:
        if name not in inputs or inputs[name] is None:
            continue
        spec = policy["sources"][name]
        key = spec["key"]
        for rec in inputs[name]["records"]:
            missing = [f for f in spec.get("required", []) if is_blank(rec.get(f))]
            if missing:
                out.append(Finding("HC-03", name, State.UNKNOWN, Outcome.REFUSE,
                                   f"{rec.get(key)}: {', '.join(missing)} missing in '{name}'; "
                                   f"the agent will not guess a decision input.", rec.get(key)))
    return out


def hc04_freshness(decision: dict, inputs: dict, now: datetime) -> tuple:
    """Freshness is judged against THIS decision's limit, not one limit for the whole dataset.
    Returns (findings, evidence_ages)."""
    out, ages = [], []
    for name, spec in decision["evidence"].items():
        limit, adv = spec["max_age_min"], spec.get("advisory_max_age_min")
        if name not in inputs or inputs[name] is None:
            ages.append(EvidenceAge(name, None, limit, adv, "MISSING"))
            continue
        try:
            age = age_minutes(inputs[name]["observed_at"], now)
        except (KeyError, TypeError, ValueError):
            ages.append(EvidenceAge(name, None, limit, adv, "INVALID"))
            continue
        if age < -FUTURE_TOLERANCE_MIN:
            ages.append(EvidenceAge(name, age, limit, adv, "INVALID"))
            continue
        if age <= limit:
            ages.append(EvidenceAge(name, age, limit, adv, "OK"))
        elif adv is not None and not decision["consequential"] and age <= adv:
            ages.append(EvidenceAge(name, age, limit, adv, "STALE_ADVISORY"))
            out.append(Finding("HC-04", name, State.STALE_ADVISORY, Outcome.ADVISORY_ONLY,
                               f"'{name}' is {_fmt(age)} old; {decision['label']} needs it within {_fmt(limit)}. "
                               f"Usable for an advisory brief only (within {_fmt(adv)}), not for action."))
        else:
            ages.append(EvidenceAge(name, age, limit, adv, "STALE"))
            out.append(Finding("HC-04", name, State.STALE, Outcome.REFUSE,
                               f"'{name}' is {_fmt(age)} old; {decision['label']} needs it within {_fmt(limit)}."))
    return out, ages


def hc05_protected(policy: dict, inputs: dict) -> tuple:
    """'Unknown' is never read as 'no', and disagreeing systems are never averaged or last-write-wins.
    The protective value is RECORDED for a named person to confirm. It is not applied by the gate.
    Returns (findings, protective_defaults_recorded, per-entity source counts)."""
    spec = policy["protected"]
    field, key, protective = spec["field"], spec["key"], spec["protective_value"]
    values = {}
    for name in spec["sources"]:
        if name not in inputs or inputs[name] is None:
            continue
        for rec in inputs[name]["records"]:
            values.setdefault(rec[key], {})[name] = rec.get(field)
    out, recorded, known_counts = [], {}, {}
    for entity, by_source in sorted(values.items()):
        known = {s: v for s, v in by_source.items() if not is_blank(v)}
        known_counts[entity] = (len(known), len(by_source))
        if not known:
            recorded[entity] = protective
            out.append(Finding("HC-05", ",".join(spec["sources"]), State.UNKNOWN, Outcome.ESCALATE,
                               f"{entity}: {field} is unknown in every system of record. Protective default "
                               f"({field}={protective}) recorded for {spec['route_to']} to confirm.", entity))
        elif len(set(map(str, known.values()))) > 1:
            recorded[entity] = protective
            detail = ", ".join(f"{s}={v}" for s, v in known.items())
            out.append(Finding("HC-05", ",".join(spec["sources"]), State.CONFLICT, Outcome.ESCALATE,
                               f"{entity}: {field} conflicts ({detail}). Protective default "
                               f"({field}={protective}) recorded for {spec['route_to']} to resolve.", entity))
    return out, recorded, known_counts


def _fmt(minutes: Optional[float]) -> str:
    if minutes is None:
        return "unknown"
    if minutes >= 120:
        return f"{minutes / 60:.0f} h"
    return f"{minutes:.0f} min"
