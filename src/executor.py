"""Runs remediation actions and audits every execution before and after."""


class ActionExecutor:
    def __init__(self, registry, audit, clock):
        self._registry = registry
        self._audit = audit
        self._clock = clock

    def run(self, action_id: str, incident, why: str = "") -> dict:
        self._audit.record(incident.incident_id, "auto", f"action_started:{action_id}", why)
        fn = self._registry.get(action_id)
        if fn is None:
            result = {"status": "error", "detail": f"unknown action '{action_id}'"}
        else:
            try:
                result = fn(incident)
            except Exception as exc:  # action scripts must never kill the loop
                result = {"status": "error", "detail": str(exc)}
        self._audit.record(
            incident.incident_id,
            "auto",
            f"action_completed:{action_id}",
            f"status={result['status']}: {result['detail']}",
        )
        return result
