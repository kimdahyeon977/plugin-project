"""Incident report generation: timeline, root cause, actions, prevention."""
from datetime import datetime, timezone
from pathlib import Path


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()


def render(incident, audit_entries) -> str:
    lines = [
        f"# Incident Report — {incident.incident_id}",
        "",
        "## Summary",
        f"- Pattern: {incident.pattern}",
        f"- Detected at: {_iso(incident.detected_at)}",
        f"- Final status: {incident.status}",
        "",
        "## Root Cause (AI diagnosis)",
        incident.rca_summary or "_no diagnosis available_",
        "",
        "## Timeline",
    ]
    for entry in audit_entries:
        lines.append(f"- {_iso(entry['timestamp'])} [{entry['actor']}] {entry['what']} — {entry['why']}")
    lines += ["", "## Actions Taken"]
    for action in incident.actions:
        lines.append(f"- `{action['action_id']}` ({action['mode']}): {action['status']}")
    lines += [
        "",
        "## Recurrence Prevention",
        "- Review thresholds in policy.yaml against this incident's lead time.",
        "- Consider promoting reliable approval actions to auto mode.",
        "- Feed this report into the runbook in skills/incident-responder/SKILL.md.",
        "",
    ]
    return "\n".join(lines)


class Reporter:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def write(self, incident, audit_entries) -> Path:
        path = self.directory / f"{incident.incident_id}.md"
        path.write_text(render(incident, audit_entries), encoding="utf-8")
        return path
