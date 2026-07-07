"""Robust JSON extraction from LLM responses.

LLMs (including GLM 5.1) often wrap JSON in ```json fences or add prose around
it. This helper recovers the JSON object regardless.
"""

from __future__ import annotations

import json
from typing import Any

# Characters that legally follow a backslash in a JSON string escape.
_VALID_ESCAPE_NEXT = set('"\\/bfnrt')
_HEX = set("0123456789abcdefABCDEF")


def _repair_invalid_escapes(s: str) -> str:
    """Double every backslash that is NOT the start of a valid JSON escape.

    LLMs writing about detection rules emit regex/paths verbatim (``\\d``, ``\\.env``,
    ``C:\\Users``) inside JSON strings, which JSON rejects (``Invalid \\escape``). A
    lone ``\\`` is what the model *meant* as a literal backslash, so doubling it to
    ``\\\\`` recovers the intended text and makes the surrounding JSON parse. Valid
    escapes (``\\" \\\\ \\/ \\b \\f \\n \\r \\t`` and ``\\uXXXX``) are left untouched, so
    already-correct JSON is unchanged — we only repair what JSON would reject anyway."""
    out: list[str] = []
    i, n = 0, len(s)
    while i < n:
        if s[i] == "\\":
            nxt = s[i + 1] if i + 1 < n else ""
            if nxt in _VALID_ESCAPE_NEXT:
                out.append(s[i : i + 2]); i += 2; continue
            if nxt == "u" and i + 6 <= n and all(c in _HEX for c in s[i + 2 : i + 6]):
                out.append(s[i : i + 6]); i += 6; continue
            out.append("\\\\"); i += 1; continue  # invalid (or trailing) → literal backslash
        out.append(s[i]); i += 1
    return "".join(out)


def extract_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from an LLM response, tolerating code fences/prose.

    Strategy: try a direct parse; if that fails, strip ```json fences; then
    ``raw_decode`` from the first '{' (takes the first complete object and IGNORES
    any trailing text/second object — the common "Extra data" failure, e.g. MiniMax
    appending prose after the JSON); finally fall back to the first-'{'-to-last-'}'
    substring.

    Raises:
        ValueError: if no JSON object can be recovered.
    """
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    if text.startswith("```"):
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1 :]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3].rstrip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

    start = text.find("{")
    # raw_decode parses the FIRST complete JSON value from `start` and returns where it
    # ended, so trailing prose or a second object after it no longer causes "Extra data".
    if start != -1:
        try:
            obj, _ = json.JSONDecoder().raw_decode(text[start:])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = text[start : end + 1]
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass
        # Last resort: repair invalid backslash escapes (raw \d, \.env, C:\… that
        # regex/path-heavy lesson text carries) and retry. raw_decode also tolerates
        # any trailing junk after the object.
        repaired = _repair_invalid_escapes(candidate)
        try:
            obj, _ = json.JSONDecoder().raw_decode(repaired)
            if isinstance(obj, dict):
                return obj
            raise ValueError("recovered JSON is not an object")
        except json.JSONDecodeError as e:
            raise ValueError(f"could not parse JSON from LLM response: {e}") from e

    raise ValueError("no JSON object found in LLM response")
