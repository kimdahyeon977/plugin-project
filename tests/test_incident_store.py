"""Incident state machine and store sorting (plan test #11)."""
import pytest

from conftest import FakeClock

from audit import AuditLog  # noqa: F401  (import path sanity)
from incident import Incident, InvalidTransition
from storage import IncidentStore


def _incident(incident_id, detected_at):
    return Incident(
        incident_id=incident_id,
        pattern="EXECUTION_DELAY",
        detected_at=detected_at,
        signal={},
    )


def test_list_sorted_by_detected_at_ascending(tmp_path):
    store = IncidentStore(tmp_path / "incidents.jsonl")
    store.save(_incident("inc-b", 30.0))
    store.save(_incident("inc-a", 10.0))
    store.save(_incident("inc-c", 20.0))
    assert [i["incident_id"] for i in store.list()] == ["inc-a", "inc-c", "inc-b"]


def test_latest_snapshot_wins(tmp_path):
    store = IncidentStore(tmp_path / "incidents.jsonl")
    inc = _incident("inc-a", 10.0)
    store.save(inc)
    inc.advance("DIAGNOSING")
    store.save(inc)
    listed = store.list()
    assert len(listed) == 1
    assert listed[0]["status"] == "DIAGNOSING"


def test_state_machine_rejects_invalid_transition():
    inc = _incident("inc-a", 10.0)
    with pytest.raises(InvalidTransition):
        inc.advance("RESOLVED")  # DETECTED cannot jump straight to RESOLVED


def test_audit_log_is_append_only_records(tmp_path):
    audit = AuditLog(tmp_path / "audit.jsonl", FakeClock(50.0))
    audit.record("inc-a", "watcher", "incident_opened", "test")
    audit.record("inc-a", "auto", "action_started:scale_out", "test")
    entries = audit.entries()
    assert [e["what"] for e in entries] == ["incident_opened", "action_started:scale_out"]
    assert all(e["timestamp"] == 50.0 for e in entries)
