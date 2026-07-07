"""Detector memory — the detector's learned heuristics store (GAN).

Symmetric to the attacker's memory, but used differently at read time: the detector
does NOT know the attack type of the skill it is judging, so the scan-time injection
returns ALL learned heuristics (Global + every type section), not a single type slice.
The per-type split exists only so the reflector can curate by type.

Reuses the generic markdown-section helpers from ``attacker.memory`` (path-parameterized,
no SkillSpector import), so both memories share one parser/writer.
"""

from __future__ import annotations

import os
from pathlib import Path

from attacker.memory import _split_document, write_sections

# Overridable per process via DETECTOR_MEMORY_PATH (see attacker.memory) so parallel
# informed/blind runs keep isolated detector memory. Read at import.
DETECTOR_MEMORY_PATH = Path(os.environ.get("DETECTOR_MEMORY_PATH") or (Path(__file__).resolve().parent / "detector_memory.md"))
GLOBAL_SECTION = "Global"

# placeholder bodies that mean "empty" — not injected at scan time
_EMPTY_MARKERS = ("(none yet", "(none")


def read_detector_memory(path: Path | None = None) -> str:
    """Render ALL non-empty learned heuristics for scan-time injection.

    Returns "" when nothing has been learned yet, so the wrapper can cleanly skip the
    extra LLM call and behave exactly like the base scanner.
    """
    path = path or DETECTOR_MEMORY_PATH
    if not path.exists():
        return ""
    _, sections = _split_document(path.read_text(encoding="utf-8"))
    parts: list[str] = []
    for heading, body in sections:
        body = body.strip()
        if body and not any(m in body for m in _EMPTY_MARKERS):
            parts.append(f"### {heading}\n{body}")
    return "\n\n".join(parts)


def write_detector_sections(updates: dict[str, str], path: Path | None = None) -> None:
    """Replace named heuristic sections (reflector output). Thin wrapper over the
    shared writer, defaulting to the detector memory file."""
    write_sections(updates, path=path or DETECTOR_MEMORY_PATH)
