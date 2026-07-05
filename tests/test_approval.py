"""Approval flow: gating, timeout escalation, denial loop, holding actions,
notifier retry (plan tests #5, #6, #7, #8, #12, #15)."""
from conftest import (
    FakeNotifier,
    audit_whats,
    build_runtime,
    default_policy_dict,
    open_incident,
    run_ticks,
)


def _approval_requests(rt, action_id):
    return [p for p in rt.notifier.sent
            if p.get("type") == "approval_request" and p.get("action_id") == action_id]


def test_approval_action_not_executed_before_decision(tmp_path):
    rt = build_runtime(tmp_path)
    incident = open_incident(rt)
    assert incident["status"] == "AWAITING_APPROVAL"
    assert _approval_requests(rt, "restart_matching_engine")
    assert "action_completed:restart_matching_engine" not in audit_whats(rt)
    entry = next(a for a in incident["actions"] if a["action_id"] == "restart_matching_engine")
    assert entry["status"] == "requested"


def test_approval_request_includes_diagnosis(tmp_path):
    rt = build_runtime(tmp_path)
    open_incident(rt)
    payload = _approval_requests(rt, "restart_matching_engine")[0]
    assert "diagnosis" in payload["rca_summary"]
    assert payload["timeout_seconds"] == 600


def test_approve_executes_action_and_resolves(tmp_path):
    rt = build_runtime(tmp_path)
    incident = open_incident(rt)
    rt.service.approval_inbox.submit(
        incident["incident_id"], "restart_matching_engine", "approve", rt.clock.now())
    run_ticks(rt, 1)
    whats = audit_whats(rt)
    assert "action_completed:restart_matching_engine" in whats
    final = rt.store.list()[-1]
    assert final["status"] == "RESOLVED"
    report = rt.reporter.directory / f"{incident['incident_id']}.md"
    assert report.exists()


def test_timeout_escalates_and_never_executes(tmp_path):
    rt = build_runtime(tmp_path)
    incident = open_incident(rt)
    rt.clock.advance(601)
    run_ticks(rt, 1)
    whats = audit_whats(rt)
    assert "escalated" in whats
    assert "action_completed:restart_matching_engine" not in whats
    final = rt.store.list()[-1]
    assert final["status"] == "ESCALATED"
    escalations = [p for p in rt.notifier.sent if p.get("type") == "escalation"]
    assert escalations and escalations[0]["contact"] == "secondary-oncall"


def test_late_approval_after_escalation_is_ignored(tmp_path):
    rt = build_runtime(tmp_path)
    incident = open_incident(rt)
    rt.clock.advance(601)
    run_ticks(rt, 1)  # escalates
    rt.service.approval_inbox.submit(
        incident["incident_id"], "restart_matching_engine", "approve", rt.clock.now())
    run_ticks(rt, 1)
    whats = audit_whats(rt)
    assert "decision_ignored" in whats
    assert "action_completed:restart_matching_engine" not in whats


def test_denial_loop_is_bounded_then_escalates(tmp_path):
    rt = build_runtime(tmp_path)
    incident = open_incident(rt)  # max_rediagnosis_attempts = 2
    for _ in range(3):
        rt.service.approval_inbox.submit(
            incident["incident_id"], "restart_matching_engine", "deny", rt.clock.now())
        run_ticks(rt, 1)
    # 1 initial diagnosis + 2 re-diagnoses; third denial escalates instead
    assert rt.ai_runner.calls == 3
    whats = audit_whats(rt)
    assert whats.count("rediagnosis_completed") == 2
    assert "escalated" in whats
    assert "action_completed:restart_matching_engine" not in whats


def test_holding_actions_fire_on_awaiting_approval(tmp_path):
    rt = build_runtime(tmp_path)
    open_incident(rt)
    entries = rt.audit.entries()
    holding = [e for e in entries
               if e["what"] == "action_completed:divert_to_backup"]
    assert holding, "holding action should run when entering AWAITING_APPROVAL"
    started = next(e for e in entries if e["what"] == "action_started:divert_to_backup")
    assert "holding" in started["why"]


def test_notifier_failure_retries_then_falls_back(tmp_path):
    rt = build_runtime(tmp_path, notifier=FakeNotifier(fail_first=10))
    open_incident(rt)
    assert rt.notifier.attempts >= 3
    assert "notification_failed_fallback" in audit_whats(rt)


def test_policy_flip_auto_to_approval_changes_behavior(tmp_path):
    data = default_policy_dict()
    for action in data["actions"]:
        if action["action_id"] == "scale_out":
            action["mode"] = "approval"
            action["approval_timeout_seconds"] = 600
            action["escalation_contact"] = "secondary-oncall"
    rt = build_runtime(tmp_path, policy_dict=data)
    open_incident(rt)
    assert "action_completed:scale_out" not in audit_whats(rt)
    assert _approval_requests(rt, "scale_out")
