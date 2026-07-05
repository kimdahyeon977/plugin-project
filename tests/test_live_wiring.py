"""Tests for the live-daemon seams: file approval inbox, notifier fallback,
resolution health re-check, and AI-generated reports."""
import json

from conftest import (
    FakeNotifier,
    build_runtime,
    default_policy_dict,
    open_incident,
    run_ticks,
)

from inbox import FileApprovalInbox
from notify.fallback import FallbackNotifier
from report import Reporter


class FakeIncident:
    def __init__(self):
        self.incident_id = "inc-0001"
        self.pattern = "EXECUTION_DELAY"
        self.status = "RESOLVED"
        self.detected_at = 1000.0
        self.rca_summary = "rca"
        self.actions = []

    def to_dict(self):
        return {"incident_id": self.incident_id}


def auto_only_policy():
    policy = default_policy_dict()
    policy["actions"] = [a for a in policy["actions"] if a["mode"] == "auto"]
    policy["holding_actions"] = {}
    return policy


def test_resolution_check_escalates_when_fault_persists(tmp_path):
    rt = build_runtime(tmp_path, policy_dict=auto_only_policy(), wire_sampler=True)
    rt.service.inject_fault("EXECUTION_DELAY")
    run_ticks(rt, 3)  # incident opens and finishes while the fault persists
    incident = rt.store.list()[-1]
    assert incident["status"] == "ESCALATED"
    whats = [e["what"] for e in rt.audit.entries()]
    assert "resolution_check_failed" in whats


def test_resolution_check_resolves_when_health_restored(tmp_path):
    rt = build_runtime(tmp_path, wire_sampler=True)
    incident = open_incident(rt)  # clears the fault after opening
    rt.service.approval_inbox.submit(
        incident["incident_id"], "restart_matching_engine", "approve", rt.clock.now()
    )
    run_ticks(rt, 1)
    final = rt.store.list()[-1]
    assert final["status"] == "RESOLVED"


def test_file_inbox_drains_only_new_valid_lines(tmp_path):
    path = tmp_path / "decisions.jsonl"
    inbox = FileApprovalInbox(path)
    assert inbox.drain() == []
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"incident_id": "i1", "action_id": "a1", "decision": "approve"}) + "\n")
        f.write("not json\n")
        f.write(json.dumps({"missing": "fields"}) + "\n")
    first = inbox.drain()
    assert [d["decision"] for d in first] == ["approve"]
    assert inbox.drain() == []  # already consumed
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"incident_id": "i1", "action_id": "a1", "decision": "deny"}) + "\n")
    assert [d["decision"] for d in inbox.drain()] == ["deny"]


def test_fallback_notifier_writes_undelivered_payloads(tmp_path):
    path = tmp_path / "undelivered.jsonl"
    notifier = FallbackNotifier(FakeNotifier(fail_first=99), path)
    result = notifier.send({"type": "escalation", "incident_id": "i1"})
    assert not result.ok
    lines = path.read_text(encoding="utf-8").strip().splitlines()
    record = json.loads(lines[0])
    assert record["incident_id"] == "i1"
    assert "delivery_error" in record


class FakeReportAI:
    def __init__(self, fail=False):
        self.fail = fail

    def write_report(self, incident, audit_entries):
        if self.fail:
            raise RuntimeError("codex unavailable")
        return "# AI Incident Report\n\ncontent"


def test_reporter_prefers_ai_report(tmp_path):
    reporter = Reporter(tmp_path / "reports", ai_runner=FakeReportAI())
    path = reporter.write(FakeIncident(), [])
    assert "AI Incident Report" in path.read_text(encoding="utf-8")


def test_reporter_falls_back_to_template_when_ai_fails(tmp_path):
    reporter = Reporter(tmp_path / "reports", ai_runner=FakeReportAI(fail=True))
    path = reporter.write(FakeIncident(), [])
    assert "deterministic template" in path.read_text(encoding="utf-8")
