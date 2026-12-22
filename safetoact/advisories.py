"""Advisory checks AA-01..AA-03. They annotate a result for the reviewer. They can NEVER authorize:
every Advisory has may_authorize == False, and the gate ignores advisories when setting the outcome.

AA-01 Decision stability (UNVALIDATED)  could stale data plausibly change the call? Non-consequential only.
AA-02 Age headroom                      evidence is fit now but will expire soon
AA-03 Single-source protected status    a protected status is confirmed by only one system of record
"""
import itertools
from typing import Callable

from .constraints import _fmt
from .model import Advisory, is_blank

HEADROOM_SHARE = 0.75


def aa01_decision_stability(policy: dict, decision: dict, inputs: dict, ages: list, decide: Callable) -> list:
    """Drift-envelope probe kept ONLY as an unvalidated annotation for non-consequential briefs.
    It was removed as an authorizer: a drift model is a judgment call, and stale mandatory
    evidence must never authorize consequential output."""
    if decision["consequential"]:
        raise PermissionError("AA-01 decision stability may not be evaluated for a consequential decision; "
                              "stale evidence never authorizes consequential output.")
    out = []
    if decide is None:
        return out
    for ea in ages:
        if ea.status != "STALE_ADVISORY":
            continue
        drift = policy["sources"][ea.source].get("drift_per_min")
        if not drift:
            continue
        key = policy["sources"][ea.source]["key"]
        could_change = []
        for rec in inputs[ea.source]["records"]:
            fields = [f for f in drift if not is_blank(rec.get(f))]
            base = decide(rec)
            for signs in itertools.product((-1, 1), repeat=len(fields)):
                probe = dict(rec)
                for f, s in zip(fields, signs):
                    probe[f] = float(rec[f]) + s * drift[f] * ea.age_min
                if decide(probe) != base:
                    could_change.append(rec.get(key))
                    break
        if could_change:
            out.append(Advisory("AA-01", f"In {_fmt(ea.age_min)}, '{ea.source}' could plausibly have changed the call for "
                                         f"{_short(could_change)} (unvalidated drift model).", validated=False))
        else:
            out.append(Advisory("AA-01", f"No plausible drift in {_fmt(ea.age_min)} changes any call from '{ea.source}' "
                                         f"(unvalidated drift model; annotation only).", validated=False))
    return out


def aa02_headroom(ages: list) -> list:
    out = []
    for ea in ages:
        if ea.status == "OK" and ea.age_min is not None and ea.age_min > HEADROOM_SHARE * ea.limit_min:
            out.append(Advisory("AA-02", f"'{ea.source}' is fit now but expires for this decision in "
                                         f"{_fmt(ea.limit_min - ea.age_min)}."))
    return out


def aa03_single_source(policy: dict, known_counts: dict) -> list:
    spec = policy["protected"]
    out = []
    for entity, (known, total) in sorted(known_counts.items()):
        if known == 1 and total > 1:
            out.append(Advisory("AA-03", f"{entity}: {spec['field']} is confirmed by only one system of record.",
                                entity=entity))
    return out


def _short(items: list, n: int = 3) -> str:
    items = [str(i) for i in items]
    return ", ".join(items) if len(items) <= n else f"{', '.join(items[:n])} and {len(items) - n} more"
