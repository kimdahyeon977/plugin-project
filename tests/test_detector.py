"""Detection, sample validation, flapping, and dedup (plan tests #3, #4, #9, #10, #16)."""
from conftest import audit_whats, build_runtime, make_sample, run_ticks


def test_no_samples_no_incident(tmp_path):
    rt = build_runtime(tmp_path)
    run_ticks(rt, 5)  # healthy service the whole time
    assert rt.store.list() == []


def test_nan_metric_sample_discarded(tmp_path):
    rt = build_runtime(tmp_path)
    opened = rt.detector.observe(make_sample(1000.0, order_p95_seconds=float("nan")))
    assert opened == []
    assert "sample_discarded" in audit_whats(rt)


def test_missing_field_sample_discarded(tmp_path):
    rt = build_runtime(tmp_path)
    sample = make_sample(1000.0)
    del sample["login_success_rate"]
    assert rt.detector.observe(sample) == []
    assert "sample_discarded" in audit_whats(rt)


def test_rate_out_of_range_discarded(tmp_path):
    rt = build_runtime(tmp_path)
    assert rt.detector.observe(make_sample(1000.0, login_success_rate=1.7)) == []
    assert rt.detector.observe(make_sample(1001.0, timeout_error_rate=-0.2)) == []
    assert audit_whats(rt).count("sample_discarded") == 2
    assert rt.store.list() == []


def test_out_of_order_sample_discarded(tmp_path):
    rt = build_runtime(tmp_path)
    assert rt.detector.observe(make_sample(1010.0)) == []
    assert rt.detector.observe(make_sample(1005.0)) == []
    assert "sample_discarded" in audit_whats(rt)


def test_flapping_breach_does_not_open_incident(tmp_path):
    rt = build_runtime(tmp_path)
    # Breach for a single 5s poll, recover, repeat: never sustains 10s.
    for _ in range(4):
        rt.service.inject_fault("EXECUTION_DELAY", duration_seconds=3)
        run_ticks(rt, 1)
        run_ticks(rt, 1)  # healthy tick clears the breach window
    assert rt.store.list() == []


def test_duplicate_signal_suppressed_while_incident_active(tmp_path):
    rt = build_runtime(tmp_path)
    rt.service.inject_fault("EXECUTION_DELAY")
    run_ticks(rt, 8)  # fault stays active well past detection
    incidents = rt.store.list()
    assert len({i["incident_id"] for i in incidents}) == 1
    assert "signal_suppressed_active_incident" in audit_whats(rt)


def test_concurrent_patterns_open_two_incidents(tmp_path):
    rt = build_runtime(tmp_path)
    rt.service.inject_fault("EXECUTION_DELAY")
    rt.service.inject_fault("CONNECTIVITY_OUTAGE")
    run_ticks(rt, 4)
    patterns = {i["pattern"] for i in rt.store.list()}
    assert patterns == {"EXECUTION_DELAY", "CONNECTIVITY_OUTAGE"}


def test_total_outage_counts_as_connectivity_pattern(tmp_path):
    rt = build_runtime(tmp_path)
    rt.service.take_down()
    run_ticks(rt, 4)
    incidents = rt.store.list()
    assert incidents and incidents[0]["pattern"] == "CONNECTIVITY_OUTAGE"
