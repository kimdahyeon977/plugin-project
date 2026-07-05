"""Codex CLI boundary. The daemon calls `codex exec` with the incident
context; tests inject a fake. Prompts must never contain secrets."""
import json
import subprocess


class AIRunnerError(RuntimeError):
    pass


class CodexRunner:
    def __init__(self, skill_path="src/skills/incident-responder/SKILL.md", run=subprocess.run):
        self._skill_path = skill_path
        self._run = run

    def diagnose(self, context: dict) -> str:
        prompt = (
            f"Follow the incident-responder skill at {self._skill_path}. "
            "Diagnose the root cause of this incident and answer with a short RCA "
            f"summary in plain language.\nIncident context:\n{json.dumps(context, ensure_ascii=False)}"
        )
        completed = self._run(
            ["codex", "exec", prompt],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if completed.returncode != 0:
            raise AIRunnerError(completed.stderr.strip() or "codex exec failed")
        return completed.stdout.strip()
