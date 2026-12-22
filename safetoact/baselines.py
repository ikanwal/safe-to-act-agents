"""Common approaches Safe-to-Act is measured against (see docs/EVIDENCE.md).

Both return only FIT_FOR_DRAFTING or REFUSE and name no owner, which is how they are usually built."""
from datetime import datetime

from .model import Outcome


def approval_only(policy: dict):
    """Human-in-the-loop only: the agent always drafts; a person reviews afterwards."""
    def evaluate(decision: str, inputs: dict, now: datetime) -> Outcome:
        return Outcome.FIT_FOR_DRAFTING
    return evaluate


def fixed_freshness(policy: dict, limits: dict = None):
    """The usual freshness rule: one age limit per feed, the same for every decision.
    Refuses if a feed the decision uses is missing or older than its fixed limit.
    limits: {source: minutes}; defaults to policy['fixed_freshness_baseline']."""
    limits = limits or policy["fixed_freshness_baseline"]
    def evaluate(decision: str, inputs: dict, now: datetime) -> Outcome:
        for name in policy["decisions"][decision]["evidence"]:
            if name not in inputs or inputs[name] is None:
                return Outcome.REFUSE
            age = (now - datetime.fromisoformat(inputs[name]["observed_at"])).total_seconds() / 60
            if age > limits[name]:
                return Outcome.REFUSE
        return Outcome.FIT_FOR_DRAFTING
    return evaluate
