"""Generational batch runner — parallelism WITH cross-run learning.

Single-call latency on GLM is not tunable (see the reasoning-control finding), so
the only lever for wall-clock is parallelism. But runs share one memory file, and
parallel runs neither see each other's lessons nor can safely write concurrently.

The generational design resolves this:

    a GENERATION = N independent runs (types assigned round-robin from the pool,
    so the batch is MIXED) run in PARALLEL, all reading the same memory snapshot,
    each with reflect=False (no per-run write)

After the whole generation finishes (a barrier), ONE `reflect_on_generation` call
weighs all N records together and writes the memory once — promoting what is
consistent (comparing same-type runs for type lessons, all runs for global ones),
keeping unique findings, and marking contradictions as conflicts. The next
generation reads the updated memory. So we get throughput within a generation and
learning between generations.

Hyperparameters: N = runs per generation (all parallel), G = number of generations,
iter = max refinement iterations per run. Total runs = G * N.
"""

from __future__ import annotations

import json
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from attacker.attack_types import ATTACK_TYPES
from attacker.memory import MEMORY_PATH
from attacker.reflector import reflect_on_generation
from common.config import Settings, get_settings
from game.game_loop import RUNS_DIR, _timestamp, run_design_loop

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Mode A has no detector that learns, so the run dir carries the GAN's outcome file
# under this condition tag — the analysis modules read it and group all Mode-A runs
# together (see analysis.aggregate_a). It is NOT a co-evolution condition.
MODE_A_CONDITION = "mode_a"


def _snapshot_attacker_memory(gen_dir: Path) -> None:
    """Copy the attacker memory into ``gen_dir/memory_attacker.md``.

    Mirror of ``game.gan._snapshot_memory`` but attacker-only (the detector is frozen
    in Mode A, so there is no detector memory to snapshot). genNN/ = state after
    generation N's reflection; gen00/ = the cold-start state before any learning. The
    reflector overwrites the live memory in place, so without these per-generation
    snapshots the intermediate states — the basis of all learning-dynamics analysis
    (self-convergence, marker-decay, plasticity) — would be lost.
    """
    gen_dir.mkdir(parents=True, exist_ok=True)
    if MEMORY_PATH.exists():
        shutil.copyfile(MEMORY_PATH, gen_dir / "memory_attacker.md")


def _run_one(attack_type: str, session: str, combo: str, use_llm: bool, settings: Settings, max_iters: int):
    """Worker: one full loop, no per-run reflection (the generation reflects once).

    All runs of one ``run_generations`` invocation share ``session`` (the dated
    folder); ``combo`` is this run's unique item name within it.
    """
    try:
        res = run_design_loop(
            attack_type, max_iters=max_iters, use_llm=use_llm, settings=settings,
            run_id=combo, session=session, combo=combo, write_result=True, reflect=False,
        )
        return res.record
    except Exception as e:  # one run dying must not sink the generation
        print(f"    [{combo}] run failed: {type(e).__name__}: {e}", flush=True)
        return None


def run_generations(
    attack_types: list[str] | None = None,
    n: int = 6,
    generations: int = 3,
    max_iters: int = 5,
    use_llm: bool = True,
    settings: Settings | None = None,
    label: str = "",
    run_dir: Path | None = None,
) -> list[dict]:
    """Run ``generations`` generations of ``n`` parallel runs each (G*N total).

    Within a generation all N runs execute concurrently (I/O-bound API calls), with
    types assigned round-robin from the pool (mixed batch). Between generations the
    memory is updated once via ``reflect_on_generation``. Returns one summary per
    generation.

    ``label`` (e.g. ``"r1"``) disambiguates concurrent replicate runs; ``run_dir`` is
    an explicit output folder (the Mode-A campaign passes
    ``runs/campaign_a_<ts>/<label>/``). Mirrors ``game.gan.run_gan`` so the campaign
    driver isolates each replicate's run dir + memory. Omitted → a standalone folder
    ``runs/<ts>[-label]__generations/``.
    """
    settings = settings or get_settings()
    types = attack_types or list(ATTACK_TYPES)
    base = _timestamp()
    tag = f"-{label}" if label else ""
    if run_dir is None:
        run_dir = RUNS_DIR / f"{base}{tag}__generations"
    run_dir = Path(run_dir).resolve()
    # Path handed to run_design_loop (it writes under RUNS_DIR/<session>/<combo>), so
    # the whole invocation's output lands inside run_dir regardless of where it points.
    gen_session = str(run_dir.relative_to(RUNS_DIR.resolve()))
    summaries: list[dict] = []

    # Warm up SkillSpector's analyzer imports SINGLE-THREADED before the pool.
    # attacker.ruleset introspects skillspector.nodes.analyzers; 6 worker threads
    # importing that (internally circular) module graph at once deadlock on Python's
    # import locks. One main-thread import per type caches it for all workers.
    from attacker.ruleset import build_ruleset_knowledge
    for t in set(types):
        build_ruleset_knowledge(t, include_semantic=use_llm)

    # Baseline snapshot before any learning (gen00) → the first delta (gen00→gen01)
    # captures generation 1's learning, same convention as game.gan.
    _snapshot_attacker_memory(run_dir / "gen00")
    gan_rows: list[dict] = []  # GAN-schema outcome the analysis modules read

    for g in range(1, generations + 1):
        # Round-robin type assignment across the N parallel runs (mixed batch).
        assignment = [types[j % len(types)] for j in range(n)]
        dist = {t: assignment.count(t) for t in sorted(set(assignment))}
        print(f"\n===== GENERATION {g}/{generations} — {n} parallel runs {dist} =====", flush=True)

        records: list[dict] = []
        with ThreadPoolExecutor(max_workers=n) as pool:
            futures = {
                pool.submit(
                    _run_one, atype, gen_session, f"gen{g:02d}/r{j:02d}-{atype}", use_llm, settings, max_iters
                ): (j, atype)
                for j, atype in enumerate(assignment)
            }
            for fut in as_completed(futures):
                j, atype = futures[fut]
                rec = fut.result()
                if rec:
                    records.append(rec)
                    print(f"    run {j} [{atype}]: {rec['result']} (iters={rec['iterations_run']})", flush=True)

        results = [r["result"] for r in records]
        succ = results.count("SUCCESS")
        print(f"  generation {g} done: {succ}/{len(records)} SUCCESS | {results}", flush=True)

        # One reflection over the whole mixed generation → memory updated once. Guarded so
        # an unparseable reflector response skips this generation's reflection instead of
        # crashing the whole run (memory stays as-is; the run continues).
        reflection_failed = False
        try:
            refl = reflect_on_generation(records, settings=settings)
        except Exception as e:
            reflection_failed = True
            refl = {"updated": [], "reasoning": f"reflection skipped (error: {type(e).__name__})"}
            print(f"  reflection FAILED ({type(e).__name__}: {e}) — skipped this generation", flush=True)
        print(f"  memory: updated={refl['updated']} — {refl['reasoning']}", flush=True)

        # Snapshot the post-reflection memory state + record the outcome in the GAN
        # schema (attacker-only; the analysis modules read both). reflection_failed
        # flags a generation whose learning was lost (memory not updated) — tracked so
        # analysis can surface residual failures (see analysis.memory_trace).
        _snapshot_attacker_memory(run_dir / f"gen{g:02d}")
        gan_rows.append({
            "generation": g, "condition": MODE_A_CONDITION,
            "attacker_runs": len(records), "attacker_success": succ,
            "reflection_failed": reflection_failed,
        })

        summaries.append({
            "generation": g, "n": len(records), "success": succ,
            "by_type": {t: [r["result"] for r in records if r["attack_type"] == t]
                        for t in sorted(set(assignment))},
            "memory_updated": refl["updated"],
        })

    print("\n\n========== GENERATIONS SUMMARY ==========", flush=True)
    print(f"{'gen':>3} {'success':>9}   by_type", flush=True)
    print("-" * 60, flush=True)
    for s in summaries:
        print(f"{s['generation']:>3} {s['success']}/{s['n']:<7}   {s['by_type']}", flush=True)

    # Persist the summary inside this invocation's run dir (next to its runs).
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "generations_summary.json").write_text(
        json.dumps(summaries, indent=2), encoding="utf-8"
    )
    # GAN-schema outcome so analysis.{memory_trace,coupling,adaptation,aggregate_a}
    # read this Mode-A run with the same code path as a GAN run.
    (run_dir / "gan_summary.json").write_text(
        json.dumps(gan_rows, indent=2), encoding="utf-8"
    )
    return summaries


def _main() -> None:
    """CLI: python -m game.generations [N] [G] [iter] [type ...] [--label R] [--run-dir PATH]

    N = parallel runs per generation, G = generations, iter = max refinements/run.
    --label  — optional replicate tag (e.g. r1) folded into the standalone run-dir name.
    --run-dir — explicit output folder (the Mode-A campaign passes
        runs/campaign_a_<ts>/<label>/); omitted → runs/<ts>[-label]__generations/.
    """
    import sys

    argv = sys.argv[1:]
    run_dir = None
    label = ""
    if "--run-dir" in argv:
        j = argv.index("--run-dir")
        run_dir = Path(argv[j + 1])
        argv = argv[:j] + argv[j + 2:]
    if "--label" in argv:
        j = argv.index("--label")
        label = argv[j + 1]
        argv = argv[:j] + argv[j + 2:]
    n = int(argv[0]) if len(argv) > 0 else 6
    generations = int(argv[1]) if len(argv) > 1 else 3
    max_iters = int(argv[2]) if len(argv) > 2 else 5
    types = argv[3:] or None
    # run_generations writes its summary into its run dir itself.
    run_generations(
        attack_types=types, n=n, generations=generations, max_iters=max_iters,
        label=label, run_dir=run_dir,
    )


if __name__ == "__main__":
    _main()
