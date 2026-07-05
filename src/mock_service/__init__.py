"""Mock MTS service with fault injection, used to verify the responder.
Runs in-process; the approval inbox doubles as the mock decision channel."""
from incident import PATTERNS


class ApprovalInbox:
    def __init__(self):
        self._items = []

    def submit(self, incident_id, action_id, decision, decided_at):
        self._items.append(
            {
                "incident_id": incident_id,
                "action_id": action_id,
                "decision": decision,
                "decided_at": decided_at,
            }
        )

    def drain(self):
        items, self._items = self._items, []
        return items


class MockService:
    HEALTHY = {
        "response_ms": 120,
        "http_status": 200,
        "login_success_rate": 0.99,
        "order_p95_seconds": 0.8,
        "timeout_error_rate": 0.01,
    }

    def __init__(self, clock):
        self._clock = clock
        self._faults = {}  # pattern -> expiry timestamp (None = until cleared)
        self._down = False
        self.approval_inbox = ApprovalInbox()

    def inject_fault(self, pattern, duration_seconds=None):
        if pattern not in PATTERNS:
            raise ValueError(f"unknown fault pattern {pattern!r}")
        expiry = None if duration_seconds is None else self._clock.now() + duration_seconds
        self._faults[pattern] = expiry

    def clear_faults(self):
        self._faults.clear()
        self._down = False

    def take_down(self):
        self._down = True

    def get_snapshot(self):
        now = self._clock.now()
        self._faults = {p: e for p, e in self._faults.items() if e is None or e > now}
        if self._down:
            return None
        snapshot = dict(self.HEALTHY)
        snapshot["timestamp"] = now
        if "EXECUTION_DELAY" in self._faults:
            snapshot.update(order_p95_seconds=8.4, timeout_error_rate=0.35)
        if "CONNECTIVITY_OUTAGE" in self._faults:
            snapshot.update(http_status=503, response_ms=9000, login_success_rate=0.2)
        return snapshot
