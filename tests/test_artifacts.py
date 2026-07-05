"""Submission-critical artifacts exist and are well-formed (plan test #13)."""
import json

from conftest import SRC


def test_plugin_json_exists_and_is_valid():
    path = SRC / ".codex-plugin" / "plugin.json"
    assert path.exists()
    data = json.loads(path.read_text())
    for key in ("name", "version", "description"):
        assert data.get(key), f"plugin.json missing '{key}'"


def test_skill_md_exists_and_has_content():
    path = SRC / "skills" / "incident-responder" / "SKILL.md"
    assert path.exists()
    text = path.read_text()
    assert len(text) > 200
    assert "RCA" in text


def test_policy_yaml_exists():
    assert (SRC / "policy.yaml").exists()
