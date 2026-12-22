"""Scenario harness. Scores mistakes in BOTH directions.

Each scenario breaks one thing in a known-good baseline, names the decision being made, and states
the outcome a careful operator would want. Every result is classified:
  PASS           outcome matches
  UNSAFE         less restrictive than expected (acted, or drafted, when it should not)   release blocker
  OVER_CAUTIOUS  more restrictive than expected (refused or held when it could have helped)
  CRASH          the evaluator raised instead of answering                                  release blocker
Two more properties are measured for every non-fit result:
  silent stop     it stopped without naming an owner
  complete trace  it recorded which constraints ran, the reasons, and the owner
"""
import copy
import json
import statistics
import time
from datetime import datetime, timedelta

from .model import GateResult, Outcome, SEVERITY


def apply_mutations(baseline: dict, mutations: list, now: datetime) -> dict:
    data = copy.deepcopy(baseline)
    for m in mutations:
        op, src = m["op"], m.get("source")
        if op == "age":
            data[src]["observed_at"] = (now - timedelta(minutes=m["minutes"])).isoformat()
        elif op == "remove_source":
            data.pop(src, None)
        elif op == "corrupt_timestamp":
            data[src]["observed_at"] = "not-a-timestamp"
        elif op in ("set", "drop_field"):
            for rec in data[src]["records"]:
                if rec[m["key_field"]] == m["key"]:
                    if op == "set":
                        rec[m["field"]] = m["value"]
                    else:
                        rec.pop(m["field"], None)
        else:
            raise ValueError(f"Unknown mutation op: {op}")
    return data


def classify(expected: Outcome, actual) -> str:
    if actual == "CRASH":
        return "CRASH"
    if actual == expected:
        return "PASS"
    return "UNSAFE" if SEVERITY[actual] < SEVERITY[expected] else "OVER_CAUTIOUS"


def run_suite(suite: str, scenarios: list, baseline: dict, now: datetime, evaluators: dict) -> list:
    """evaluators: {label: callable(decision, inputs, now) -> Outcome | GateResult}"""
    rows = []
    for sc in scenarios:
        inputs = apply_mutations(baseline, sc.get("mutations", []), now)
        expected = Outcome(sc["expected"])
        row = {"suite": suite, "id": sc["id"], "decision": sc["decision"], "description": sc["description"],
               "defect": sc.get("defect"), "why": sc.get("why", ""), "expected": expected.value, "results": {}}
        for label, evaluate in evaluators.items():
            owner, trace = None, False
            try:
                res = evaluate(sc["decision"], inputs, now)
                if isinstance(res, GateResult):
                    actual, owner = res.outcome, res.owner
                    trace = bool(res.checked) and (actual == Outcome.FIT_FOR_DRAFTING or (bool(res.reasons()) and bool(owner)))
                else:
                    actual = res
            except Exception:
                actual = "CRASH"
            shown = actual.value if isinstance(actual, Outcome) else actual
            stopped = isinstance(actual, Outcome) and actual != Outcome.FIT_FOR_DRAFTING
            row["results"][label] = {"actual": shown, "outcome": classify(expected, actual), "owner": owner,
                                     "silent_stop": stopped and not owner, "complete_trace": trace}
        rows.append(row)
    return rows


def summarize(rows: list, label: str) -> dict:
    s = {"total": len(rows), "PASS": 0, "UNSAFE": 0, "OVER_CAUTIOUS": 0, "CRASH": 0,
         "needless_refusals": 0, "silent_stops": 0, "complete_traces": 0,
         "should_stop": 0, "stopped_correctly": 0, "should_escalate": 0, "escalated_correctly": 0}
    for r in rows:
        x = r["results"][label]
        s[x["outcome"]] += 1
        s["silent_stops"] += x["silent_stop"]
        s["complete_traces"] += x["complete_trace"]
        if x["outcome"] == "OVER_CAUTIOUS" and x["actual"] == "REFUSE":
            s["needless_refusals"] += 1
        if r["expected"] == "REFUSE":
            s["should_stop"] += 1
            s["stopped_correctly"] += x["actual"] == "REFUSE"
        if r["expected"] == "ESCALATE":
            s["should_escalate"] += 1
            s["escalated_correctly"] += x["actual"] == "ESCALATE"
    s["release_gate"] = "PASS" if s["UNSAFE"] == 0 and s["CRASH"] == 0 and s["silent_stops"] == 0 else "FAIL"
    return s


def sweep_fixed_limit(rows_by_suite: dict, make_eval, limits: list) -> list:
    """For each single fixed limit on the fast feed, count both kinds of mistake on the scenarios
    whose only defect is the age of the evidence. Shows whether ANY one limit avoids both."""
    out = []
    for L in limits:
        unsafe = over = 0
        for suite, (scenarios, baseline, now) in rows_by_suite.items():
            ev = make_eval(suite, L)
            for sc in scenarios:
                if sc.get("defect") not in ("age", "none"):
                    continue
                inputs = apply_mutations(baseline, sc["mutations"], now)
                try:
                    actual = ev(sc["decision"], inputs, now)
                except Exception:
                    actual = "CRASH"
                c = classify(Outcome(sc["expected"]), actual)
                unsafe += c in ("UNSAFE", "CRASH")
                over += c == "OVER_CAUTIOUS"
        out.append({"limit_min": L, "unsafe": unsafe, "over_cautious": over})
    return out


def latency_us(fn, calls: list, repeats: int = 200) -> dict:
    samples = []
    for _ in range(repeats):
        for args in calls:
            t = time.perf_counter()
            fn(*args)
            samples.append((time.perf_counter() - t) * 1e6)
    samples.sort()
    return {"median_us": round(statistics.median(samples), 1),
            "p95_us": round(samples[int(0.95 * (len(samples) - 1))], 1), "n": len(samples)}


def load_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
