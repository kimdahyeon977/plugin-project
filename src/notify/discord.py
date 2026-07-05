"""Discord webhook notifier. Never raises on delivery failure — returns a
DeliveryResult so the caller decides retry/escalation. The webhook URL comes
from the DISCORD_WEBHOOK_URL environment variable, never from repo files."""
import json
import os
import urllib.request
from dataclasses import dataclass


@dataclass
class DeliveryResult:
    ok: bool
    detail: str = ""


def _default_post(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status


def _format(payload: dict) -> str:
    if payload.get("type") == "escalation":
        return (
            f"[ESCALATION] incident {payload['incident_id']} — action "
            f"`{payload['action_id']}` needs {payload['contact']}: {payload['reason']}"
        )
    return (
        f"[APPROVAL NEEDED] incident {payload['incident_id']} ({payload['pattern']})\n"
        f"Diagnosis: {payload['rca_summary']}\n"
        f"Proposed action: `{payload['action_id']}` — decide within "
        f"{payload['timeout_seconds']}s or this escalates. To decide, run:\n"
        f"`python3 src/approve.py {payload['incident_id']} {payload['action_id']} approve` (or `deny`)"
    )


class DiscordNotifier:
    def __init__(self, webhook_url=None, post=_default_post):
        self._url = webhook_url or os.environ.get("DISCORD_WEBHOOK_URL")
        self._post = post

    def send(self, payload: dict) -> DeliveryResult:
        if not self._url:
            return DeliveryResult(False, "DISCORD_WEBHOOK_URL not configured")
        try:
            status = self._post(self._url, {"content": _format(payload)})
            return DeliveryResult(200 <= status < 300, f"http {status}")
        except Exception as exc:
            return DeliveryResult(False, str(exc))
