"""Codex CLI boundary. The daemon calls `codex exec` with the incident
context; tests inject a fake. Prompts must never contain secrets."""
import json
import subprocess
from pathlib import Path

_DEFAULT_SKILL_PATH = Path(__file__).resolve().parent / "skills" / "incident-responder" / "SKILL.md"


class AIRunnerError(RuntimeError):
    pass


class CodexRunner:
    def __init__(self, skill_path=_DEFAULT_SKILL_PATH, run=subprocess.run):
        self._skill_path = str(skill_path)
        self._run = run

    def diagnose(self, context: dict) -> str:
        prompt = (
            f"Follow the incident-responder skill at {self._skill_path}. "
            "Diagnose the root cause of this incident and answer with a short RCA "
            f"summary in plain language.\nIncident context:\n{json.dumps(context, ensure_ascii=False)}"
        )
        return self._exec(prompt)

    def write_report(self, incident: dict, audit_entries: list) -> str:
        prompt = (
            f"Follow the incident-responder skill at {self._skill_path}. "
            "Write a markdown incident report with these sections: Summary, "
            "Root Cause, Timeline, Actions Taken, Recurrence Prevention. Base "
            "the recurrence-prevention proposals on what actually happened; do "
            "not invent facts.\n"
            f"Incident:\n{json.dumps(incident, ensure_ascii=False)}\n"
            f"Audit trail:\n{json.dumps(audit_entries, ensure_ascii=False)}"
        )
        return self._exec(prompt)

    def _exec(self, prompt: str) -> str:
        completed = self._run(
            ["codex", "exec", prompt],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if completed.returncode != 0:
            raise AIRunnerError(completed.stderr.strip() or "codex exec failed")
        return completed.stdout.strip()
