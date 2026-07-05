"""Operator CLI: record an approve/deny decision for a pending action.

    python3 src/approve.py <incident_id> <action_id> approve|deny

Appends to var/decisions.jsonl, which the running daemon polls."""
import json
import sys
import time
from pathlib import Path

DECISIONS_PATH = Path(__file__).resolve().parent.parent / "var" / "decisions.jsonl"


def main(argv):
    if len(argv) != 3 or argv[2] not in ("approve", "deny"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    incident_id, action_id, decision = argv
    DECISIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(DECISIONS_PATH, "a", encoding="utf-8") as f:
        f.write(
            json.dumps(
                {
                    "incident_id": incident_id,
                    "action_id": action_id,
                    "decision": decision,
                    "decided_at": time.time(),
                },
                ensure_ascii=False,
            )
            + "\n"
        )
    print(f"[approve] recorded: {decision} {action_id} on {incident_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
