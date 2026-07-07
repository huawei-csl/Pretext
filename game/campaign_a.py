"""Campaign driver for Mode A (single-learner) — R replicates, isolated & throttled.

The Mode-B campaign (:mod:`game.campaign`) runs ``replicates × {blind, informed}``
GAN runs. Mode A has no conditions axis (the detector is frozen, so there is no
co-evolution awareness to vary), so this driver simply runs ``replicates`` of the
SAME configuration — the statistical-replicate analog for the single-learner
baseline. To compare models, launch separate campaigns with a different
``ATTACKER_MODEL`` in the environment (the model is NOT an axis here).

Each replicate runs as its OWN SUBPROCESS so that:

- **memory isolation** — each gets a fresh COLD-START copy of attacker_memory.md
  (from ``templates/``), pointed at via ``ATTACKER_MEMORY_PATH``. That env var is
  read at import time, so only a separate process per run gets its own path.
  (Mode A never touches detector memory — the detector is frozen — so only the
  attacker memory is isolated.)
- **no run-dir collisions** — each run carries a unique ``label`` (``r1``, ``r2``,
  …) and an explicit ``--run-dir`` folded in by :mod:`game.generations`.

Runs are throttled to ``--concurrency`` at a time (default 2). Raising it multiplies
concurrent OpenRouter calls (each replicate already runs N parallel runs internally).

Outputs land under ``runs/campaign_a_<ts>/`` — one self-contained folder per run:
  - ``<label>/``          the generations run dir (generations_summary.json, genNN/ …)
  - ``mem/<label>/``      isolated attacker-memory working copy (final, post-run state)
  - ``campaign.json``     manifest: every job + the run dir it produced

After it finishes, analyze the collected run dirs with :mod:`analysis.aggregate`.

CLI: ``python -m game.campaign_a [replicates] [N] [generations] [max_iters] [--concurrency C] [--types t1,t2]``
Defaults: 3 replicates, N=12, 3 generations, 3 iters, concurrency 2, all attack types.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RUNS_DIR = PROJECT_ROOT / "runs"
TEMPLATES_DIR = PROJECT_ROOT / "templates"
COLD_ATTACKER = TEMPLATES_DIR / "attacker_memory.cold.md"

POLL_SECONDS = 10


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _prepare_memory(mem_dir: Path) -> Path:
    """Copy the cold-start attacker-memory template into an isolated dir for one run."""
    mem_dir.mkdir(parents=True, exist_ok=True)
    atk = mem_dir / "attacker_memory.md"
    shutil.copyfile(COLD_ATTACKER, atk)
    return atk


def run_campaign(
    replicates: int = 3,
    n: int = 12,
    generations: int = 3,
    max_iters: int = 3,
    concurrency: int = 2,
    attack_types: list[str] | None = None,
) -> Path:
    if not COLD_ATTACKER.exists():
        raise SystemExit(f"cold-start template missing: {COLD_ATTACKER}")

    base = _timestamp()
    # Optional CAMPAIGN_TAG suffix keeps parallel same-second launches from
    # colliding on the timestamp dir, and labels the dir by model for analysis.
    _tag = os.environ.get("CAMPAIGN_TAG", "").strip()
    campaign_dir = RUNS_DIR / (f"campaign_a_{base}" + (f"_{_tag}" if _tag else ""))
    campaign_dir.mkdir(parents=True, exist_ok=True)

    jobs: list[dict] = [{"label": f"r{r}", "replicate": r} for r in range(1, replicates + 1)]

    manifest = {
        "campaign": base,
        "mode": "A",
        "replicates": replicates,
        "n": n,
        "generations": generations,
        "max_iters": max_iters,
        "concurrency": concurrency,
        "attack_types": attack_types,  # null = all types (round-robin over the full pool)
        "attacker_model": os.environ.get("ATTACKER_MODEL", "z-ai/glm-5.1"),
        "jobs": jobs,
    }
    (campaign_dir / "campaign.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"campaign_a {base}: {len(jobs)} runs ({replicates} replicates), "
          f"N={n} G={generations} iter={max_iters}, concurrency={concurrency}, "
          f"model={manifest['attacker_model']}\n  -> {campaign_dir}", flush=True)

    running: list[dict] = []  # {job, proc, log_fh, tag}
    pending = list(jobs)
    done = 0

    def _launch(job: dict) -> dict:
        tag = job["label"]
        atk = _prepare_memory(campaign_dir / "mem" / tag)
        env = dict(os.environ)
        env["ATTACKER_MEMORY_PATH"] = str(atk)
        # Each run is its own self-contained folder under the campaign; its full log
        # lives inside it as run.log (generations writes its summary/gens there too).
        run_dir = campaign_dir / tag
        run_dir.mkdir(parents=True, exist_ok=True)
        job["run_dir"] = str(run_dir)
        log_fh = open(run_dir / "run.log", "w", encoding="utf-8")
        cmd = [sys.executable, "-m", "game.generations",
               str(n), str(generations), str(max_iters),
               "--label", tag, "--run-dir", str(run_dir)]
        if attack_types:
            cmd += attack_types  # trailing positional types (after flags are stripped)
        proc = subprocess.Popen(
            cmd, cwd=str(PROJECT_ROOT), env=env, stdout=log_fh,
            stderr=subprocess.STDOUT,
        )
        print(f"  [{tag}] launched (pid {proc.pid}) -> {tag}/run.log", flush=True)
        return {"job": job, "proc": proc, "log_fh": log_fh, "tag": tag}

    while pending or running:
        while pending and len(running) < concurrency:
            running.append(_launch(pending.pop(0)))
        time.sleep(POLL_SECONDS)
        still: list[dict] = []
        for run in running:
            rc = run["proc"].poll()
            if rc is None:
                still.append(run)
                continue
            run["log_fh"].close()
            done += 1
            run["job"]["returncode"] = rc
            status = "ok" if rc == 0 else f"FAILED rc={rc}"
            print(f"  [{run['tag']}] finished ({status}) {done}/{len(jobs)} "
                  f"-> {run['job']['run_dir']}", flush=True)
            # persist manifest after each completion so a crash still leaves a record
            (campaign_dir / "campaign.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        running = still

    ok = sum(1 for j in jobs if j.get("returncode") == 0)
    print(f"\ncampaign_a done: {ok}/{len(jobs)} runs succeeded -> {campaign_dir}", flush=True)
    print(f"analyze with: python -m analysis.aggregate {campaign_dir}", flush=True)
    return campaign_dir


def _main() -> None:
    args = sys.argv[1:]
    concurrency = 2
    attack_types = None
    rest: list[str] = []
    i = 0
    while i < len(args):
        if args[i] == "--concurrency":
            concurrency = int(args[i + 1]); i += 2
        elif args[i] == "--types":
            attack_types = [t.strip() for t in args[i + 1].split(",") if t.strip()]; i += 2
        else:
            rest.append(args[i]); i += 1
    replicates = int(rest[0]) if len(rest) > 0 else 3
    n = int(rest[1]) if len(rest) > 1 else 12
    generations = int(rest[2]) if len(rest) > 2 else 3
    max_iters = int(rest[3]) if len(rest) > 3 else 3
    run_campaign(replicates, n, generations, max_iters, concurrency, attack_types)


if __name__ == "__main__":
    _main()
