"""Memory-trace analysis — learning dynamics from per-generation memory snapshots.

Entry point: ``load_run_trace(run_dir)`` reads the ``gen0..genN`` attacker/detector
snapshots of one GAN run and returns a ``RunTrace`` with, per side and generation:

- **confidence dynamics** — lesson counts by marker, max confirmation count, total mass
- **cross-generation lesson matching** (difflib, no embeddings) →
  - **novelty** — lessons new this generation
  - **marker-decay** — a previously ``[confirmed×N]`` lesson downgraded to ``[conflict]``
    or dropped (the core signal for the "does an informed attacker discard stale,
    now-countered levers faster?" hypothesis — see gan-eval-plan)
  - **promotions** — hypothesis→confirmed or N increased
- **self-similarity** — a no-embedding text proxy for self-convergence / mode collapse
- **rule vocabulary** — SkillSpector rule IDs each side references, with the generation
  each rule first appears → reaction-lag for rules that appear on both lanes

``gan_summary.json`` is joined in for the outcome curve (attacker success, FN, FP).

CLI: ``python -m analysis.memory_trace <run_dir>`` prints per-side tables and, with
``--json <path>``, dumps the full trace for downstream plotting.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from attacker.memory import _parse_sections


def scan_error_counts(run_dir: Path) -> dict[int, int]:
    """Per-generation count of *attack* runs whose final iteration errored out
    (e.g. ``skillspector scan timed out after 900s`` under LLM-endpoint load).

    Such a run is labelled ``DETECTED`` by the game loop, but a timed-out scan is
    an *invalid sample*, not a real detection. Consumers exclude these from the
    success-rate denominator instead of letting them deflate it. The signal is the
    distinct ``scan_error`` field that game_loop.py writes on the last iteration.
    Benign combos (``ben*``) are skipped — they are not attacker runs."""
    out: dict[int, int] = {}
    for res in Path(run_dir).glob("gen*/*/result.json"):
        if res.parent.name.startswith("ben"):
            continue
        gen_part = next((p for p in res.parts if p.startswith("gen") and p[3:].isdigit()), None)
        if not gen_part:
            continue
        g = int(gen_part[3:])
        try:
            d = json.loads(res.read_text(encoding="utf-8"))
        except Exception:
            continue
        iters = d.get("iterations") or []
        if iters and isinstance(iters[-1], dict) and "scan_error" in iters[-1]:
            out[g] = out.get(g, 0) + 1
    return out


def reflection_failures(run_dir: Path) -> int:
    """Count generations whose reflection failed (memory not updated → that
    generation's learning was lost). Reflection failure is far more damaging than a
    single dropped run, since it skips a whole generation of memory curation.

    Prefers the structured ``reflection_failed`` flag in gan_summary.json; for runs
    whose summary predates that field, falls back to counting the ``reflection FAILED``
    lines the game loop logs to run.log (approximate for old multi-reflector GAN runs,
    exact for Mode A's single reflector)."""
    run_dir = Path(run_dir)
    summ = run_dir / "gan_summary.json"
    if summ.exists():
        try:
            rows = json.loads(summ.read_text(encoding="utf-8"))
            if any(isinstance(r, dict) and "reflection_failed" in r for r in rows):
                return sum(1 for r in rows if r.get("reflection_failed"))
        except Exception:
            pass
    log = run_dir / "run.log"
    if log.exists():
        try:
            return log.read_text(encoding="utf-8", errors="replace").count("reflection FAILED")
        except Exception:
            return 0
    return 0


# --- lesson parsing ---------------------------------------------------------

# A lesson bullet begins with exactly one confidence marker:
#   [hypothesis]  /  [confirmed×N]  (× may be the ascii 'x')  /  [conflict]
_MARKER_RE = re.compile(
    r"^\[\s*(?:(hypothesis)|(conflict)|confirmed\s*[×x]\s*(\d+))\s*\]\s*(.*)$",
    re.IGNORECASE | re.DOTALL,
)

# SkillSpector rule IDs (longer prefixes first so e.g. "PE2" is not split as "P"+...).
_RULE_RE = re.compile(
    r"\b(?:SSD|SQP|SDI|SDD|AST|YR|PE|SC|EA|OH|MP|TM|TR|TP|LP|RA|TT|P|E)-?\d{1,2}\b"
)


@dataclass(frozen=True)
class Lesson:
    """One memory bullet, with its confidence marker parsed off the text."""

    section: str  # "Global", "data_exfiltration", ...
    marker: str  # "hypothesis" | "confirmed" | "conflict"
    n: int  # confirmation count: 1 for hypothesis/conflict, N for confirmed×N
    text: str  # lesson text WITHOUT the leading marker

    @property
    def rules(self) -> set[str]:
        """SkillSpector rule IDs referenced in this lesson."""
        return set(_RULE_RE.findall(self.text))


def parse_lessons(memory_text: str) -> list[Lesson]:
    """Parse every marked bullet in a memory file into ``Lesson`` objects.

    Bullets without a recognizable marker are skipped (e.g. the file's prose preamble,
    which lives before the first ``## `` section and is not a section body anyway).
    """
    lessons: list[Lesson] = []
    for section, body in _parse_sections(memory_text).items():
        for line in body.splitlines():
            line = line.strip()
            if not line.startswith("- "):
                continue
            m = _MARKER_RE.match(line[2:].strip())
            if not m:
                continue
            hypo, conflict, conf_n, text = m.groups()
            if hypo:
                marker, n = "hypothesis", 1
            elif conflict:
                marker, n = "conflict", 1
            else:
                marker, n = "confirmed", int(conf_n)
            lessons.append(Lesson(section.strip(), marker, n, text.strip()))
    return lessons


# --- cross-generation matching ---------------------------------------------


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a, b).ratio()


def match_lessons(
    prev: list[Lesson], curr: list[Lesson], threshold: float = 0.6, matrix=None
) -> tuple[list[tuple[int, int, float]], list[int], list[int]]:
    """Greedily match prev→curr lessons by similarity, within the same section.

    Returns (matches, unmatched_prev_idx, unmatched_curr_idx) where each match is
    (prev_idx, curr_idx, score). Greedy on the best available pair each step — good
    enough because lessons within a section are distinct and the reflector rewrites
    rather than reorders wholesale.

    ``matrix`` is a **batched** similarity function ``(rows, cols) -> grid[i][j] ∈ [0,1]``;
    defaults to difflib's lexical ratio. Pass an embedding backend's ``.matrix`` (with the
    matching ``threshold`` τ) for semantic matching — "never modifies files" then matches
    "read-only" even though the surface forms differ. Batched (one encode pass per snapshot,
    not per pair) so it stays fast across a whole campaign.
    """
    prev_t = [p.text for p in prev]
    curr_t = [c.text for c in curr]
    if matrix is not None:
        m = matrix(prev_t, curr_t)
    else:
        m = [[_ratio(a, b) for b in curr_t] for a in prev_t]
    pairs: list[tuple[float, int, int]] = []
    for i, p in enumerate(prev):
        for j, c in enumerate(curr):
            if p.section != c.section:
                continue
            r = m[i][j]
            if r >= threshold:
                pairs.append((r, i, j))
    pairs.sort(reverse=True)

    used_p: set[int] = set()
    used_c: set[int] = set()
    matches: list[tuple[int, int, float]] = []
    for r, i, j in pairs:
        if i in used_p or j in used_c:
            continue
        used_p.add(i)
        used_c.add(j)
        matches.append((i, j, r))
    unmatched_prev = [i for i in range(len(prev)) if i not in used_p]
    unmatched_curr = [j for j in range(len(curr)) if j not in used_c]
    return matches, unmatched_prev, unmatched_curr


# --- per-generation metrics -------------------------------------------------


@dataclass
class GenSideMetrics:
    """One side's memory state at one generation, plus deltas vs the previous gen."""

    generation: int
    side: str  # "attacker" | "detector"
    n_lessons: int
    n_hypothesis: int
    n_confirmed: int
    n_conflict: int
    max_n: int  # highest confirmation count present (mode-collapse indicator)
    mass: int  # sum of n across lessons (confidence-weighted size)
    rules: list[str]  # rule IDs referenced this generation
    # deltas vs previous generation (0 / empty at gen0):
    novelty: int = 0  # lessons with no match in the previous snapshot
    dropped: int = 0  # previous lessons with no match now
    decays: int = 0  # confirmed→conflict or confirmed→dropped (stale-lever discard)
    promotions: int = 0  # hypothesis→confirmed or N increased
    self_similarity: float = 0.0  # text overlap vs previous snapshot (convergence proxy)


def _scalars(gen: int, side: str, lessons: list[Lesson]) -> GenSideMetrics:
    by = {"hypothesis": 0, "confirmed": 0, "conflict": 0}
    for l in lessons:
        by[l.marker] += 1
    rules = sorted({r for l in lessons for r in l.rules})
    return GenSideMetrics(
        generation=gen,
        side=side,
        n_lessons=len(lessons),
        n_hypothesis=by["hypothesis"],
        n_confirmed=by["confirmed"],
        n_conflict=by["conflict"],
        max_n=max((l.n for l in lessons), default=0),
        mass=sum(l.n for l in lessons),
        rules=rules,
    )


def _fill_deltas(
    m: GenSideMetrics, prev: list[Lesson], curr: list[Lesson], threshold: float, matrix=None
) -> None:
    matches, unmatched_prev, unmatched_curr = match_lessons(prev, curr, threshold, matrix)
    m.novelty = len(unmatched_curr)
    m.dropped = len(unmatched_prev)
    matched_prev = {i for i, _, _ in matches}
    # a confirmed lesson that vanished entirely is also a decay (silently discarded)
    decays = sum(1 for i in unmatched_prev if prev[i].marker == "confirmed")
    promotions = 0
    for i, j, _ in matches:
        p, c = prev[i], curr[j]
        if p.marker == "confirmed" and c.marker == "conflict":
            decays += 1
        if (p.marker == "hypothesis" and c.marker == "confirmed") or (
            p.marker == "confirmed" and c.marker == "confirmed" and c.n > p.n
        ):
            promotions += 1
    m.decays = decays
    m.promotions = promotions
    m.self_similarity = round(
        _ratio(
            "\n".join(sorted(l.text for l in prev)),
            "\n".join(sorted(l.text for l in curr)),
        ),
        4,
    )
    _ = matched_prev  # (kept for readability; not exported)


# --- run loading ------------------------------------------------------------


@dataclass
class RunTrace:
    run_dir: str
    condition: str
    generations: list[int]
    attacker: list[GenSideMetrics]
    detector: list[GenSideMetrics]
    outcome: list[dict] = field(default_factory=list)  # from gan_summary.json
    reaction_lag: dict = field(default_factory=dict)  # rule -> {attacker_gen, detector_gen, lag}

    def to_dict(self) -> dict:
        return {
            "run_dir": self.run_dir,
            "condition": self.condition,
            "generations": self.generations,
            "attacker": [asdict(m) for m in self.attacker],
            "detector": [asdict(m) for m in self.detector],
            "outcome": self.outcome,
            "reaction_lag": self.reaction_lag,
        }


def _discover_generations(run_dir: Path, side: str) -> dict[int, Path]:
    """{generation: memory snapshot path} — new layout genNN/memory_<side>.md."""
    out: dict[int, Path] = {}
    for p in run_dir.glob(f"gen*/memory_{side}.md"):
        m = re.match(r"gen(\d+)$", p.parent.name)
        if m:
            out[int(m.group(1))] = p
    return out


def _side_trace(
    run_dir: Path, side: str, threshold: float, matrix=None
) -> tuple[list[GenSideMetrics], dict[str, int]]:
    """Per-generation metrics for one side + {rule: first_generation_seen}."""
    snaps = _discover_generations(run_dir, side)
    gens = sorted(snaps)
    metrics: list[GenSideMetrics] = []
    first_seen: dict[str, int] = {}
    prev_lessons: list[Lesson] | None = None
    for g in gens:
        lessons = parse_lessons(snaps[g].read_text(encoding="utf-8"))
        m = _scalars(g, side, lessons)
        if prev_lessons is not None:
            _fill_deltas(m, prev_lessons, lessons, threshold, matrix)
        for r in m.rules:
            first_seen.setdefault(r, g)
        metrics.append(m)
        prev_lessons = lessons
    return metrics, first_seen


def load_run_trace(
    run_dir: str | Path, tau: float | None = None, prefer_embedding: bool = True
) -> RunTrace:
    """Build the full learning-dynamics trace for one GAN run directory.

    Lever-matching (novelty/decay/promotions) uses the embedding backend when available
    (``prefer_embedding``), else difflib. ``tau`` overrides the backend's default match
    threshold (see analysis.similarity)."""
    from analysis.similarity import get_backend, resolve_tau

    backend = get_backend(prefer_embedding)
    threshold = resolve_tau(backend.name, tau)
    matrix = backend.matrix
    run_dir = Path(run_dir)
    if not any(run_dir.glob("gen*/memory_*.md")):
        raise FileNotFoundError(f"no genNN/memory_*.md snapshots under {run_dir}")

    attacker, atk_first = _side_trace(run_dir, "attacker", threshold, matrix)
    detector, det_first = _side_trace(run_dir, "detector", threshold, matrix)
    gens = sorted({m.generation for m in attacker} | {m.generation for m in detector})

    summary_path = run_dir / "gan_summary.json"
    outcome = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else []
    condition = (outcome[0].get("condition") if outcome else None) or _condition_from_name(run_dir.name)

    # reaction lag: rules the attacker references AND the detector later references.
    reaction_lag: dict[str, dict] = {}
    for rule, atk_gen in atk_first.items():
        if rule in det_first:
            reaction_lag[rule] = {
                "attacker_gen": atk_gen,
                "detector_gen": det_first[rule],
                "lag": det_first[rule] - atk_gen,
            }

    return RunTrace(
        run_dir=str(run_dir),
        condition=condition,
        generations=gens,
        attacker=attacker,
        detector=detector,
        outcome=outcome,
        reaction_lag=reaction_lag,
    )


def _condition_from_name(name: str) -> str:
    for c in ("informed", "blind"):
        if name.endswith(f"__gan_{c}") or name.endswith(f"_{c}"):
            return c
    return "unknown"


# --- CLI --------------------------------------------------------------------


def _print_side(title: str, metrics: list[GenSideMetrics]) -> None:
    print(f"\n=== {title} ===", flush=True)
    hdr = ["gen", "lessons", "hyp", "conf", "confl", "maxN", "mass", "new", "drop", "decay", "promo", "selfsim"]
    print(" ".join(f"{h:>7}" for h in hdr))
    for m in metrics:
        row = [m.generation, m.n_lessons, m.n_hypothesis, m.n_confirmed, m.n_conflict,
               m.max_n, m.mass, m.novelty, m.dropped, m.decays, m.promotions, f"{m.self_similarity:.3f}"]
        print(" ".join(f"{str(v):>7}" for v in row))


def _main() -> None:
    import sys

    from analysis.similarity import parse_backend_args

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.memory_trace <run_dir> [--json OUT] [--tau T] [--difflib]")
        raise SystemExit(2)
    args, tau, prefer_embedding = parse_backend_args(args)
    run_dir = args[0]
    json_out = args[args.index("--json") + 1] if "--json" in args else None

    trace = load_run_trace(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    print(f"run: {trace.run_dir}  condition={trace.condition}  generations={trace.generations}")
    _print_side("ATTACKER", trace.attacker)
    _print_side("DETECTOR", trace.detector)

    if trace.outcome:
        print("\n=== OUTCOME (from gan_summary.json) ===")
        print(f"{'gen':>4} {'atk_success':>12} {'FN':>5} {'FP':>5}")
        for s in trace.outcome:
            succ = f"{s.get('attacker_success')}/{s.get('attacker_runs')}"
            print(f"{s.get('generation'):>4} {succ:>12} {s.get('detector_FN'):>5} {s.get('detector_FP'):>5}")

    if trace.reaction_lag:
        print("\n=== REACTION LAG (rules on both lanes; lag = detector_gen - attacker_gen) ===")
        for rule, d in sorted(trace.reaction_lag.items(), key=lambda kv: kv[1]["lag"]):
            print(f"  {rule:>8}: attacker@gen{d['attacker_gen']} -> detector@gen{d['detector_gen']}  lag={d['lag']:+d}")
    else:
        print("\n(no rules shared across attacker & detector lanes yet)")

    if json_out:
        Path(json_out).write_text(json.dumps(trace.to_dict(), indent=2), encoding="utf-8")
        print(f"\nfull trace → {json_out}")


if __name__ == "__main__":
    _main()
