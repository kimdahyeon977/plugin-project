"""Shared fixtures and fakes for the incident auto-responder tests."""
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from actions import ACTIONS  # noqa: E402
from approval import ApprovalCoordinator  # noqa: E402
from audit import AuditLog  # noqa: E402
from executor import ActionExecutor  # noqa: E402
from mock_service import MockService  # noqa: E402
from notify.discord import DeliveryResult  # noqa: E402
from policy import parse_policy  # noqa: E402
from report import Reporter  # noqa: E402
from storage import IncidentStore  # noqa: E402
from watcher.monitor import Detector, Sampler  # noqa: E402
from watcher.trigger import IncidentFlow, WatcherLoop  # noqa: E402


class FakeClock:
    def __init__(self, start=1000.0):
        self._t = float(start)

    def now(self):
        return self._t

    def advance(self, seconds):
        self._t += seconds


class FakeNotifier:
    """Records payloads; simulates the first `fail_first` sends failing."""

    def __init__(self, fail_first=0):
        self.sent = []
        self.attempts = 0
        self.fail_first = fail_first

    def send(self, payload):
        self.attempts += 1
        if self.attempts <= self.fail_first:
            return DeliveryResult(ok=False, detail="simulated delivery failure")
        self.sent.append(payload)
        return DeliveryResult(ok=True)


class FakeAIRunner:
    def __init__(self, rca="mock RCA: injected fault"):
        self.rca = rca
        self.calls = 0

    def diagnose(self, context):
        self.calls += 1
        return f"{self.rca} (diagnosis #{self.calls})"


def default_policy_dict():
    return {
        "thresholds": {
            "order_p95_limit_seconds": 3.0,
            "timeout_error_rate_limit": 0.1,
            "response_ms_limit": 2000,
            "login_success_floor": 0.9,
            "sustain_seconds": 10,
            "poll_interval_seconds": 5,
        },
        "max_rediagnosis_attempts": 2,
        "holding_actions": {
            "EXECUTION_DELAY": ["divert_to_backup"],
            "CONNECTIVITY_OUTAGE": ["flush_gateway_cache"],
        },
        "actions": [
            {"action_id": "scale_out", "pattern": "EXECUTION_DELAY", "mode": "auto"},
            {"action_id": "reset_cache_pool", "pattern": "EXECUTION_DELAY", "mode": "auto"},
            {
                "action_id": "restart_matching_engine",
                "pattern": "EXECUTION_DELAY",
                "mode": "approval",
                "approval_timeout_seconds": 600,
                "escalation_contact": "secondary-oncall",
            },
            {"action_id": "exclude_and_restart_instance", "pattern": "CONNECTIVITY_OUTAGE", "mode": "auto"},
            {
                "action_id": "rollback_deployment",
                "pattern": "CONNECTIVITY_OUTAGE",
                "mode": "approval",
                "approval_timeout_seconds": 600,
                "escalation_contact": "secondary-oncall",
            },
        ],
    }


def build_runtime(tmp_path, policy_dict=None, notifier=None, ai_runner=None, wire_sampler=False):
    clock = FakeClock()
    policy = parse_policy(policy_dict or default_policy_dict())
    service = MockService(clock)
    store = IncidentStore(tmp_path / "incidents.jsonl")
    audit = AuditLog(tmp_path / "audit.jsonl", clock)
    notifier = notifier or FakeNotifier()
    ai_runner = ai_runner or FakeAIRunner()
    executor = ActionExecutor(ACTIONS, audit, clock)
    reporter = Reporter(tmp_path / "reports")
    detector = Detector(policy, audit, clock)
    sampler = Sampler(service)
    approvals = ApprovalCoordinator(
        policy=policy,
        notifier=notifier,
        inbox=service.approval_inbox,
        executor=executor,
        ai_runner=ai_runner,
        audit=audit,
        clock=clock,
    )
    flow = IncidentFlow(
        policy=policy,
        executor=executor,
        approvals=approvals,
        ai_runner=ai_runner,
        audit=audit,
        store=store,
        reporter=reporter,
        detector=detector,
        clock=clock,
        sampler=sampler if wire_sampler else None,
    )
    approvals.on_incident_complete = flow.finish
    loop = WatcherLoop(sampler, detector, flow, approvals, clock)
    return SimpleNamespace(
        clock=clock,
        policy=policy,
        service=service,
        store=store,
        audit=audit,
        notifier=notifier,
        ai_runner=ai_runner,
        executor=executor,
        reporter=reporter,
        detector=detector,
        approvals=approvals,
        flow=flow,
        loop=loop,
    )


def run_ticks(rt, n, step=5):
    for _ in range(n):
        rt.loop.tick()
        rt.clock.advance(step)


def open_incident(rt, pattern="EXECUTION_DELAY"):
    """Inject a fault, run until the incident opens, then clear the fault."""
    rt.service.inject_fault(pattern)
    run_ticks(rt, 3)
    rt.service.clear_faults()
    incidents = rt.store.list()
    assert incidents, "expected an incident to open"
    return incidents[-1]


def audit_whats(rt):
    return [e["what"] for e in rt.audit.entries()]


def make_sample(ts, **overrides):
    sample = dict(MockService.HEALTHY)
    sample["timestamp"] = ts
    sample.update(overrides)
    return sample
