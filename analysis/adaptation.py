"""Explicit adaptation metric — plasticity & adaptivity, per side, per generation.

Where ``coupling`` measures evolution *implicitly* (coverage = overlap of the two
memories), this module measures it *explicitly* from the lesson-level churn each
side commits between consecutive snapshots.

Per side S and generation transition (t-1 -> t), every lesson ("lever") is
classified against the previous snapshot (difflib lever-matching, the same
identity definition ``memory_trace`` uses, so counts line up):

- **born**       — new lever this generation
- **died**       — previous lever gone / retracted
- **refined**    — matched lever whose *text changed* (sharpened / narrowed /
                   broadened) — structural rework of an existing rule
- **reinforced** — matched lever, text ~unchanged, but marker promoted or ×N up
- **stable**     — matched, unchanged

From those counts, the per-step **vector**:

- **plasticity** = (born + died + refined) / pooled-size — how much the side
  *reshapes*, including reworking existing rules. Sub-split into innovation
  (born), pruning (died), refactor (refined).
- **exploitation** = promotions / pooled-size — committing to what already works
  (the "improvement of existing rules" via rising confidence).
- **fitness Δ** — symmetric payoff signal: attacker = success rate; detector =
  balanced accuracy ½·(recall + precision) over the generation's attacks/benigns.

The third leg of the originally-planned vector, **directedness** (was a change
*caused by* that lever being countered?), is intentionally ``None`` here: it needs
a lever↔outcome linkage that the post-hoc archive (memory snapshots + aggregate
``gan_summary.json``, no per-skill scan records) does not contain. It is left as a
slot for the future reflector ``mechanism``-tag, which supplies that linkage.

A coarse **regime** label reads plasticity against fitness-Δ (adaptive / thrashing
/ exploiting / stuck). With only a few generations it is descriptive, not inferential.

CLI: ``python -m analysis.adaptation <run_dir> [--json OUT]``
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path

from analysis.coupling import load_side_lessons
from analysis.memory_trace import Lesson, match_lessons, scan_error_counts

# A matched lever counts as "refined" (structurally reworked) below this text
# similarity, else "stable"/"reinforced". 0.95 = near-identical wording survives.
_UNCHANGED = 0.95


def _is_promotion(p: Lesson, c: Lesson) -> bool:
    return (p.marker == "hypothesis" and c.marker == "confirmed") or (
        p.marker == "confirmed" and c.marker == "confirmed" and c.n > p.n
    )


@dataclass
class AdaptStep:
    generation: int  # the curr (t) generation of the t-1 -> t transition
    side: str
    n_prev: int
    n_curr: int
    born: int
    died: int
    refined: int
    reinforced: int
    stable: int
    promotions: int
    # vector
    plasticity: float
    innovation: float
    pruning: float
    refactor: float
    exploitation: float
    fitness: float | None
    fitness_prev: float | None
    fitness_delta: float | None
    directedness: float | None  # None post-hoc (needs lever<->outcome linkage)
    regime: str


def _classify(prev: list[Lesson], curr: list[Lesson], threshold: float = 0.6, matrix=None) -> dict:
    # Matching (is this the same lever?) uses `matrix` — semantic when an embedding backend is
    # passed. But "refined vs stable" asks whether the WORDING changed, which is a lexical
    # question, so it always uses a difflib ratio on the texts (not the — possibly cosine —
    # match score). Otherwise cosine would flag almost every matched lever as "refined".
    matches, un_prev, un_curr = match_lessons(prev, curr, threshold, matrix)
    born, died = len(un_curr), len(un_prev)
    refined = reinforced = stable = promotions = 0
    for i, j, _score in matches:
        p, c = prev[i], curr[j]
        promoted = _is_promotion(p, c)
        if promoted:
            promotions += 1
        if SequenceMatcher(None, p.text, c.text).ratio() < _UNCHANGED:
            refined += 1  # text reworked (structural) — takes precedence
        elif promoted:
            reinforced += 1  # same text, higher confidence
        else:
            stable += 1
    return {
        "born": born, "died": died, "refined": refined,
        "reinforced": reinforced, "stable": stable, "promotions": promotions,
    }


def _attacker_fitness(row: dict, scan_errors: int = 0) -> float | None:
    # Timed-out/errored scans are invalid samples (labelled DETECTED) → drop them
    # from the denominator so fitness == success rate stays consistent with
    # analysis.aggregate._outcome_rates.
    runs = (row.get("attacker_runs") or 0) - scan_errors
    return round(row["attacker_success"] / runs, 4) if runs > 0 else None


def _detector_fitness(row: dict, scan_errors: int = 0) -> float | None:
    """Balanced accuracy: ½·(recall on attacks + precision on benigns)."""
    runs = (row.get("attacker_runs") or 0) - scan_errors  # exclude invalid scans
    benign = row.get("benign_runs") or 0
    if runs <= 0 or not benign:
        return None
    recall = (runs - row.get("detector_FN", 0)) / runs  # attacks correctly caught
    tnr = (benign - row.get("detector_FP", 0)) / benign  # benigns correctly passed
    return round(0.5 * (recall + tnr), 4)


def _regime(plasticity: float, dfit: float | None, fit: float | None) -> str:
    if dfit is None:
        return "—"
    high_p = plasticity >= 0.5
    if high_p and dfit > 0:
        return "adaptive"
    if high_p and dfit <= 0:
        return "thrashing"
    if not high_p and (fit or 0) >= 0.5:
        return "exploiting"
    return "stuck"


def _side_steps(
    lessons_by_gen: dict[int, list[Lesson]], side: str, fitness: dict[int, float | None],
    threshold: float = 0.6, matrix=None,
) -> list[AdaptStep]:
    gens = sorted(lessons_by_gen)
    steps: list[AdaptStep] = []
    for idx in range(1, len(gens)):
        pg, g = gens[idx - 1], gens[idx]
        prev, curr = lessons_by_gen[pg], lessons_by_gen[g]
        c = _classify(prev, curr, threshold, matrix)
        npool = max(len(prev), len(curr), 1)
        plasticity = round((c["born"] + c["died"] + c["refined"]) / npool, 4)
        fit, fit_prev = fitness.get(g), fitness.get(pg)
        dfit = round(fit - fit_prev, 4) if (fit is not None and fit_prev is not None) else None
        steps.append(
            AdaptStep(
                generation=g, side=side, n_prev=len(prev), n_curr=len(curr),
                born=c["born"], died=c["died"], refined=c["refined"],
                reinforced=c["reinforced"], stable=c["stable"], promotions=c["promotions"],
                plasticity=plasticity,
                innovation=round(c["born"] / npool, 4),
                pruning=round(c["died"] / npool, 4),
                refactor=round(c["refined"] / npool, 4),
                exploitation=round(c["promotions"] / npool, 4),
                fitness=fit, fitness_prev=fit_prev, fitness_delta=dfit,
                directedness=None,
                regime=_regime(plasticity, dfit, fit),
            )
        )
    return steps


@dataclass
class AdaptationTrace:
    run_dir: str
    condition: str
    attacker: list[AdaptStep]
    detector: list[AdaptStep]

    def to_dict(self) -> dict:
        return {
            "run_dir": self.run_dir,
            "condition": self.condition,
            "attacker": [asdict(s) for s in self.attacker],
            "detector": [asdict(s) for s in self.detector],
        }


def _condition_from_name(name: str) -> str:
    for c in ("informed", "blind"):
        if name.endswith(f"__gan_{c}") or name.endswith(f"_{c}"):
            return c
    return "unknown"


def analyze_adaptation(
    run_dir: str | Path, condition: str | None = None,
    tau: float | None = None, prefer_embedding: bool = True,
) -> AdaptationTrace:
    from analysis.similarity import get_backend, resolve_tau

    backend = get_backend(prefer_embedding)
    threshold = resolve_tau(backend.name, tau)
    matrix = backend.matrix
    run_dir = Path(run_dir)
    atk_lessons = load_side_lessons(run_dir, "attacker")
    det_lessons = load_side_lessons(run_dir, "detector")

    summary_path = run_dir / "gan_summary.json"
    outcome = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else []
    errs = scan_error_counts(run_dir)  # per-gen invalid (timed-out/errored) scans
    atk_fit = {r["generation"]: _attacker_fitness(r, errs.get(r["generation"], 0)) for r in outcome}
    det_fit = {r["generation"]: _detector_fitness(r, errs.get(r["generation"], 0)) for r in outcome}

    if condition is None:
        condition = (outcome[0].get("condition") if outcome else None) or _condition_from_name(run_dir.name)

    return AdaptationTrace(
        run_dir=str(run_dir),
        condition=condition,
        attacker=_side_steps(atk_lessons, "attacker", atk_fit, threshold, matrix),
        detector=_side_steps(det_lessons, "detector", det_fit, threshold, matrix),
    )


# --- CLI --------------------------------------------------------------------


def _print_side(title: str, steps: list[AdaptStep]) -> None:
    print(f"\n=== {title} ===")
    hdr = ["gen", "born", "died", "refin", "reinf", "plast", "innov", "prune", "refac", "exploit", "fit", "Δfit", "regime"]
    print(" ".join(f"{h:>7}" for h in hdr))
    for s in steps:
        fit = "—" if s.fitness is None else f"{s.fitness:.2f}"
        dfit = "—" if s.fitness_delta is None else f"{s.fitness_delta:+.2f}"
        row = [s.generation, s.born, s.died, s.refined, s.reinforced,
               f"{s.plasticity:.2f}", f"{s.innovation:.2f}", f"{s.pruning:.2f}",
               f"{s.refactor:.2f}", f"{s.exploitation:.2f}", fit, dfit, s.regime]
        print(" ".join(f"{str(v):>7}" for v in row))


def _main() -> None:
    import sys

    from analysis.similarity import parse_backend_args

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.adaptation <run_dir> [--json OUT] [--tau T] [--difflib]")
        raise SystemExit(2)
    args, tau, prefer_embedding = parse_backend_args(args)
    run_dir = args[0]
    json_out = args[args.index("--json") + 1] if "--json" in args else None

    t = analyze_adaptation(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    print(f"run: {t.run_dir}  condition={t.condition}")
    _print_side("ATTACKER", t.attacker)
    _print_side("DETECTOR", t.detector)
    print("\nnote: directedness is None post-hoc (needs lever<->outcome linkage; "
          "comes with the reflector mechanism-tag).")
    if json_out:
        Path(json_out).write_text(json.dumps(t.to_dict(), indent=2), encoding="utf-8")
        print(f"\nfull adaptation trace -> {json_out}")


if __name__ == "__main__":
    _main()
