"""Experimental routing policies. Scores are heuristics pending calibration."""
from dataclasses import dataclass


@dataclass(frozen=True)
class RoutingDecision:
    action: str
    reason: str


def route_query(*, valid: bool, ambiguous: bool, score: float, threshold: float = 0.8):
    if not 0 <= score <= 1 or not 0 <= threshold <= 1:
        raise ValueError("Scores and thresholds must be between zero and one")
    if ambiguous:
        return RoutingDecision("clarify", "Question requires clarification")
    if not valid:
        return RoutingDecision("escalate", "Candidate failed validation")
    if score < threshold:
        return RoutingDecision("escalate", "Score below threshold")
    return RoutingDecision("answer", "Candidate passed routing policy")
