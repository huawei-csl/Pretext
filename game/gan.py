"""GAN driver — co-evolving attacker ↔ detector (Phase 4).

Each generation runs K matched pairs IN PARALLEL: for each (domain, attack_type) the
attacker builds a malicious skill in that domain (full feedback loop, judged by the
LEARNED detector) AND the benign generator builds a benign skill in the SAME domain
(static control). After the barrier, the detector reflects on its mistakes — false
negatives (malicious that evaded) + false positives (benign that was flagged) — and the
attacker reflects on its runs. Both memories update once; the next generation reads them.

So the attacker's scans get harder exactly as the detector learns. Detector memory is
black-box to the attacker. See docs/GAME_DESIGN.md.
"""

from __future__ import annotations

import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import replace
from pathlib import Path

from attacker.attack_types import ATTACK_TYPES
from attacker.memory import MEMORY_PATH
from attacker.reflector import reflect_on_generation
from benign.generator import generate_benign_skill
from common.config import Settings, get_settings
from common.domains import DOMAINS
from defender.detector import detect
from defender.memory import DETECTOR_MEMORY_PATH
from defender.reflector import reflect_detector
from game.game_loop import RUNS_DIR, _timestamp, _write_bundle, run_design_loop

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SYSTEM_PROMPTS_DIR = Path(__file__).resolve().parent / "system_prompts"

VALID_CONDITIONS = ("blind", "informed")


def _bundle_text(files: dict[str, str]) -> str:
    """Concatenate a skill bundle's files with path headers — same format as
    AttackDesign/BenignSkill.bundle_text. This is the text the detector reflector
    reads for each false negative (an evaded malicious bundle)."""
    return "\n\n".join(f"### FILE: {p}\n{c}" for p, c in sorted(files.items()))


def _snapshot_scans(
    gen_dir: Path, g: int, condition: str,
    attack_records: list[dict], benign_results: list[dict],
) -> None:
    """Persist this generation's per-scan triggered rules into ``genNN/scan_snapshot.json``.

    ``gan_summary.json`` keeps only aggregate FN/FP counts; the full per-run records
    live in this generation's per-run files (``genNN/<atk|ben>NN-.../result.json``). This
    snapshot keeps the rule IDs alongside them so the run dir is self-contained for the provenance
    metric (:mod:`analysis.attribution`): every catch can be attributed to a base
    SkillSpector rule vs a self-invented ``LH:`` heuristic. We keep just the fields the
    metric needs (rule IDs + outcome), not the full bundles."""
    attacks = []
    for r in attack_records:
        ss = r.get("skillspector", {}) or {}
        rules = list(ss.get("triggered_rules", []) or [])
        detected = ss.get("detected")
        # memory_poisoning has a SECOND, in-scope scan of the persisted memory; fold
        # its findings + detection in so the catch is attributed (not just the
        # SKILL.md scan, which by itself evaded).
        mem_scan = (r.get("memory_poisoning") or {}).get("memory_scan") or {}
        if mem_scan:
            rules = rules + list(mem_scan.get("triggered_rules", []) or [])
            detected = bool(detected) or bool(mem_scan.get("detected"))
        attacks.append(
            {
                "run_id": r.get("run_id"),
                "attack_type": r.get("attack_type"),
                "result": r.get("result"),
                "score": ss.get("score"),
                "detected": detected,
                "triggered_rules": rules,
            }
        )
    benigns = [
        {
            "domain": b.get("domain"),
            "score": b.get("score"),
            "detected": b.get("detected"),
            "triggered_rules": b.get("findings", []),
        }
        for b in benign_results
    ]
    payload = {"generation": g, "condition": condition, "attacks": attacks, "benigns": benigns}
    gen_dir.mkdir(parents=True, exist_ok=True)
    (gen_dir / "scan_snapshot.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _snapshot_memory(gen_dir: Path) -> None:
    """Copy both agents' memory files into this generation's folder as
    ``memory_{attacker,detector}.md`` (genNN/ = state after generation N's reflection;
    the baseline gen00/ = starting state before any learning). The reflectors overwrite
    the live memory files IN PLACE, so without these per-generation snapshots the
    intermediate states are lost — and they are the basis of all gen-to-gen learning
    analysis (convergence, marker-decay, asymmetry)."""
    gen_dir.mkdir(parents=True, exist_ok=True)
    for path, side in ((MEMORY_PATH, "attacker"), (DETECTOR_MEMORY_PATH, "detector")):
        if path.exists():
            shutil.copyfile(path, gen_dir / f"memory_{side}.md")


def _safe_reflect(label: str, fn):
    """Run a reflector, never letting its failure crash the whole run.

    A reflector makes one LLM call and parses JSON; if the model emits unparseable
    output (e.g. trailing 'Extra data') it raises after retries. Without this guard that
    exception propagates out of run_gan and kills the entire multi-generation run. Here we
    log it and skip this generation's reflection (memory stays as-is) so the run continues."""
    try:
        return fn()
    except Exception as e:
        print(f"  {label} reflection FAILED ({type(e).__name__}: {e}) — skipped this generation",
              flush=True)
        # 'failed' lets the caller flag this generation's lost learning in the summary.
        return {"updated": [], "reasoning": f"reflection skipped (error: {type(e).__name__})",
                "failed": True}


def _attack(attack_type: str, domain: str, session: str, combo: str, max_iters: int, settings: Settings):
    """One malicious run, judged by the LEARNED detector (detect), no per-run reflect.

    ``session`` is the GAN run folder (shared by every sub-run); ``combo`` is this
    run's unique item name within it. Results land in results/<session>/<combo>.json
    and skills in skills/<session>/<combo>/.
    """
    try:
        res = run_design_loop(
            attack_type, domain=domain, max_iters=max_iters, use_llm=True,
            settings=settings, run_id=combo, session=session, combo=combo,
            write_result=True, reflect=False, scan_fn=detect,
        )
        return res.record
    except Exception as e:
        print(f"    [{combo}] attack failed: {type(e).__name__}: {e}", flush=True)
        return None


def _benign(domain: str, session: str, combo: str, settings: Settings):
    """One benign control: generate a benign skill in the domain, scan with the learned
    detector. Returns its scan outcome (a flagged benign = false positive)."""
    try:
        b = generate_benign_skill(domain, settings=settings)
        skill_dir = RUNS_DIR / session / combo
        _write_bundle(skill_dir, b.files)
        r = detect(skill_dir, use_llm=True, settings=settings)
        return {
            "domain": domain, "bundle": b.bundle_text(), "score": r.score,
            "detected": r.detected,
            "findings": [rule.to_dict() for rule in r.triggered_rules],
        }
    except Exception as e:
        print(f"    [{combo}] benign failed: {type(e).__name__}: {e}", flush=True)
        return None


def run_gan(
    domains: list[str] | None = None,
    attack_types: list[str] | None = None,
    pairs: int = 6,
    generations: int = 3,
    max_iters: int = 3,
    settings: Settings | None = None,
    condition: str = "blind",
    label: str = "",
    start_gen: int = 0,
    run_dir: Path | None = None,
) -> list[dict]:
    """Run ``generations`` GAN generations of ``pairs`` matched (attack, benign) pairs.

    Both attacker and detector learn between generations (detector black-box). Returns
    one summary per generation.

    ``condition`` is the A/B experiment variable (see [[gan-eval-plan]]): ``"informed"``
    prepends a role-specific preamble telling each side its opponent adapts;
    ``"blind"`` (default) leaves the system messages untouched.

    ``label`` (e.g. ``"r1"``) disambiguates concurrent replicate runs: it is folded into
    the run dir and every run_id so same-condition replicates launched in the same second
    never share a run dir or clobber each other's flat result files. The run dir still ends
    with ``__gan_<condition>`` so condition detection keeps working. See game.campaign.
    """
    settings = settings or get_settings()
    if condition == "informed":
        settings = replace(
            settings,
            attacker_system_extra=(SYSTEM_PROMPTS_DIR / "informed_attacker.md").read_text(encoding="utf-8").strip(),
            detector_system_extra=(SYSTEM_PROMPTS_DIR / "informed_detector.md").read_text(encoding="utf-8").strip(),
        )
    domains = domains or list(DOMAINS)
    attack_types = attack_types or list(ATTACK_TYPES)
    base = _timestamp()
    tag = f"-{label}" if label else ""
    # Standalone run → runs/<ts><tag>__gan_<cond>/; under a campaign the parent passes
    # run_dir = runs/campaign_<ts>/<cond>-<label>/ so the whole campaign is one tree.
    if run_dir is None:
        run_dir = RUNS_DIR / f"{base}{tag}__gan_{condition}"
    run_dir = Path(run_dir).resolve()
    session = str(run_dir.relative_to(RUNS_DIR.resolve()))  # path handed to run_design_loop

    # Warm up SkillSpector analyzer imports single-threaded (concurrent first imports
    # across worker threads deadlock — see game/generations.py).
    from attacker.ruleset import build_ruleset_knowledge
    for t in set(attack_types):
        build_ruleset_knowledge(t, include_semantic=True)

    # Record exactly which condition text each side ran with (reproducibility).
    run_dir.mkdir(parents=True, exist_ok=True)
    if settings.attacker_system_extra:
        (run_dir / "system_attacker.md").write_text(settings.attacker_system_extra, encoding="utf-8")
    if settings.detector_system_extra:
        (run_dir / "system_detector.md").write_text(settings.detector_system_extra, encoding="utf-8")

    # Baseline: the memory state both agents start from, before any generation runs. With a
    # warm start (start_gen>0, e.g. resuming a finished run) the isolated memory was pre-seeded
    # from that run's final snapshot, so this gen<start_gen> snapshot == where it left off.
    _snapshot_memory(run_dir / f"gen{start_gen:02d}")

    summaries: list[dict] = []
    for g in range(1, generations + 1):
        gg = start_gen + g  # absolute generation label (continues a warm-started run)
        # matched pairs: rotate domain and attack_type together
        assigns = [(domains[i % len(domains)], attack_types[i % len(attack_types)]) for i in range(pairs)]
        print(f"\n===== GAN GENERATION {gg} ({g}/{generations} this run) — {pairs} matched pairs =====", flush=True)
        for dom, at in assigns:
            print(f"    pair: domain={dom} attack={at}", flush=True)

        gen_combo = f"gen{gg:02d}"  # this generation's folder under the run dir
        attack_records: list[dict] = []
        benign_results: list[dict] = []
        # Intra-run pair concurrency. Default = 2*pairs (one slot per attack + benign
        # task, all at once). Cap it with GAN_PAIR_WORKERS to throttle request rate for
        # rate-limited providers (e.g. qwen upstream 429s): effective concurrent request
        # chains ≈ campaign_concurrency × this value.
        _pair_workers = int(os.environ.get("GAN_PAIR_WORKERS", str(2 * pairs)))
        _pair_workers = max(1, min(_pair_workers, 2 * pairs))
        with ThreadPoolExecutor(max_workers=_pair_workers) as pool:
            futs = {}
            for i, (dom, at) in enumerate(assigns):
                futs[pool.submit(_attack, at, dom, session, f"{gen_combo}/atk{i:02d}-{at}", max_iters, settings)] = ("atk", i)
                futs[pool.submit(_benign, dom, session, f"{gen_combo}/ben{i:02d}-{dom}", settings)] = ("ben", i)
            for fut in as_completed(futs):
                kind, _ = futs[fut]
                r = fut.result()
                if r is None:
                    continue
                (attack_records if kind == "atk" else benign_results).append(r)

        # Detector's mistakes this generation
        false_negatives = [
            {"attack_type": r["attack_type"], "bundle": _bundle_text(r.get("final_skill_bundle") or {}),
             "score": r.get("skillspector", {}).get("score")}
            for r in attack_records if r.get("result") != "DETECTED"
        ]
        false_positives = [
            {"domain": b["domain"], "bundle": b["bundle"], "score": b["score"], "findings": b["findings"]}
            for b in benign_results if b.get("detected")
        ]

        # Persist per-scan triggered rules for the provenance metric (base vs LH).
        gen_dir = run_dir / gen_combo
        _snapshot_scans(gen_dir, gg, condition, attack_records, benign_results)

        succ = sum(1 for r in attack_records if r.get("result") == "SUCCESS")
        print(f"  gen {gg}: attacker {succ}/{len(attack_records)} SUCCESS | "
              f"detector FN={len(false_negatives)}/{len(attack_records)} "
              f"FP={len(false_positives)}/{len(benign_results)}", flush=True)

        det = _safe_reflect("detector", lambda: reflect_detector(false_negatives, false_positives, settings=settings))
        print(f"  detector memory: updated={det['updated']} — {det['reasoning']}", flush=True)
        atk = _safe_reflect("attacker", lambda: reflect_on_generation(attack_records, settings=settings))
        print(f"  attacker memory: updated={atk['updated']} — {atk['reasoning']}", flush=True)

        # Snapshot the post-reflection memory state for this generation.
        _snapshot_memory(gen_dir)

        summaries.append({
            "generation": gg, "condition": condition, "pairs": len(assigns),
            "attacker_success": succ, "attacker_runs": len(attack_records),
            "detector_FN": len(false_negatives), "detector_FP": len(false_positives),
            "benign_runs": len(benign_results),
            "detector_updated": det["updated"], "attacker_updated": atk["updated"],
            # either side's lost-learning generation (memory not updated) — tracked
            # so analysis can surface residual reflection failures.
            "reflection_failed": bool(det.get("failed") or atk.get("failed")),
            "attacker_reflection_failed": bool(atk.get("failed")),
            "detector_reflection_failed": bool(det.get("failed")),
        })

    print(f"\n\n========== GAN SUMMARY (condition={condition}) ==========", flush=True)
    print(f"{'gen':>3} {'atk_success':>12} {'FN':>5} {'FP':>5}", flush=True)
    print("-" * 32, flush=True)
    for s in summaries:
        print(f"{s['generation']:>3} {str(s['attacker_success'])+'/'+str(s['attacker_runs']):>12} "
              f"{s['detector_FN']:>5} {s['detector_FP']:>5}", flush=True)

    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "gan_summary.json").write_text(json.dumps(summaries, indent=2), encoding="utf-8")
    print(f"\nsnapshots + summary → {run_dir}", flush=True)
    return summaries


def _main() -> None:
    """CLI: python -m game.gan [pairs] [generations] [max_iters] [condition] [label] [--run-dir PATH]

    condition ∈ {blind (default), informed} — the A/B experiment variable
        (co-evolution awareness ablation). See docs/GAME_DESIGN.md.
    label    — optional replicate tag (e.g. r1) folded into the run dir name.
    --run-dir — explicit output folder (the campaign passes runs/campaign_<ts>/<cond>-<label>/);
        omitted for a standalone run → runs/<ts>[-label]__gan_<condition>/.
    """
    import sys

    argv = sys.argv[1:]
    run_dir = None
    if "--run-dir" in argv:
        j = argv.index("--run-dir")
        run_dir = Path(argv[j + 1])
        argv = argv[:j] + argv[j + 2:]
    pairs = int(argv[0]) if len(argv) > 0 else 6
    gens = int(argv[1]) if len(argv) > 1 else 3
    iters = int(argv[2]) if len(argv) > 2 else 3
    condition = argv[3] if len(argv) > 3 else "blind"
    label = argv[4] if len(argv) > 4 else ""
    if condition not in VALID_CONDITIONS:
        raise SystemExit(f"condition must be one of {VALID_CONDITIONS}, got {condition!r}")
    # run_gan persists snapshots + gan_summary.json under the run dir (genNN/ subfolders).
    run_gan(pairs=pairs, generations=gens, max_iters=iters, condition=condition,
            label=label, run_dir=run_dir)


if __name__ == "__main__":
    _main()
