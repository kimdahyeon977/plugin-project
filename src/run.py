"""Daemon entry point: wires the real clock, mock service, Codex runner, and
Discord notifier, then polls forever. Usage:

    python3 src/run.py [--inject EXECUTION_DELAY|CONNECTIVITY_OUTAGE]
                       [--service-url http://127.0.0.1:8642]

With --service-url the watcher polls a mock service over HTTP (start it with
`python3 src/mock_service/server.py`); without it, an in-process mock is used.
Operators answer approval requests via `python3 src/approve.py`.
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
from inbox import FileApprovalInbox
from mock_service import MockService
from mock_service.client import HttpService
from notify.discord import DiscordNotifier
from notify.fallback import FallbackNotifier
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

    if "--service-url" in argv:
        service = HttpService(argv[argv.index("--service-url") + 1])
    else:
        service = MockService(clock)

    ai = CodexRunner()
    audit = AuditLog(var / "audit.jsonl", clock)
    store = IncidentStore(var / "incidents.jsonl")
    executor = ActionExecutor(ACTIONS, audit, clock)
    reporter = Reporter(var / "reports", ai_runner=ai)
    detector = Detector(policy, audit, clock)
    sampler = Sampler(service)
    notifier = FallbackNotifier(DiscordNotifier(), var / "undelivered.jsonl")
    approvals = ApprovalCoordinator(
        policy=policy,
        notifier=notifier,
        inbox=FileApprovalInbox(var / "decisions.jsonl"),
        executor=executor,
        ai_runner=ai,
        audit=audit,
        clock=clock,
    )
    flow = IncidentFlow(
        policy=policy,
        executor=executor,
        approvals=approvals,
        ai_runner=ai,
        audit=audit,
        store=store,
        reporter=reporter,
        detector=detector,
        clock=clock,
        sampler=sampler,
    )
    approvals.on_incident_complete = flow.finish
    loop = WatcherLoop(sampler, detector, flow, approvals, clock)

    if "--inject" in argv:
        if not isinstance(service, MockService):
            print("[run] --inject only works with the in-process mock; "
                  "POST /inject/<pattern> to the HTTP mock instead")
            return
        pattern = argv[argv.index("--inject") + 1]
        service.inject_fault(pattern)
        print(f"[run] injected fault: {pattern}")

    print("[run] watcher daemon started (Ctrl-C to stop)")
    loop.run(policy.thresholds["poll_interval_seconds"])


if __name__ == "__main__":
    main(sys.argv[1:])
