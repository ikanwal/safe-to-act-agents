"""Safe-to-Act Agents: decision-specific evidence fitness and governed abstention.

The gate answers one question before an agent drafts anything:
"Is this evidence fit for THIS decision, right now? If not, who owns it?"
"""
from .model import Outcome, State, Finding, Advisory, GateResult
from .gate import FitnessGate, validate_policy
from .guard import guarded, AgentOutcome
from .audit import AuditLog
from .label import fitness_label, label_dict

__all__ = ["Outcome", "State", "Finding", "Advisory", "GateResult", "FitnessGate", "validate_policy",
           "guarded", "AgentOutcome", "AuditLog", "fitness_label", "label_dict"]
__version__ = "1.0.0"
