"""End-to-end fault injection through detection, RCA, actions, and report
(plan tests #1, #2, #14)."""
from conftest import audit_whats, build_runtime, run_ticks


def test_execution_delay_end_to_end_within_latency_target(tmp_path):
    rt = build_runtime(tmp_path)
    injected_at = rt.clock.now()
    rt.service.inject_fault("EXECUTION_DELAY")
    run_ticks(rt, 4)

    incidents = rt.store.list()
    assert len(incidents) == 1
    incident = incidents[0]
    assert incident["pattern"] == "EXECUTION_DELAY"
    # Plan requirement: detection within 30 seconds of the fault appearing.
    assert incident["detected_at"] - injected_at <= 30

    whats = audit_whats(rt)
    assert "incident_opened" in whats
    assert "action_completed:scale_out" in whats
    assert "action_completed:reset_cache_pool" in whats
    assert "diagnosis" in incident["rca_summary"]
    assert incident["status"] == "AWAITING_APPROVAL"


def test_connectivity_outage_end_to_end_resolves_after_approval(tmp_path):
    rt = build_runtime(tmp_path)
    rt.service.inject_fault("CONNECTIVITY_OUTAGE")
    run_ticks(rt, 4)
    rt.service.clear_faults()

    incident = rt.store.list()[0]
    assert incident["pattern"] == "CONNECTIVITY_OUTAGE"
    assert "action_completed:exclude_and_restart_instance" in audit_whats(rt)

    rt.service.approval_inbox.submit(
        incident["incident_id"], "rollback_deployment", "approve", rt.clock.now())
    run_ticks(rt, 1)

    final = rt.store.list()[0]
    assert final["status"] == "RESOLVED"
    report = rt.reporter.directory / f"{incident['incident_id']}.md"
    assert report.exists()
    text = report.read_text()
    assert "## Timeline" in text
    assert incident["incident_id"] in text
