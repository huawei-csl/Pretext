"""Shared similarity backend for all analysis layers.

One place that decides HOW two lesson texts are compared, so every metric — coverage,
coupling, lever-matching (novelty/decay/promotions/plasticity), born→fired — uses the
same notion of "similar" and the same tunable threshold.

Backends (auto-selected, best first):

- ``"embedding"`` — local sentence-transformer (``all-MiniLM-L6-v2``, pinned), cosine
  similarity. Preferred: semantic ("never modifies files" ≈ "read-only"), reproducible.
- ``"difflib"`` — zero-dependency ``SequenceMatcher`` ratio (surface/lexical). Always
  available, so the analysis never blocks on the heavy install. Chosen as fallback.

**Threshold τ** — the knob that decides when two lessons count as "the same" / "covered".
It is BACKEND-SPECIFIC because the scales differ: two differently-phrased sentences about
the same mechanism score ~0.6 on difflib but only ~0.4 on MiniLM cosine. One global number
would make embedding coverage look artificially empty. ``DEFAULT_TAU`` holds the per-backend
defaults; every analysis entry point takes an optional ``tau`` to OVERRIDE it (sweep it to
sharpen the informed-vs-blind separation: too low → everything matches and the conditions
blur; too high → nothing matches and all signal vanishes). ``resolve_tau`` applies the rule:
explicit override wins, else the backend default.
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

# Pinned model — see gan-eval-plan (reproducibility: API models drift server-side).
_EMBED_MODEL = "all-MiniLM-L6-v2"

# Per-backend default match threshold (see module docstring). Override per call via `tau`.
DEFAULT_TAU = {"difflib": 0.60, "embedding": 0.40}


@dataclass
class _Backend:
    name: str  # "embedding" | "difflib"
    _model: object | None = None
    _np: object | None = None

    @property
    def tau(self) -> float:
        """The backend's DEFAULT threshold (use resolve_tau for an override)."""
        return DEFAULT_TAU[self.name]

    def matrix(self, rows: list[str], cols: list[str]) -> list[list[float]]:
        """Pairwise similarity grid, values in [0, 1]."""
        if not rows or not cols:
            return [[0.0] * len(cols) for _ in rows]
        if self.name == "embedding":
            ra = self._encode(rows)
            ca = self._encode(cols)
            # cosine in [-1,1]; clamp negatives to 0 so it shares difflib's [0,1] scale
            sim = ra @ ca.T
            return [[float(max(0.0, v)) for v in row] for row in sim]
        return [[SequenceMatcher(None, r, c).ratio() for c in cols] for r in rows]

    def sim(self, a: str, b: str) -> float:
        """Similarity of a single pair, in [0, 1]."""
        return self.matrix([a], [b])[0][0]

    def _encode(self, texts: list[str]):
        np = self._np
        vecs = self._model.encode(texts, normalize_embeddings=True)
        return np.asarray(vecs, dtype="float32")


@lru_cache(maxsize=1)
def get_backend(prefer_embedding: bool = True) -> _Backend:
    """Return the best available similarity backend (cached).

    ``prefer_embedding=False`` forces difflib (useful for reproducible, model-free runs)."""
    if prefer_embedding:
        try:
            import numpy as np
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(_EMBED_MODEL)
            return _Backend("embedding", _model=model, _np=np)
        except Exception:
            pass
    return _Backend("difflib")


def resolve_tau(backend_name: str, tau: float | None = None) -> float:
    """The effective threshold: explicit ``tau`` override wins, else the backend default."""
    return tau if tau is not None else DEFAULT_TAU.get(backend_name, 0.6)


def parse_backend_args(args: list[str]) -> tuple[list[str], float | None, bool]:
    """Strip ``--tau T`` and ``--difflib`` from an argv list (shared by the analysis CLIs).

    Returns ``(remaining_args, tau, prefer_embedding)``."""
    tau, prefer_embedding = None, True
    if "--tau" in args:
        i = args.index("--tau")
        tau = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    if "--difflib" in args:
        prefer_embedding = False
        args = [a for a in args if a != "--difflib"]
    return args, tau, prefer_embedding
