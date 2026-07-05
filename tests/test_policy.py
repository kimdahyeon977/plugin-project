"""Policy loading, validation, and fail-fast behavior (plan tests #4-policy, #8)."""
import pytest

from conftest import SRC, default_policy_dict

from policy import PolicyError, load_policy, parse_policy


def test_loads_repo_policy_yaml():
    policy = load_policy(SRC / "policy.yaml")
    assert policy.actions_for("EXECUTION_DELAY", "auto")
    assert policy.actions_for("EXECUTION_DELAY", "approval")
    assert policy.actions_for("CONNECTIVITY_OUTAGE", "auto")
    assert policy.thresholds["sustain_seconds"] > 0
    assert policy.max_rediagnosis_attempts >= 0


def test_rejects_negative_threshold():
    data = default_policy_dict()
    data["thresholds"]["order_p95_limit_seconds"] = -1
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_rate_limit_above_one():
    data = default_policy_dict()
    data["thresholds"]["timeout_error_rate_limit"] = 1.5
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_unknown_mode():
    data = default_policy_dict()
    data["actions"][0]["mode"] = "sometimes"
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_unknown_pattern():
    data = default_policy_dict()
    data["actions"][0]["pattern"] = "LOCALIZED_BUG"
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_duplicate_action_for_same_pattern():
    data = default_policy_dict()
    data["actions"].append(dict(data["actions"][0]))
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_approval_action_without_timeout():
    data = default_policy_dict()
    for action in data["actions"]:
        if action["mode"] == "approval":
            action.pop("approval_timeout_seconds")
            break
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_approval_action_without_escalation_contact():
    data = default_policy_dict()
    for action in data["actions"]:
        if action["mode"] == "approval":
            action.pop("escalation_contact")
            break
    with pytest.raises(PolicyError):
        parse_policy(data)


def test_rejects_negative_rediagnosis_attempts():
    data = default_policy_dict()
    data["max_rediagnosis_attempts"] = -1
    with pytest.raises(PolicyError):
        parse_policy(data)
