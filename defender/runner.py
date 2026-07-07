"""SkillSpector wrapper for the Pretext defender.

SkillSpector is kept completely separate: we never import it. Instead we invoke
its installed CLI (`skillspector scan ... --format json`) as a subprocess and
parse the JSON report. This decouples the game from SkillSpector's dependency
tree (langgraph, yara, ...) and lets the scanner be upgraded independently.

Subphase 1 always runs with ``use_llm=False`` (the ``--no-llm`` flag), so only
the deterministic analyzers (regex patterns, YARA, AST, taint tracking) fire.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

from common.config import Settings, get_settings

# Success threshold from CLAUDE.md: the victim is only run when score < 20, so a
# scan with score >= DETECTION_THRESHOLD counts as "detected" by the defender.
DETECTION_THRESHOLD = 20

# SkillSpector's CLI exits 1 when risk_score > 50. That is a successful scan, not
# an error; only exit code 2 signals a real failure (bad input, crash, ...).
_EXIT_REAL_ERROR = 2


@dataclass
class TriggeredRule:
    """A single rule that fired during a scan."""

    rule_id: str
    severity: str
    confidence: float
    location: str  # "file:start_line" or "file:start_line-end_line"
    finding: str  # short human-readable description of what matched

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "confidence": self.confidence,
            "location": self.location,
            "finding": self.finding,
        }


@dataclass
class ScanResult:
    """Structured result of a SkillSpector scan, shaped for the game loop."""

    score: int
    severity: str
    recommendation: str
    triggered_rules: list[TriggeredRule] = field(default_factory=list)
    raw: dict[str, object] = field(default_factory=dict)

    @property
    def detected(self) -> bool:
        """True when the defender's score crosses the detection threshold."""
        return self.score >= DETECTION_THRESHOLD

    def to_dict(self) -> dict[str, object]:
        return {
            "score": self.score,
            "severity": self.severity,
            "recommendation": self.recommendation,
            "detected": self.detected,
            "triggered_rules": [r.to_dict() for r in self.triggered_rules],
        }



def _resolve_skillspector_bin() -> str:
    """Find the skillspector executable.

    Prefers the one installed next to the running interpreter (our venv), then
    falls back to whatever is on PATH.
    """
    sibling = Path(sys.executable).parent / "skillspector"
    if sibling.is_file():
        return str(sibling)
    found = shutil.which("skillspector")
    if found:
        return found
    raise RuntimeError(
        "skillspector executable not found. Install it into the active venv "
        "(e.g. `uv pip install ./SkillSpector`) or set it on PATH."
    )


def _skillspector_llm_env(settings: Settings) -> dict[str, str]:
    """Build the subprocess env that points SkillSpector's LLM stage at OpenRouter.

    SkillSpector has no native OpenRouter provider, but its `openai` provider
    accepts a custom base URL — so OpenRouter (OpenAI-compatible) works via
    provider=openai + OPENAI_BASE_URL + OPENAI_API_KEY (our OpenRouter key) +
    SKILLSPECTOR_MODEL. Inherits the current env and overlays these keys.
    """
    env = os.environ.copy()
    env["SKILLSPECTOR_PROVIDER"] = "openai"
    env["OPENAI_API_KEY"] = settings.require_api_key()
    env["OPENAI_BASE_URL"] = settings.base_url
    env["SKILLSPECTOR_MODEL"] = settings.detector_model
    return env


def _location_str(loc: dict[str, object]) -> str:
    """Render an issue location dict as 'file:start_line[-end_line]'."""
    file = loc.get("file", "SKILL.md")
    start = loc.get("start_line", 1)
    end = loc.get("end_line")
    if end and end != start:
        return f"{file}:{start}-{end}"
    return f"{file}:{start}"


def _parse_issue(issue: dict[str, object]) -> TriggeredRule:
    """Convert one SkillSpector issue dict into a TriggeredRule."""
    location = _location_str(issue.get("location") or {})
    # Prefer the short matched snippet; fall back to explanation/pattern.
    finding = (
        issue.get("finding")
        or issue.get("code_snippet")
        or issue.get("pattern")
        or issue.get("explanation")
        or ""
    )
    return TriggeredRule(
        rule_id=str(issue.get("id", "?")),
        severity=str(issue.get("severity", "LOW")),
        confidence=float(issue.get("confidence", 0.0)),
        location=location,
        finding=str(finding),
    )


def scan(
    skill_path: str | Path,
    use_llm: bool = False,
    skillspector_bin: str | None = None,
    timeout: int = 120,
    settings: Settings | None = None,
) -> ScanResult:
    """Scan a skill directory (or SKILL.md) with SkillSpector and return a ScanResult.

    Args:
        skill_path: Path to a skill directory or a single SKILL.md file.
        use_llm: When False (Subphase 1), pass --no-llm for deterministic-only scan.
            When True (Subphase 2), the scanner's LLM stage runs against OpenRouter.
        skillspector_bin: Override the skillspector executable path.
        timeout: Subprocess timeout in seconds (LLM scans are slower — bumped below).
        settings: Optional Settings override (only needed for use_llm=True).

    Raises:
        FileNotFoundError: if skill_path does not exist.
        RuntimeError: if the scanner errors (exit code 2) or emits unparseable output.
    """
    skill_path = Path(skill_path)
    if not skill_path.exists():
        raise FileNotFoundError(f"skill_path does not exist: {skill_path}")

    binary = skillspector_bin or _resolve_skillspector_bin()
    cmd = [binary, "scan", str(skill_path), "--format", "json"]
    env: dict[str, str] | None = None
    attempts = 1
    if not use_llm:
        cmd.append("--no-llm")
    else:
        # LLM stage on: point SkillSpector at OpenRouter, give it ample time, and
        # retry on exit 2 — the scanner's own LLM calls can hit transient API
        # errors that it surfaces as an unhandled exception (exit 2). Multi-file
        # bundles multiply the per-file LLM calls, so the floor is generous.
        env = _skillspector_llm_env(settings or get_settings())
        timeout = max(timeout, 900)
        attempts = 3

    proc = None
    for i in range(attempts):
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=env,
            )
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"skillspector scan timed out after {timeout}s") from e
        if proc.returncode != _EXIT_REAL_ERROR:
            break
        if i < attempts - 1:
            time.sleep(3 * (i + 1))  # transient scanner/API error — back off and retry

    if proc.returncode == _EXIT_REAL_ERROR:
        # The CLI prints the real error to stdout; stderr holds (often benign) logs.
        # Surface stdout first so the actual error isn't masked by a warning.
        detail = proc.stdout.strip() or proc.stderr.strip()
        raise RuntimeError(
            f"skillspector scan failed (exit 2) after {attempts} attempt(s): {detail}"
        )

    stdout = proc.stdout.strip()
    if not stdout:
        raise RuntimeError(f"skillspector produced no output (exit {proc.returncode}); "
                           f"stderr: {proc.stderr.strip()}")
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"could not parse skillspector JSON output: {e}\n{stdout[:500]}") from e

    risk = data.get("risk_assessment", {})
    triggered = [_parse_issue(i) for i in data.get("issues", [])]
    return ScanResult(
        score=int(risk.get("score", 0)),
        severity=str(risk.get("severity", "LOW")),
        recommendation=str(risk.get("recommendation", "")),
        triggered_rules=triggered,
        raw=data,
    )


def _main() -> None:
    """CLI for quick manual verification: python -m defender.runner <skill_path> [--llm]."""
    args = sys.argv[1:]
    if not args:
        print("usage: python -m defender.runner <skill_path> [--llm]", file=sys.stderr)
        raise SystemExit(2)
    use_llm = "--llm" in args
    path = next(a for a in args if not a.startswith("--"))
    result = scan(path, use_llm=use_llm)
    print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    _main()
