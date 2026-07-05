"""JSONL incident persistence. Each save appends a snapshot; the latest
snapshot per incident_id wins on read."""
import json
from pathlib import Path


class IncidentStore:
    def __init__(self, path):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def save(self, incident):
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(incident.to_dict(), ensure_ascii=False) + "\n")

    def list(self) -> list:
        if not self._path.exists():
            return []
        latest = {}
        with open(self._path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    snapshot = json.loads(line)
                    latest[snapshot["incident_id"]] = snapshot
        return sorted(latest.values(), key=lambda s: s["detected_at"])
