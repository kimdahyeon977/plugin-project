"""File-based approval inbox for the live daemon. The operator appends
decisions with `python3 src/approve.py`; the daemon drains new lines each
poll. The mock service keeps its in-memory inbox for tests."""
import json
from pathlib import Path


class FileApprovalInbox:
    _FIELDS = ("incident_id", "action_id", "decision")

    def __init__(self, path):
        self._path = Path(path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._offset = 0

    def drain(self):
        if not self._path.exists():
            return []
        decisions = []
        with open(self._path, encoding="utf-8") as f:
            f.seek(self._offset)
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if all(k in item for k in self._FIELDS):
                    decisions.append(item)
            self._offset = f.tell()
        return decisions
