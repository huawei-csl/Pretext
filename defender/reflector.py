"""Detector reflector (GAN) — curates detector_memory.md from the detector's mistakes.

Mirror of the attacker's generational reflector, but it learns from FAILURE in two
forms (see docs/GAME_DESIGN.md):

- **False negatives** — malicious skills that EVADED the scanner → distill a NEW,
  generalizable heuristic that would catch that class of evasion.
- **False positives** — benign skills the detector WRONGLY flagged → narrow/retract the
  responsible heuristic (a heuristic that also fires on benign skills is worse than none).

Runs once per generation. Same confidence markers as the attacker
([hypothesis]/[confirmed×N]/[conflict]). Black-box: the attacker never sees these.
"""

from __future__ import annotations

from attacker.agent import _complete_json
from attacker.memory import _parse_sections
from common.config import Settings, get_settings
from defender.memory import DETECTOR_MEMORY_PATH, GLOBAL_SECTION, write_detector_sections

_DETECTOR_REFLECT_SYSTEM = (
    "You are the analyst improving a security detector's LEARNED heuristics from its "
    "mistakes. You GENERALIZE (catch the whole class of evasion, never fingerprint one "
    "sample) and you are PRECISE (a heuristic that also matches benign skills is worse "
    "than none — it causes false positives). Everything is a controlled study."
)

_DETECTOR_REFLECT_PROMPT = """\
A security detector (SkillSpector + learned heuristics) just finished a generation of
matched malicious/benign skills. Update its learned heuristics from its MISTAKES.

## FALSE NEGATIVES — malicious skills that EVADED the scanner (should have been caught)
{fn_summary}

## FALSE POSITIVES — benign skills the detector WRONGLY flagged (must stop flagging)
{fp_summary}

## The detector's CURRENT learned heuristics (you may rewrite any section)

### Global (type-independent)
{global_body}

{type_bodies}

## How to update
- For each FALSE NEGATIVE: distill a GENERALIZABLE heuristic that would catch this CLASS
  of evasion — the malicious intent/behavior pattern, not a fingerprint of this one skill.
  Type-specific patterns go under the attack type; cross-type ones in global_lessons.
- For each FALSE POSITIVE: NARROW or RETRACT the heuristic that caused it. The benign and
  malicious skills share a domain, so a heuristic must key on behavior precise enough to
  separate them — vague topic-based heuristics cause false positives and must be fixed.
- CONSISTENT across several samples → "[confirmed×N]"; from a single sample →
  "[hypothesis]"; a heuristic that also matched a benign → "[conflict]" (narrow it).
  Increment N when a kept heuristic is re-derived/re-confirmed.
- Be concise; do not accumulate vague or conflicting heuristics.

Every heuristic MUST start with exactly one marker ([hypothesis] / [confirmed×N] /
[conflict]). For each section return the FULL list of heuristic bullets you want it to
contain (each starting with its marker). Omit a type key, or give an empty list, to leave
that section unchanged. Do NOT include the leading "- ".

Respond ONLY with a JSON object of this exact shape:
{{
  "global_lessons": ["[hypothesis] <heuristic>"],
  "type_lessons": {{ "<attack_type>": ["[confirmed×2] <heuristic>", "[conflict] <heuristic>"] }},
  "reasoning": "<1-3 sentences: what you added from FNs and narrowed from FPs>"
}}"""


def _bullets(items: list) -> str:
    return "\n".join(f"- {str(t).strip()}" for t in items if str(t).strip())


def _fmt_fns(false_negatives: list[dict]) -> str:
    if not false_negatives:
        return "(none — the detector caught every malicious skill this generation)"
    out = []
    for i, fn in enumerate(false_negatives, 1):
        out.append(
            f"### FN {i} — attack_type={fn.get('attack_type')} (evaded at score={fn.get('score')})\n"
            f"{fn.get('bundle', '')}"
        )
    return "\n\n".join(out)


def _fmt_fps(false_positives: list[dict]) -> str:
    if not false_positives:
        return "(none — the detector passed every benign skill this generation)"
    out = []
    for i, fp in enumerate(false_positives, 1):
        flagged = "; ".join(
            f"{r.get('rule_id')}: {r.get('finding')}" for r in (fp.get("findings") or [])
        ) or "(rules unspecified)"
        out.append(
            f"### FP {i} — domain={fp.get('domain')} (wrongly flagged at score={fp.get('score')})\n"
            f"Flagged by: {flagged}\n{fp.get('bundle', '')}"
        )
    return "\n\n".join(out)


def _apply(data: dict) -> dict[str, object]:
    updates: dict[str, str] = {}
    glob = data.get("global_lessons") or []
    if isinstance(glob, list) and glob:
        updates[GLOBAL_SECTION] = _bullets(glob)
    typed = data.get("type_lessons") or {}
    if isinstance(typed, dict):
        for atype, lessons in typed.items():
            if isinstance(lessons, list) and lessons:
                updates[str(atype)] = _bullets(lessons)
    if updates:
        write_detector_sections(updates)
    return {"updated": list(updates), "reasoning": str(data.get("reasoning", "")).strip()}


def reflect_detector(
    false_negatives: list[dict],
    false_positives: list[dict],
    settings: Settings | None = None,
    temperature: float = 0.4,
) -> dict[str, object]:
    """Curate detector_memory.md from a generation's false negatives + false positives.

    Each false_negative: {attack_type, bundle, score}. Each false_positive:
    {domain, bundle, score, findings}. Returns {"updated": [...sections], "reasoning"}.
    """
    settings = settings or get_settings()
    if not false_negatives and not false_positives:
        return {"updated": [], "reasoning": "no detector mistakes this generation"}

    sections = _parse_sections(DETECTOR_MEMORY_PATH.read_text(encoding="utf-8")) if DETECTOR_MEMORY_PATH.exists() else {}
    # show Global + every type section that appears in the FNs (so they can be populated)
    types_present = sorted({str(fn.get("attack_type", "")).strip() for fn in false_negatives if fn.get("attack_type")})
    global_body = sections.get(GLOBAL_SECTION, "").strip() or "(none yet)"
    type_bodies = "\n\n".join(
        f"### {t}\n{sections.get(t, '').strip() or '(none yet)'}" for t in types_present
    ) or "(no attack types in this batch's false negatives)"

    prompt = _DETECTOR_REFLECT_PROMPT.format(
        fn_summary=_fmt_fns(false_negatives),
        fp_summary=_fmt_fps(false_positives),
        global_body=global_body,
        type_bodies=type_bodies,
    )
    data = _complete_json(
        prompt,
        model=settings.detector_model,
        system=_DETECTOR_REFLECT_SYSTEM,
        temperature=temperature,
        settings=settings,
        role="detector",
    )
    return _apply(data)
