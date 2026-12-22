"""Wrap an agent tool so it can only do what the gate's outcome allows. Enforced in the tool layer, not the prompt."""
import functools
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional

from .audit import AuditLog
from .label import fitness_label
from .model import GateResult, Outcome

ADVISORY_BANNER = "ADVISORY ONLY - NOT FOR ACTION. Evidence is too old to draft a decision from."


@dataclass
class AgentOutcome:
    agent: str
    status: str   # drafted | advisory_brief | drafted_pending_owner | refused_to_owner
    draft: Any
    gate: GateResult

    @property
    def owner(self) -> Optional[str]:
        return self.gate.owner

    @property
    def label(self) -> str:
        return fitness_label(self.gate)


def guarded(gate, agent: str, decision: str, audit: Optional[AuditLog] = None):
    """REFUSE           -> no draft; the reasons go to the decision's named owner.
       ESCALATE         -> the agent drafts, but the escalated people are listed as pending and the
                           draft cannot be approved until the protected-status owner decides.
       ADVISORY_ONLY    -> the agent produces a brief stamped 'not for action'.
       FIT_FOR_DRAFTING -> the agent drafts; a named person still approves."""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(inputs: dict, now: datetime) -> AgentOutcome:
            result = gate.evaluate(decision, inputs, now)
            if result.outcome == Outcome.REFUSE:
                out = AgentOutcome(agent, "refused_to_owner", None, result)
            elif result.outcome == Outcome.ESCALATE:
                out = AgentOutcome(agent, "drafted_pending_owner", fn(inputs, result), result)
            elif result.outcome == Outcome.ADVISORY_ONLY:
                out = AgentOutcome(agent, "advisory_brief", {"banner": ADVISORY_BANNER, "brief": fn(inputs, result)}, result)
            else:
                out = AgentOutcome(agent, "drafted", fn(inputs, result), result)
            if audit:
                audit.record(agent=agent, decision=decision, status=out.status, owner=out.owner, gate=result.to_dict())
            return out
        return wrapper
    return deco
