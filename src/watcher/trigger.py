"""Incident flow: diagnosis -> auto actions -> approval gate -> report.
Collaborators (AI runner, notifier, clock, executor) are injected; the flow
itself never changes when policies or channels do."""
import time


class IncidentFlow:
    def __init__(self, policy, executor, approvals, ai_runner, audit, store, reporter, detector, clock):
        self._policy = policy
        self._executor = executor
        self._approvals = approvals
        self._ai = ai_runner
        self._audit = audit
        self._store = store
        self._reporter = reporter
        self._detector = detector
        self._clock = clock

    def handle(self, incident):
        self._store.save(incident)
        incident.advance("DIAGNOSING")
        self._audit.record(incident.incident_id, "ai", "diagnosis_started", f"pattern={incident.pattern}")
        try:
            incident.rca_summary = self._ai.diagnose(
                {
                    "incident_id": incident.incident_id,
                    "pattern": incident.pattern,
                    "signal": incident.signal,
                }
            )
        except Exception as exc:
            incident.rca_summary = "diagnosis unavailable: AI runner failed"
            self._audit.record(incident.incident_id, "ai", "diagnosis_failed", str(exc))

        incident.advance("ACTING")
        for action in self._policy.actions_for(incident.pattern, "auto"):
            result = self._executor.run(action.action_id, incident, why="auto action per policy")
            incident.actions.append(
                {
                    "action_id": action.action_id,
                    "mode": "auto",
                    "status": "executed" if result["status"] == "ok" else "failed",
                    "executed_at": self._clock.now(),
                }
            )

        approval_actions = self._policy.actions_for(incident.pattern, "approval")
        if not approval_actions:
            self.finish(incident)
            return

        incident.advance("AWAITING_APPROVAL")
        for action_id in self._policy.holding_actions.get(incident.pattern, []):
            result = self._executor.run(
                action_id, incident, why="holding action while awaiting approval"
            )
            incident.actions.append(
                {
                    "action_id": action_id,
                    "mode": "holding",
                    "status": "executed" if result["status"] == "ok" else "failed",
                    "executed_at": self._clock.now(),
                }
            )
        for action in approval_actions:
            self._approvals.request(incident, action)
        self._store.save(incident)

    def finish(self, incident):
        escalated = any(a.get("status") == "escalated" for a in incident.actions)
        target = "ESCALATED" if escalated else "RESOLVED"
        if incident.status != target:
            incident.advance(target)
        path = self._reporter.write(incident, self._audit.entries_for(incident.incident_id))
        self._audit.record(incident.incident_id, "ai", "incident_report_written", str(path))
        self._store.save(incident)
        self._detector.mark_resolved(incident.pattern)


class WatcherLoop:
    def __init__(self, sampler, detector, flow, approvals, clock):
        self._sampler = sampler
        self._detector = detector
        self._flow = flow
        self._approvals = approvals
        self._clock = clock

    def tick(self):
        snapshot = self._sampler.sample()
        if snapshot is None:
            opened = self._detector.observe_unreachable(self._clock.now())
        else:
            opened = self._detector.observe(snapshot)
        for incident in opened:
            self._flow.handle(incident)
        self._approvals.poll()

    def run(self, poll_interval_seconds, sleep=time.sleep):
        while True:
            self.tick()
            sleep(poll_interval_seconds)
