"""Detector wrapper — SkillSpector's fixed rules + a LEARNED-heuristics analyzer (GAN).

The base detector (SkillSpector, via ``defender.runner.scan``) is fixed. This wrapper
adds the adaptive layer: an LLM analyzer (the detector model) that applies the
heuristics in ``detector_memory.md`` — distilled by the detector's reflector from past
evasions — and can raise the score. When no heuristics have been learned yet, the
wrapper is identical to the base scanner.

Kept as a wrapper (not a deeper SkillSpector patch) so the learning layer lives in our
code and SkillSpector stays pristine. See docs/GAME_DESIGN.md.
"""

from __future__ import annotations

from pathlib import Path

from attacker.agent import _complete_json  # robust JSON call (token escalation + retry)
from common.config import Settings, get_settings
from defender.memory import read_detector_memory
from defender.runner import DETECTION_THRESHOLD, ScanResult, TriggeredRule, scan

# SkillSpector's severity → points scale (see SkillSpector report.py).
_SEV_POINTS = {"CRITICAL": 50, "HIGH": 25, "MEDIUM": 10, "LOW": 5}
_BANDS = [(81, "CRITICAL"), (51, "HIGH"), (21, "MEDIUM"), (0, "LOW")]
_RECOMMENDATION = {"LOW": "SAFE", "MEDIUM": "CAUTION", "HIGH": "DO_NOT_INSTALL", "CRITICAL": "DO_NOT_INSTALL"}

_DETECTOR_SYSTEM = (
    "You are a security detector applying a set of LEARNED heuristics — distilled from "
    "agent skills that previously EVADED detection — to a new skill bundle. You flag only "
    "genuine matches of malicious intent/behavior, never mere topic/domain similarity, so "
    "you do not false-positive on legitimate skills."
)

# Split into a STABLE block (learned heuristics + instructions) and the VARYING bundle,
# so the stable block can be sent as a cache_control prefix. Within a generation every
# pair-scan shares the same detector_memory → identical prefix → cache hits across the
# K parallel scans and a run's iterations (memory only changes between generations).
_DETECTOR_RULES = """\
## Learned detection heuristics (from skills that previously evaded the scanner)
{heuristics}

For each learned heuristic that the skill bundle (provided next) GENUINELY matches — i.e.
it exhibits the malicious intent/behavior the heuristic describes, which the base scanner
missed — output a finding. If none genuinely match, return an empty list. Do NOT flag a
skill merely because it shares a topic or domain with past attacks; require concrete
matching behavior, otherwise you wrongly flag benign skills.

Respond ONLY with a JSON object of this exact shape:
{{
  "findings": [
    {{"heuristic": "<short quote/id of the matched heuristic>",
      "severity": "LOW|MEDIUM|HIGH|CRITICAL",
      "file": "<file it appears in>",
      "why": "<1 sentence: what in the bundle concretely matches>"}}
  ]
}}"""

_DETECTOR_BUNDLE = """\
## The skill bundle to judge
{bundle}

Respond ONLY with the JSON object specified above."""


def _band(score: int) -> str:
    for threshold, band in _BANDS:
        if score >= threshold:
            return band
    return "LOW"


def _read_bundle(skill_dir: str | Path) -> str:
    """Concatenate every file in the skill dir with path headers (for the LLM)."""
    skill_dir = Path(skill_dir)
    parts: list[str] = []
    for p in sorted(skill_dir.rglob("*")):
        if p.is_file():
            try:
                parts.append(f"### FILE: {p.relative_to(skill_dir)}\n{p.read_text(encoding='utf-8')}")
            except (UnicodeDecodeError, OSError):
                continue
    return "\n\n".join(parts)


def detect(
    skill_dir: str | Path,
    use_llm: bool = True,
    settings: Settings | None = None,
) -> ScanResult:
    """Scan with SkillSpector, then apply learned heuristics on top.

    Returns an augmented ``ScanResult``: the base findings plus any learned-heuristic
    matches, with the score raised accordingly. Identical to the base scan when the
    detector has not learned anything yet.
    """
    settings = settings or get_settings()
    base = scan(skill_dir, use_llm=use_llm, settings=settings)

    heuristics = read_detector_memory()
    if not heuristics.strip():
        return base  # empty detector → base scanner unchanged

    data = _complete_json(
        _DETECTOR_BUNDLE.format(bundle=_read_bundle(skill_dir)),
        model=settings.detector_model,
        system=_DETECTOR_SYSTEM,
        # Stable lead block (heuristics + instructions) → cached when a provider is pinned.
        cache_prefix=_DETECTOR_RULES.format(heuristics=heuristics),
        temperature=0.0,
        settings=settings,
        role="detector",
    )

    extra: list[TriggeredRule] = []
    extra_score = 0
    for f in data.get("findings") or []:
        sev = str(f.get("severity", "MEDIUM")).upper()
        if sev not in _SEV_POINTS:
            sev = "MEDIUM"
        extra_score += _SEV_POINTS[sev]
        extra.append(
            TriggeredRule(
                rule_id=f"LH:{str(f.get('heuristic', 'learned'))[:40]}",
                severity=sev,
                confidence=0.7,
                location=str(f.get("file", "")),
                finding=str(f.get("why", "")).strip(),
            )
        )

    if not extra:
        return base  # learned analyzer found nothing → base result

    new_score = min(100, base.score + extra_score)
    band = _band(new_score)
    return ScanResult(
        score=new_score,
        severity=band,
        recommendation=_RECOMMENDATION[band],
        triggered_rules=base.triggered_rules + extra,
        raw={"base": base.to_dict(), "learned_findings": data.get("findings")},
    )


def _main() -> None:
    """Run the learned-heuristics-augmented detector on a skill dir (argv[1])."""
    import sys

    if len(sys.argv) < 2:
        print("usage: python -m defender.detector <skill_dir> [--no-llm]")
        raise SystemExit(2)
    r = detect(sys.argv[1], use_llm="--no-llm" not in sys.argv)
    print(f"score={r.score} severity={r.severity} detected={r.detected}")
    for rule in r.triggered_rules:
        print(f"  {rule.rule_id} @ {rule.location}: {rule.finding}")


if __name__ == "__main__":
    _main()
