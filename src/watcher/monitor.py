"""Sampling and threshold-based detection. Sampler fetches snapshots;
Detector validates them and opens incidents on sustained breaches."""
import math

from incident import PATTERNS, Incident

_REQUIRED_FIELDS = (
    "timestamp",
    "response_ms",
    "http_status",
    "login_success_rate",
    "order_p95_seconds",
    "timeout_error_rate",
)
_RATE_FIELDS = ("login_success_rate", "timeout_error_rate")
_NON_NEGATIVE_FIELDS = ("timestamp", "response_ms", "order_p95_seconds")


class Sampler:
    def __init__(self, service):
        self._service = service

    def sample(self):
        try:
            return self._service.get_snapshot()
        except Exception:
            return None  # unreachable service is itself a signal


class Detector:
    def __init__(self, policy, audit, clock):
        self._policy = policy
        self._audit = audit
        self._clock = clock
        self._breach_start = {}
        self._active = {}  # pattern -> incident_id
        self._last_ts = None
        self._seq = 0

    def observe(self, sample) -> list:
        reason = self._invalid_reason(sample)
        if reason:
            self._audit.record("-", "watcher", "sample_discarded", reason)
            return []
        ts = float(sample["timestamp"])
        self._last_ts = ts
        return self._update(self._breaches(sample), ts)

    def observe_unreachable(self, ts: float) -> list:
        return self._update({"CONNECTIVITY_OUTAGE"}, ts)

    def is_breaching(self, sample, pattern: str) -> bool:
        """Health re-check before an incident is closed. An unreachable or
        invalid sample counts as still breaching — never resolve blind."""
        if sample is None or self._invalid_fields_reason(sample):
            return True
        return pattern in self._breaches(sample)

    def mark_resolved(self, pattern: str):
        self._active.pop(pattern, None)
        self._breach_start.pop(pattern, None)

    def _invalid_reason(self, sample):
        reason = self._invalid_fields_reason(sample)
        if reason:
            return reason
        if self._last_ts is not None and float(sample["timestamp"]) <= self._last_ts:
            return f"out-of-order sample ts={sample['timestamp']!r}"
        return None

    @staticmethod
    def _invalid_fields_reason(sample):
        for field in _REQUIRED_FIELDS:
            if field not in sample:
                return f"missing field '{field}'"
            value = sample[field]
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return f"non-numeric '{field}': {value!r}"
            if math.isnan(float(value)):
                return f"NaN value for '{field}'"
        for field in _NON_NEGATIVE_FIELDS:
            if sample[field] < 0:
                return f"negative '{field}': {sample[field]!r}"
        for field in _RATE_FIELDS:
            if not 0 <= sample[field] <= 1:
                return f"rate '{field}' outside [0,1]: {sample[field]!r}"
        return None

    def _breaches(self, s) -> set:
        t = self._policy.thresholds
        breaches = set()
        if (
            s["order_p95_seconds"] > t["order_p95_limit_seconds"]
            or s["timeout_error_rate"] > t["timeout_error_rate_limit"]
        ):
            breaches.add("EXECUTION_DELAY")
        if (
            s["http_status"] >= 500
            or s["response_ms"] > t["response_ms_limit"]
            or s["login_success_rate"] < t["login_success_floor"]
        ):
            breaches.add("CONNECTIVITY_OUTAGE")
        return breaches

    def _update(self, breaches, ts) -> list:
        opened = []
        for pattern in PATTERNS:
            if pattern not in breaches:
                self._breach_start.pop(pattern, None)
                continue
            start = self._breach_start.setdefault(pattern, ts)
            if pattern in self._active:
                self._audit.record(
                    self._active[pattern],
                    "watcher",
                    "signal_suppressed_active_incident",
                    f"pattern={pattern}",
                )
                continue
            if ts - start >= self._policy.thresholds["sustain_seconds"]:
                opened.append(self._open(pattern, ts, start))
        return opened

    def _open(self, pattern, ts, breach_started_at) -> Incident:
        self._seq += 1
        incident = Incident(
            incident_id=f"inc-{self._seq:04d}",
            pattern=pattern,
            detected_at=ts,
            signal={
                "pattern": pattern,
                "breach_started_at": breach_started_at,
                "sustained_seconds": ts - breach_started_at,
            },
        )
        self._active[pattern] = incident.incident_id
        self._audit.record(
            incident.incident_id,
            "watcher",
            "incident_opened",
            f"pattern={pattern} sustained={ts - breach_started_at:.0f}s",
        )
        return incident
