"""Central policy for local tool actions.

Tools must ask this module before doing work.  Keeping this independent from
Flask makes the policy straightforward to test and reuse from future tools.
"""

from dataclasses import dataclass
from enum import Enum


class SafetyTier(str, Enum):
    T0 = "T0"  # Read-only, within an approved scope.
    T1 = "T1"  # Low-risk and reversible.
    T2 = "T2"  # Sensitive; requires one explicit approval.
    T3 = "T3"  # Never allowed.


@dataclass(frozen=True)
class Decision:
    allowed: bool
    outcome: str
    reason: str


def check(tier, *, approved=False):
    """Return the policy decision without performing an action.

    An approval can only unlock one T2 action.  It never unlocks T3.
    """
    try:
        tier = SafetyTier(tier)
    except (TypeError, ValueError):
        return Decision(False, "denied", "unknown safety tier")
    if tier is SafetyTier.T3:
        return Decision(False, "blocked", "T3 actions are always blocked")
    if tier is SafetyTier.T2 and not approved:
        return Decision(False, "pending", "T2 action requires explicit approval")
    return Decision(True, "allowed", "approved" if tier is SafetyTier.T2 else "allowed by tier")


def authorize(tool, tier, arguments, *, approved=False, audit_log=None):
    """Decide and record an attempted tool action before it is executed."""
    decision = check(tier, approved=approved)
    if audit_log is not None:
        audit_log.write(tool=tool, arguments=arguments, outcome=decision.outcome)
    return decision
