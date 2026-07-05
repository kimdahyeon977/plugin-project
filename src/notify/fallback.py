"""Last-resort delivery: wrap a primary notifier so that any payload the
primary fails to deliver is appended to a local JSONL file. The daemon never
loses an approval request or escalation just because the webhook is down."""
import json
from pathlib import Path

from notify.discord import DeliveryResult


class FallbackNotifier:
    def __init__(self, primary, fallback_path):
        self._primary = primary
        self._path = Path(fallback_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def send(self, payload: dict) -> DeliveryResult:
        result = self._primary.send(payload)
        if result.ok:
            return result
        record = dict(payload)
        record["delivery_error"] = result.detail
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        return DeliveryResult(False, f"{result.detail}; written to {self._path}")
