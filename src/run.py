"""Daemon entry point: wires the real clock, mock service, Codex runner, and
Discord notifier, then polls forever. Usage:

    python3 src/run.py [--inject EXECUTION_DELAY|CONNECTIVITY_OUTAGE]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from actions import ACTIONS
from ai_runner import CodexRunner
from approval import ApprovalCoordinator
from audit import AuditLog
from clock import SystemClock
from executor import ActionExecutor
from mock_service import MockService
from notify.discord import DiscordNotifier
from policy import load_policy
from report import Reporter
from storage import IncidentStore
from watcher.monitor import Detector, Sampler
from watcher.trigger import IncidentFlow, WatcherLoop


def main(argv):
    root = Path(__file__).resolve().parent
    var = root.parent / "var"
    clock = SystemClock()
    policy = load_policy(root / "policy.yaml")
    service = MockService(clock)
    audit = AuditLog(var / "audit.jsonl", clock)
    store = IncidentStore(var / "incidents.jsonl")
    executor = ActionExecutor(ACTIONS, audit, clock)
    reporter = Reporter(var / "reports")
    detector = Detector(policy, audit, clock)
    approvals = ApprovalCoordinator(
        policy=policy,
        notifier=DiscordNotifier(),
        inbox=service.approval_inbox,
        executor=executor,
        ai_runner=CodexRunner(),
        audit=audit,
        clock=clock,
    )
    flow = IncidentFlow(
        policy=policy,
        executor=executor,
        approvals=approvals,
        ai_runner=CodexRunner(),
        audit=audit,
        store=store,
        reporter=reporter,
        detector=detector,
        clock=clock,
    )
    approvals.on_incident_complete = flow.finish
    loop = WatcherLoop(Sampler(service), detector, flow, approvals, clock)

    if "--inject" in argv:
        pattern = argv[argv.index("--inject") + 1]
        service.inject_fault(pattern)
        print(f"[run] injected fault: {pattern}")

    print("[run] watcher daemon started (Ctrl-C to stop)")
    loop.run(policy.thresholds["poll_interval_seconds"])


if __name__ == "__main__":
    main(sys.argv[1:])
