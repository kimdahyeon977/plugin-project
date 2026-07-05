"""Approval lifecycle: request -> decision | timeout -> escalation.
An approval-mode action never executes without an explicit approve; a
timeout escalates instead, and a late decision is ignored."""
from dataclasses import dataclass

from incident import action_status


@dataclass
class _Pending:
    incident: object
    action: object
    deadline: float
    entry: dict
    attempts: int = 0


class ApprovalCoordinator:
    MAX_SEND_ATTEMPTS = 3

    def __init__(self, policy, notifier, inbox, executor, ai_runner, audit, clock):
        self._policy = policy
        self._notifier = notifier
        self._inbox = inbox
        self._executor = executor
        self._ai = ai_runner
        self._audit = audit
        self._clock = clock
        self._pending = {}  # (incident_id, action_id) -> _Pending
        self.on_incident_complete = None

    def request(self, incident, action_policy):
        entry = {
            "action_id": action_policy.action_id,
            "mode": "approval",
            "status": "requested",
            "requested_at": self._clock.now(),
        }
        incident.actions.append(entry)
        key = (incident.incident_id, action_policy.action_id)
        self._pending[key] = _Pending(
            incident=incident,
            action=action_policy,
            deadline=self._clock.now() + action_policy.approval_timeout_seconds,
            entry=entry,
        )
        self._send_request(incident, action_policy)
        self._audit.record(
            incident.incident_id,
            "watcher",
            "approval_requested",
            f"action={action_policy.action_id} timeout={action_policy.approval_timeout_seconds}s",
        )

    def poll(self):
        for decision in self._inbox.drain():
            key = (decision["incident_id"], decision["action_id"])
            pending = self._pending.get(key)
            if pending is None:
                self._audit.record(
                    decision["incident_id"],
                    "human",
                    "decision_ignored",
                    f"no pending approval for action={decision['action_id']} (late or unknown)",
                )
                continue
            if decision["decision"] == "approve":
                self._on_approved(key, pending)
            else:
                self._on_denied(key, pending)

        now = self._clock.now()
        for key, pending in list(self._pending.items()):
            if now >= pending.deadline:
                self._escalate(key, pending, "approval timed out")

    def _on_approved(self, key, pending):
        self._audit.record(
            pending.incident.incident_id,
            "human",
            "approval_granted",
            f"action={pending.action.action_id}",
        )
        result = self._executor.run(
            pending.action.action_id, pending.incident, why="approved by human operator"
        )
        pending.entry["status"] = action_status(result)
        pending.entry["executed_at"] = self._clock.now()
        self._close(key, pending)

    def _on_denied(self, key, pending):
        self._audit.record(
            pending.incident.incident_id,
            "human",
            "approval_denied",
            f"action={pending.action.action_id} attempt={pending.attempts}",
        )
        if pending.attempts >= self._policy.max_rediagnosis_attempts:
            self._escalate(key, pending, "denied and re-diagnosis attempts exhausted")
            return
        pending.attempts += 1
        try:
            pending.incident.rca_summary = self._ai.diagnose(
                pending.incident.diagnosis_context(rediagnosis_attempt=pending.attempts)
            )
            self._audit.record(
                pending.incident.incident_id,
                "ai",
                "rediagnosis_completed",
                f"attempt={pending.attempts}",
            )
        except Exception as exc:
            self._audit.record(
                pending.incident.incident_id, "ai", "rediagnosis_failed", str(exc)
            )
        pending.deadline = self._clock.now() + pending.action.approval_timeout_seconds
        self._send_request(pending.incident, pending.action)
        self._audit.record(
            pending.incident.incident_id,
            "watcher",
            "approval_rerequested",
            f"action={pending.action.action_id} attempt={pending.attempts}",
        )

    def _escalate(self, key, pending, reason):
        pending.entry["status"] = "escalated"
        self._audit.record(
            pending.incident.incident_id,
            "watcher",
            "escalated",
            f"action={pending.action.action_id} to={pending.action.escalation_contact}: {reason}",
        )
        result = self._notifier.send(
            {
                "type": "escalation",
                "incident_id": pending.incident.incident_id,
                "action_id": pending.action.action_id,
                "contact": pending.action.escalation_contact,
                "reason": reason,
            }
        )
        if not result.ok:
            self._audit.record(
                pending.incident.incident_id,
                "watcher",
                "escalation_delivery_failed",
                f"action={pending.action.action_id}: {result.detail}",
            )
        self._close(key, pending)

    def _close(self, key, pending):
        self._pending.pop(key, None)
        incident_id = key[0]
        if not any(k[0] == incident_id for k in self._pending):
            if self.on_incident_complete:
                self.on_incident_complete(pending.incident)

    def _send_request(self, incident, action_policy):
        payload = {
            "type": "approval_request",
            "incident_id": incident.incident_id,
            "pattern": incident.pattern,
            "rca_summary": incident.rca_summary,
            "action_id": action_policy.action_id,
            "timeout_seconds": action_policy.approval_timeout_seconds,
        }
        result = None
        for _ in range(self.MAX_SEND_ATTEMPTS):
            result = self._notifier.send(payload)
            if result.ok:
                return True
        self._audit.record(
            incident.incident_id,
            "watcher",
            "notification_failed_fallback",
            f"delivery failed after {self.MAX_SEND_ATTEMPTS} attempts: {result.detail}",
        )
        return False
