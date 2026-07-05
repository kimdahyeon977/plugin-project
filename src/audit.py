"""Append-only JSONL audit log: what / why / when for every step."""
import json
from pathlib import Path


class AuditLog:
    def __init__(self, path, clock):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock

    def record(self, incident_id: str, actor: str, what: str, why: str = "") -> dict:
        entry = {
            "timestamp": self._clock.now(),
            "incident_id": incident_id,
            "actor": actor,
            "what": what,
            "why": why,
        }
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def entries(self) -> list:
        if not self._path.exists():
            return []
        with open(self._path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    def entries_for(self, incident_id: str) -> list:
        return [e for e in self.entries() if e["incident_id"] == incident_id]
