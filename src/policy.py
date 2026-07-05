"""Operator policy: thresholds, auto/approval action split, holding actions.
Loaded from policy.yaml and validated fail-fast at startup."""
from dataclasses import dataclass
from pathlib import Path

import yaml

from incident import PATTERNS

_MODES = ("auto", "approval")
_REQUIRED_THRESHOLDS = (
    "order_p95_limit_seconds",
    "timeout_error_rate_limit",
    "response_ms_limit",
    "login_success_floor",
    "sustain_seconds",
    "poll_interval_seconds",
)
_RATE_THRESHOLDS = ("timeout_error_rate_limit", "login_success_floor")


class PolicyError(ValueError):
    pass


@dataclass(frozen=True)
class ActionPolicy:
    action_id: str
    pattern: str
    mode: str
    approval_timeout_seconds: float = None
    escalation_contact: str = None


@dataclass(frozen=True)
class Policy:
    thresholds: dict
    actions: tuple
    holding_actions: dict
    max_rediagnosis_attempts: int

    def actions_for(self, pattern: str, mode: str) -> list:
        return [a for a in self.actions if a.pattern == pattern and a.mode == mode]


def _positive_number(value, name):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or value <= 0:
        raise PolicyError(f"'{name}' must be a positive number, got {value!r}")
    return value


def parse_policy(data: dict) -> Policy:
    if not isinstance(data, dict):
        raise PolicyError("policy root must be a mapping")

    thresholds = data.get("thresholds") or {}
    for name in _REQUIRED_THRESHOLDS:
        if name not in thresholds:
            raise PolicyError(f"missing threshold '{name}'")
        _positive_number(thresholds[name], name)
    for name in _RATE_THRESHOLDS:
        if thresholds[name] > 1:
            raise PolicyError(f"'{name}' is a rate and must be <= 1")

    attempts = data.get("max_rediagnosis_attempts", 0)
    if not isinstance(attempts, int) or isinstance(attempts, bool) or attempts < 0:
        raise PolicyError("'max_rediagnosis_attempts' must be an integer >= 0")

    raw_actions = data.get("actions")
    if not raw_actions:
        raise PolicyError("policy must define at least one action")
    actions = []
    seen = set()
    for raw in raw_actions:
        action_id = raw.get("action_id")
        pattern = raw.get("pattern")
        mode = raw.get("mode")
        if not action_id:
            raise PolicyError("action missing 'action_id'")
        if pattern not in PATTERNS:
            raise PolicyError(f"action '{action_id}' has unknown pattern {pattern!r}")
        if mode not in _MODES:
            raise PolicyError(f"action '{action_id}' has unknown mode {mode!r}")
        key = (pattern, action_id)
        if key in seen:
            raise PolicyError(f"duplicate action '{action_id}' for pattern '{pattern}'")
        seen.add(key)
        timeout = raw.get("approval_timeout_seconds")
        contact = raw.get("escalation_contact")
        if mode == "approval":
            if timeout is None:
                raise PolicyError(f"approval action '{action_id}' needs 'approval_timeout_seconds'")
            _positive_number(timeout, f"{action_id}.approval_timeout_seconds")
            if not contact:
                raise PolicyError(f"approval action '{action_id}' needs 'escalation_contact'")
        actions.append(ActionPolicy(action_id, pattern, mode, timeout, contact))

    holding = data.get("holding_actions") or {}
    for pattern, ids in holding.items():
        if pattern not in PATTERNS:
            raise PolicyError(f"holding_actions has unknown pattern {pattern!r}")
        if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
            raise PolicyError(f"holding_actions for '{pattern}' must be a list of action ids")

    return Policy(
        thresholds=dict(thresholds),
        actions=tuple(actions),
        holding_actions=dict(holding),
        max_rediagnosis_attempts=attempts,
    )


def load_policy(path) -> Policy:
    with open(Path(path), encoding="utf-8") as f:
        return parse_policy(yaml.safe_load(f))
