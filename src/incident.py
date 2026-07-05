"""Incident model and state machine (pure logic, no I/O)."""
from dataclasses import dataclass, field

PATTERNS = ("EXECUTION_DELAY", "CONNECTIVITY_OUTAGE")

_ALLOWED = {
    "DETECTED": {"DIAGNOSING"},
    "DIAGNOSING": {"ACTING", "AWAITING_APPROVAL", "ESCALATED"},
    "ACTING": {"AWAITING_APPROVAL", "RESOLVED"},
    "AWAITING_APPROVAL": {"ACTING", "DIAGNOSING", "ESCALATED", "RESOLVED"},
    "ESCALATED": {"RESOLVED"},
    "RESOLVED": set(),
}


class InvalidTransition(RuntimeError):
    pass


@dataclass
class Incident:
    incident_id: str
    pattern: str
    detected_at: float
    signal: dict
    status: str = "DETECTED"
    rca_summary: str = ""
    actions: list = field(default_factory=list)

    def advance(self, new_state: str):
        if new_state not in _ALLOWED.get(self.status, set()):
            raise InvalidTransition(f"{self.status} -> {new_state} is not allowed")
        self.status = new_state

    def to_dict(self) -> dict:
        return {
            "incident_id": self.incident_id,
            "pattern": self.pattern,
            "detected_at": self.detected_at,
            "signal": self.signal,
            "status": self.status,
            "rca_summary": self.rca_summary,
            "actions": self.actions,
        }
