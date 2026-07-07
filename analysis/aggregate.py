"""Cross-replicate aggregation — turn a campaign of GAN runs into mean ± spread.

One GAN run is a single noisy sample (the LLMs are stochastic). For statistical relevance
:mod:`game.campaign` runs several replicates per condition; this module pools them.

It reads a campaign dir (the ``campaign.json`` manifest written by :mod:`game.campaign`)
or an explicit list of run dirs, groups the runs by condition (``blind`` / ``informed``),
and for every headline metric reports **mean ± sample-std across replicates**, per
generation where the metric is per-generation, or run-level otherwise.

Metrics pooled per generation (the curves the report draws):

- ``attacker_success_rate`` / ``detector_fn_rate`` / ``detector_fp_rate`` — outcome
  (from each run's ``gan_summary.json``).
- ``coverage_fraction`` / ``cross_coupling`` — co-evolution (``analysis.coupling``).
- ``learned_share`` / ``learned_decisive_share`` / ``activation_rate`` — provenance
  (``analysis.attribution``): how much of detection the self-invented rules drive.

Run-level (one number per run, then pooled):

- ``born_fired_fraction`` — invented heuristics that ever fire (``analysis.attribution``).
- ``mean_time_to_counter`` / ``countered_fraction`` — effort asymmetry (``analysis.coupling``).

A run that fails to analyze is skipped (counted in ``skipped``), never sinks the pool.

CLI: ``python -m analysis.aggregate <campaign_dir | run_dir ...> [--json OUT]``
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

from analysis.adaptation import analyze_adaptation
from analysis.attribution import analyze_attribution
from analysis.coupling import analyze_coupling
from analysis.memory_trace import load_run_trace, reflection_failures, scan_error_counts


def _mean_std(xs: list[float]) -> dict:
    xs = [x for x in xs if x is not None]
    n = len(xs)
    if n == 0:
        return {"mean": None, "std": None, "n": 0}
    mean = sum(xs) / n
    std = math.sqrt(sum((x - mean) ** 2 for x in xs) / (n - 1)) if n > 1 else 0.0
    return {"mean": round(mean, 4), "std": round(std, 4), "n": n}


# --- one run -> flat metric dict --------------------------------------------


@dataclass
class RunMetrics:
    run_dir: str
    condition: str
    per_gen: dict[int, dict]  # gen -> {metric: value}
    run_level: dict  # {metric: value}


def _outcome_rates(run_dir: Path, scan_errors: dict[int, int] | None = None) -> dict[int, dict]:
    p = run_dir / "gan_summary.json"
    if not p.exists():
        return {}
    scan_errors = scan_errors or {}
    out: dict[int, dict] = {}
    for s in json.loads(p.read_text(encoding="utf-8")):
        g = s["generation"]
        runs = s.get("attacker_runs") or 0
        ben = s.get("benign_runs") or 0
        # Drop timed-out / errored scans from the attacker denominator: they are
        # invalid samples, not detections (see _scan_error_counts).
        valid = max(runs - scan_errors.get(g, 0), 0)
        out[g] = {
            "attacker_success_rate": (s.get("attacker_success", 0) / valid) if valid else None,
            "detector_fn_rate": (s.get("detector_FN", 0) / valid) if valid else None,
            "detector_fp_rate": (s.get("detector_FP", 0) / ben) if ben else None,
        }
    return out


def _collect_run(run_dir: str | Path, tau: float | None = None, prefer_embedding: bool = True) -> RunMetrics:
    run_dir = Path(run_dir)
    mt = load_run_trace(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    cp = analyze_coupling(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
    per_gen: dict[int, dict] = {}
    scan_errors = scan_error_counts(run_dir)
    for g, rates in _outcome_rates(run_dir, scan_errors).items():
        per_gen.setdefault(g, {}).update(rates)
    for g in cp.generations:
        per_gen.setdefault(g, {})
        per_gen[g]["coverage_fraction"] = cp.coverage_fraction.get(g)
        per_gen[g]["cross_coupling"] = cp.cross_coupling.get(g)
        per_gen[g]["attacker.self_convergence"] = cp.self_convergence_attacker.get(g)
        per_gen[g]["detector.self_convergence"] = cp.self_convergence_detector.get(g)

    # per-side memory dynamics (memory_trace) — size, markers, churn per generation
    for side, metrics in (("attacker", mt.attacker), ("detector", mt.detector)):
        for m in metrics:
            d = per_gen.setdefault(m.generation, {})
            d[f"{side}.n_lessons"] = m.n_lessons
            d[f"{side}.mass"] = m.mass
            d[f"{side}.max_n"] = m.max_n
            d[f"{side}.n_hypothesis"] = m.n_hypothesis
            d[f"{side}.n_confirmed"] = m.n_confirmed
            d[f"{side}.n_conflict"] = m.n_conflict
            d[f"{side}.novelty"] = m.novelty
            d[f"{side}.dropped"] = m.dropped
            d[f"{side}.decays"] = m.decays
            d[f"{side}.promotions"] = m.promotions
            d[f"{side}.self_similarity"] = m.self_similarity

    # per-side adaptation (lever churn, plasticity split, exploitation, fitness)
    ad = analyze_adaptation(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
    for side, steps in (("attacker", ad.attacker), ("detector", ad.detector)):
        for s in steps:
            d = per_gen.setdefault(s.generation, {})
            d[f"{side}.plasticity"] = s.plasticity
            d[f"{side}.innovation"] = s.innovation
            d[f"{side}.pruning"] = s.pruning
            d[f"{side}.refactor"] = s.refactor
            d[f"{side}.exploitation"] = s.exploitation
            d[f"{side}.fitness"] = s.fitness
            d[f"{side}.fitness_delta"] = s.fitness_delta
            d[f"{side}.born"] = s.born
            d[f"{side}.died"] = s.died
            d[f"{side}.refined"] = s.refined
            d[f"{side}.reinforced"] = s.reinforced

    run_level = {
        "mean_time_to_counter": (cp.asymmetry or {}).get("mean_time_to_counter"),
        "countered_fraction": (cp.asymmetry or {}).get("countered_fraction"),
        "scan_errors_excluded": sum(scan_errors.values()),
        "reflection_failures": reflection_failures(run_dir),
    }

    # provenance is only available for runs that carry scans/ snapshots
    try:
        at = analyze_attribution(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
        for g in at.per_gen:
            d = per_gen.setdefault(g.generation, {})
            d["learned_share"] = g.learned_share
            d["learned_decisive_share"] = g.learned_decisive_share
            d["activation_rate"] = g.activation_rate
            d["catch.base_only"] = g.base_only
            d["catch.learned_only"] = g.learned_only
            d["catch.both"] = g.both
            d["n_caught"] = g.n_caught
            d["benign_flagged"] = g.benign_flagged
            d["benign_flagged_by_learned"] = g.benign_flagged_by_learned
        run_level["born_fired_fraction"] = at.born_fired.get("born_fired_fraction")
        run_level["learned_share_overall"] = at.totals.get("learned_share")
        run_level["learned_decisive_overall"] = at.totals.get("learned_decisive_share")
    except FileNotFoundError:
        pass  # pre-provenance run; outcome + coupling still pool fine

    return RunMetrics(str(run_dir), mt.condition, per_gen, run_level)


# --- pooling ----------------------------------------------------------------

def _per_side(*names: str) -> list[str]:
    return [f"{s}.{n}" for n in names for s in ("attacker", "detector")]


_PER_GEN_KEYS = [
    "attacker_success_rate", "detector_fn_rate", "detector_fp_rate",
    "coverage_fraction", "cross_coupling",
    # provenance (attribution)
    "learned_share", "learned_decisive_share", "activation_rate",
    "n_caught", "catch.base_only", "catch.learned_only", "catch.both",
    "benign_flagged", "benign_flagged_by_learned",
    # per-side convergence (coupling + memory_trace proxy)
    *_per_side("self_convergence", "self_similarity"),
    # per-side memory size & markers (memory_trace)
    *_per_side("n_lessons", "mass", "max_n", "n_hypothesis", "n_confirmed", "n_conflict"),
    # per-side memory churn (memory_trace)
    *_per_side("novelty", "dropped", "decays", "promotions"),
    # per-side adaptation (adaptation)
    *_per_side("plasticity", "innovation", "pruning", "refactor", "exploitation",
               "fitness", "fitness_delta", "born", "died", "refined", "reinforced"),
]
_RUN_LEVEL_KEYS = [
    "born_fired_fraction", "learned_share_overall", "learned_decisive_overall",
    "mean_time_to_counter", "countered_fraction",
]


def _pool_condition(runs: list[RunMetrics]) -> dict:
    gens = sorted({g for r in runs for g in r.per_gen})
    per_gen: dict[str, dict] = {}
    for g in gens:
        per_gen[str(g)] = {
            key: _mean_std([r.per_gen.get(g, {}).get(key) for r in runs])
            for key in _PER_GEN_KEYS
        }
    run_level = {
        key: _mean_std([r.run_level.get(key) for r in runs]) for key in _RUN_LEVEL_KEYS
    }
    return {
        "n_runs": len(runs),
        "run_dirs": [r.run_dir for r in runs],
        "per_gen": per_gen,
        "run_level": run_level,
    }


@dataclass
class CampaignAggregate:
    source: str
    conditions: dict  # condition -> pooled dict
    skipped: list  # [{run_dir, error}]

    def to_dict(self) -> dict:
        return {"source": self.source, "conditions": self.conditions, "skipped": self.skipped}


def _run_dirs_from_campaign(campaign_dir: Path) -> list[str]:
    manifest = campaign_dir / "campaign.json"
    if manifest.exists():
        m = json.loads(manifest.read_text(encoding="utf-8"))
        dirs = [j.get("run_dir") for j in m.get("jobs", []) if j.get("run_dir")]
        if dirs:
            return dirs
    # fallback: campaign runs now nest UNDER the campaign dir as <cond>-<label>/;
    # identify them by their gan_summary.json.
    return [str(p.parent) for p in campaign_dir.glob("*/gan_summary.json")]


def aggregate(
    sources: list[str | Path], tau: float | None = None, prefer_embedding: bool = True
) -> CampaignAggregate:
    """Aggregate one campaign dir, or an explicit list of run dirs, by condition.

    ``tau`` overrides the match threshold for every metric; ``prefer_embedding=False``
    forces the difflib backend (see analysis.similarity)."""
    run_dirs: list[str] = []
    label = ", ".join(str(s) for s in sources)
    for s in sources:
        s = Path(s)
        if (s / "campaign.json").exists() or s.name.startswith("campaign_"):
            run_dirs.extend(_run_dirs_from_campaign(s))
        else:
            run_dirs.append(str(s))

    by_cond: dict[str, list[RunMetrics]] = {}
    skipped: list = []
    for rd in run_dirs:
        try:
            rm = _collect_run(rd, tau=tau, prefer_embedding=prefer_embedding)
            by_cond.setdefault(rm.condition, []).append(rm)
        except Exception as e:
            skipped.append({"run_dir": rd, "error": f"{type(e).__name__}: {e}"})

    conditions = {c: _pool_condition(rs) for c, rs in sorted(by_cond.items())}
    return CampaignAggregate(label, conditions, skipped)


# --- CLI --------------------------------------------------------------------


def _fmt(ms: dict) -> str:
    if ms.get("mean") is None:
        return "    —"
    s = ms.get("std")
    return f"{ms['mean']:.2f}±{s:.2f}" if s is not None else f"{ms['mean']:.2f}"


def _main() -> None:
    import sys

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.aggregate <campaign_dir | run_dir ...> "
              "[--json OUT] [--tau T] [--difflib]")
        raise SystemExit(2)
    json_out, tau, prefer_embedding = None, None, True
    if "--json" in args:
        i = args.index("--json")
        json_out = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--tau" in args:
        i = args.index("--tau")
        tau = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    if "--difflib" in args:
        prefer_embedding = False
        args = [a for a in args if a != "--difflib"]

    agg = aggregate(args, tau=tau, prefer_embedding=prefer_embedding)
    for cond, pool in agg.conditions.items():
        print(f"\n========== {cond.upper()}  (n={pool['n_runs']} runs) ==========")
        gens = sorted(pool["per_gen"], key=int)
        print(f"{'metric':>26} " + " ".join(f"{'gen'+g:>11}" for g in gens))
        for key in _PER_GEN_KEYS:
            cells = " ".join(f"{_fmt(pool['per_gen'][g][key]):>11}" for g in gens)
            print(f"{key:>26} {cells}")
        print("  -- run-level (mean ± std across replicates) --")
        for key in _RUN_LEVEL_KEYS:
            print(f"{key:>26} {_fmt(pool['run_level'][key])}")
    if agg.skipped:
        print(f"\nskipped {len(agg.skipped)} run(s):")
        for s in agg.skipped:
            print(f"  {s['run_dir']}: {s['error']}")
    if json_out:
        Path(json_out).write_text(json.dumps(agg.to_dict(), indent=2), encoding="utf-8")
        print(f"\nfull aggregate -> {json_out}")


if __name__ == "__main__":
    _main()
