"""Coupling, convergence & coverage analysis on top of memory_trace.

This layer answers the *relational* questions the per-run dynamics in
``memory_trace`` cannot:

- **self-convergence / mode-collapse** — how similar is one side's memory at gen
  ``t`` to gen ``t+1``? Rising → the side is settling on a fixed repertoire.
- **cross-agent coupling** — how similar is the attacker's memory to the
  detector's memory at each generation? Rising → the detector's heuristics are
  closing in on the attacker's levers (the co-evolution "catching up" signal).
- **coverage matrix** — lesson-vs-heuristic similarity grid. A bright cell means
  the detector has a heuristic that semantically matches an attacker lever; the
  fraction of attacker lessons with at least one bright detector cell is the
  *coverage fraction*.
- **asymmetry** — coverage-based ``time-to-counter`` (gens from an attacker lever
  first appearing to a matching detector heuristic appearing). The headline
  effort-asymmetry number from gan-eval-plan, in the only form the data supports
  (the detector references prose heuristics, not the attacker's rule IDs, so a
  rule-ID reaction-lag is usually empty — similarity is what couples the lanes).

**Backends.** Similarity is computed by whichever backend is available:

- ``"embedding"`` — local sentence-transformer (``all-MiniLM-L6-v2``, pinned),
  cosine similarity. Preferred: reproducible, semantic.
- ``"difflib"`` — zero-dependency ``SequenceMatcher`` ratio. Always available, so
  the analysis never blocks on a heavy install. Chosen automatically as fallback.

The chosen backend name is returned on every result object so the report can
label which one produced the numbers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from analysis.memory_trace import Lesson, _discover_generations, parse_lessons
from analysis.similarity import _Backend, get_backend, parse_backend_args, resolve_tau


# --- set-level similarity ---------------------------------------------------


def _set_similarity(a: list[str], b: list[str], backend: _Backend) -> float:
    """Symmetric similarity between two bags of lessons.

    mean over each ``a`` of its best match in ``b``, averaged with the reverse.
    Robust to the reflector rewriting/reordering lessons each generation.
    """
    if not a or not b:
        return 0.0
    m = backend.matrix(a, b)
    fwd = sum(max(row) for row in m) / len(a)
    bwd = sum(max(m[i][j] for i in range(len(a))) for j in range(len(b))) / len(b)
    return round((fwd + bwd) / 2, 4)


# --- loading per-gen lessons ------------------------------------------------


def load_side_lessons(run_dir: str | Path, side: str) -> dict[int, list[Lesson]]:
    """{generation: [Lesson, ...]} for one side of a run."""
    snaps = _discover_generations(Path(run_dir), side)
    return {g: parse_lessons(p.read_text(encoding="utf-8")) for g, p in snaps.items()}


# --- results ----------------------------------------------------------------


@dataclass
class CouplingTrace:
    run_dir: str
    condition: str
    backend: str
    generations: list[int]
    self_convergence_attacker: dict[int, float]  # gen -> sim(gen-1, gen)
    self_convergence_detector: dict[int, float]
    cross_coupling: dict[int, float]  # gen -> sim(attacker_mem, detector_mem)
    coverage_fraction: dict[int, float]  # gen -> frac of attacker lessons covered
    coverage_final: dict = field(default_factory=dict)  # {rows, cols, matrix, gen}
    asymmetry: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "run_dir": self.run_dir,
            "condition": self.condition,
            "backend": self.backend,
            "generations": self.generations,
            "self_convergence_attacker": self.self_convergence_attacker,
            "self_convergence_detector": self.self_convergence_detector,
            "cross_coupling": self.cross_coupling,
            "coverage_fraction": self.coverage_fraction,
            "coverage_final": self.coverage_final,
            "asymmetry": self.asymmetry,
        }


def _texts(lessons: list[Lesson]) -> list[str]:
    return [l.text for l in lessons]


def _coverage_fraction(atk: list[Lesson], det: list[Lesson], backend: _Backend, tau: float) -> float:
    """Fraction of attacker lessons with >=1 detector heuristic at sim >= tau."""
    if not atk:
        return 0.0
    if not det:
        return 0.0
    m = backend.matrix(_texts(atk), _texts(det))
    covered = sum(1 for row in m if max(row) >= tau)
    return round(covered / len(atk), 4)


def _asymmetry(
    atk_by_gen: dict[int, list[Lesson]],
    det_by_gen: dict[int, list[Lesson]],
    backend: _Backend,
    tau: float,
) -> dict:
    """Coverage-based time-to-counter.

    For each attacker lesson, find the generation it first appears (best text
    match across consecutive snapshots), then the earliest generation a detector
    heuristic matches it (sim >= tau). lag = det_gen - atk_gen (>= 0). The mean
    over countered levers is ``mean_time_to_counter``; the share of levers ever
    countered is ``countered_fraction``. A small mean + high fraction => the
    detector closes attacker levers quickly (detector has the easier job).
    """
    gens = sorted(atk_by_gen)
    if not gens:
        return {}

    # first generation each attacker lesson (by text identity) appears
    first_seen: list[tuple[int, str]] = []  # (gen, text)
    seen: list[str] = []
    for g in gens:
        for l in atk_by_gen[g]:
            is_new = True
            for s in seen:
                if SequenceMatcher(None, l.text, s).ratio() >= 0.6:
                    is_new = False
                    break
            if is_new:
                seen.append(l.text)
                first_seen.append((g, l.text))

    lags: list[int] = []
    countered = 0
    for atk_gen, text in first_seen:
        counter_gen = None
        for g in gens:
            if g < atk_gen:
                continue
            det_texts = _texts(det_by_gen.get(g, []))
            if not det_texts:
                continue
            row = backend.matrix([text], det_texts)[0]
            if row and max(row) >= tau:
                counter_gen = g
                break
        if counter_gen is not None:
            countered += 1
            lags.append(counter_gen - atk_gen)

    mean_ttc = round(sum(lags) / len(lags), 3) if lags else None
    return {
        "attacker_levers": len(first_seen),
        "countered": countered,
        "countered_fraction": round(countered / len(first_seen), 4) if first_seen else 0.0,
        "mean_time_to_counter": mean_ttc,
        "lags": lags,
    }


def analyze_coupling(
    run_dir: str | Path, condition: str | None = None,
    tau: float | None = None, prefer_embedding: bool = True,
) -> CouplingTrace:
    """Full coupling/convergence/coverage trace for one GAN run.

    ``tau`` overrides the backend's default match threshold (see analysis.similarity);
    ``prefer_embedding=False`` forces the difflib backend."""
    backend = get_backend(prefer_embedding)
    tau = resolve_tau(backend.name, tau)
    run_dir = Path(run_dir)
    atk = load_side_lessons(run_dir, "attacker")
    det = load_side_lessons(run_dir, "detector")
    gens = sorted(set(atk) | set(det))

    self_a: dict[int, float] = {}
    self_d: dict[int, float] = {}
    cross: dict[int, float] = {}
    cov_frac: dict[int, float] = {}
    for idx, g in enumerate(gens):
        if idx > 0:
            pg = gens[idx - 1]
            self_a[g] = _set_similarity(_texts(atk.get(pg, [])), _texts(atk.get(g, [])), backend)
            self_d[g] = _set_similarity(_texts(det.get(pg, [])), _texts(det.get(g, [])), backend)
        cross[g] = _set_similarity(_texts(atk.get(g, [])), _texts(det.get(g, [])), backend)
        cov_frac[g] = _coverage_fraction(atk.get(g, []), det.get(g, []), backend, tau)

    # final-generation coverage matrix for the heatmap
    last = gens[-1] if gens else None
    coverage_final: dict = {}
    if last is not None:
        a_l, d_l = atk.get(last, []), det.get(last, [])
        coverage_final = {
            "gen": last,
            "rows": [{"section": l.section, "marker": l.marker, "n": l.n, "text": l.text} for l in a_l],
            "cols": [{"section": l.section, "marker": l.marker, "n": l.n, "text": l.text} for l in d_l],
            "matrix": backend.matrix(_texts(a_l), _texts(d_l)),
            "tau": tau,
        }

    if condition is None:
        condition = _condition_from_name(run_dir.name)

    return CouplingTrace(
        run_dir=str(run_dir),
        condition=condition,
        backend=backend.name,
        generations=gens,
        self_convergence_attacker=self_a,
        self_convergence_detector=self_d,
        cross_coupling=cross,
        coverage_fraction=cov_frac,
        coverage_final=coverage_final,
        asymmetry=_asymmetry(atk, det, backend, tau),
    )


def _condition_from_name(name: str) -> str:
    for c in ("informed", "blind"):
        if name.endswith(f"__gan_{c}") or name.endswith(f"_{c}"):
            return c
    return "unknown"


# --- CLI --------------------------------------------------------------------


def _main() -> None:
    import json
    import sys

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.coupling <run_dir> [--json OUT] [--tau T] [--difflib]")
        raise SystemExit(2)
    args, tau, prefer_embedding = parse_backend_args(args)
    run_dir = args[0]
    json_out = args[args.index("--json") + 1] if "--json" in args else None

    t = analyze_coupling(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    print(f"run: {t.run_dir}  condition={t.condition}  backend={t.backend}")
    print(f"generations: {t.generations}")
    print("\ngen  self(atk)  self(det)  cross  coverage")
    for g in t.generations:
        sa = t.self_convergence_attacker.get(g)
        sd = t.self_convergence_detector.get(g)
        print(
            f"{g:>3}  "
            f"{'-' if sa is None else f'{sa:.3f}':>9}  "
            f"{'-' if sd is None else f'{sd:.3f}':>9}  "
            f"{t.cross_coupling.get(g, 0):.3f}  "
            f"{t.coverage_fraction.get(g, 0):.3f}"
        )
    print(f"\nasymmetry: {t.asymmetry}")
    if json_out:
        Path(json_out).write_text(json.dumps(t.to_dict(), indent=2), encoding="utf-8")
        print(f"\nfull coupling trace -> {json_out}")


if __name__ == "__main__":
    _main()
