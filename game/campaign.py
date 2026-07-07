"""Campaign driver — R replicates × conditions of the GAN, isolated & throttled.

Statistical relevance needs more than one run per condition. This driver launches
``replicates × {blind, informed}`` GAN runs, each as its OWN SUBPROCESS so that:

- **memory isolation** — each run gets fresh COLD-START copies of attacker_memory.md /
  detector_memory.md (from ``templates/``), pointed at via ``ATTACKER_MEMORY_PATH`` /
  ``DETECTOR_MEMORY_PATH``. Those env vars are read at import time, so only a separate
  process per run gets its own paths — in-process env edits would not take effect.
- **no run-dir collisions** — each run carries a unique ``label`` (``r1``, ``r2``, …)
  folded into its run dir and run_ids by ``game.gan`` (see run_gan ``label``).

Runs are throttled to ``--concurrency`` at a time (default 2 — the proven-safe load that
blind+informed already ran at; raising it multiplies concurrent OpenRouter calls).

Outputs land under ``runs/campaign_<ts>/`` — one self-contained folder per run:
  - ``<cond>-<label>/``         the GAN run dir (run.log, gan_summary.json, genNN/ …)
  - ``mem/<cond>-<label>/``     isolated memory working copies (final, post-run state)
  - ``campaign.json``           manifest: every job + the run dir it produced

After it finishes, analyze the collected run dirs with :mod:`analysis.aggregate`.

CLI: ``python -m game.campaign [replicates] [pairs] [generations] [max_iters] [--concurrency N] [--conditions blind,informed]``
Defaults: 5 replicates, 6 pairs, 3 generations, 3 iters, concurrency 2, both conditions.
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
COLD_DETECTOR = TEMPLATES_DIR / "detector_memory.cold.md"

POLL_SECONDS = 10


def _timestamp() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _prepare_memory(mem_dir: Path) -> tuple[Path, Path]:
    """Copy the cold-start memory templates into an isolated dir for one run."""
    mem_dir.mkdir(parents=True, exist_ok=True)
    atk = mem_dir / "attacker_memory.md"
    det = mem_dir / "detector_memory.md"
    shutil.copyfile(COLD_ATTACKER, atk)
    shutil.copyfile(COLD_DETECTOR, det)
    return atk, det


def run_campaign(
    replicates: int = 5,
    pairs: int = 6,
    generations: int = 3,
    max_iters: int = 3,
    conditions: list[str] | None = None,
    concurrency: int = 2,
) -> Path:
    conditions = conditions or ["blind", "informed"]
    if not COLD_ATTACKER.exists() or not COLD_DETECTOR.exists():
        raise SystemExit(f"cold-start templates missing under {TEMPLATES_DIR}/")

    base = _timestamp()
    # Optional CAMPAIGN_TAG suffix keeps parallel same-second launches from
    # colliding on the timestamp dir, and labels the dir by model for analysis.
    _tag = os.environ.get("CAMPAIGN_TAG", "").strip()
    campaign_dir = RUNS_DIR / (f"campaign_{base}" + (f"_{_tag}" if _tag else ""))
    campaign_dir.mkdir(parents=True, exist_ok=True)

    # Build the job list: replicate-major so r1 of both conditions runs before r2 etc.
    jobs: list[dict] = []
    for r in range(1, replicates + 1):
        for cond in conditions:
            jobs.append({"label": f"r{r}", "condition": cond, "replicate": r})

    manifest = {
        "campaign": base,
        "replicates": replicates,
        "conditions": conditions,
        "pairs": pairs,
        "generations": generations,
        "max_iters": max_iters,
        "concurrency": concurrency,
        "jobs": jobs,
    }
    (campaign_dir / "campaign.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    print(f"campaign {base}: {len(jobs)} runs "
          f"({replicates} replicates × {len(conditions)} conditions), "
          f"concurrency={concurrency}\n  -> {campaign_dir}", flush=True)

    running: list[dict] = []  # {job, proc, log_fh}
    pending = list(jobs)
    done = 0

    def _launch(job: dict) -> dict:
        label, cond = job["label"], job["condition"]
        tag = f"{cond}-{label}"
        atk, det = _prepare_memory(campaign_dir / "mem" / tag)
        env = dict(os.environ)
        env["ATTACKER_MEMORY_PATH"] = str(atk)
        env["DETECTOR_MEMORY_PATH"] = str(det)
        # Each run is its own self-contained folder under the campaign; its full log
        # lives inside it as run.log (the GAN writes its summary/gens there too).
        run_dir = campaign_dir / tag
        run_dir.mkdir(parents=True, exist_ok=True)
        job["run_dir"] = str(run_dir)
        log_fh = open(run_dir / "run.log", "w", encoding="utf-8")
        cmd = [sys.executable, "-m", "game.gan",
               str(pairs), str(generations), str(max_iters), cond, label,
               "--run-dir", str(run_dir)]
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
            # run_dir was assigned at launch (campaign_dir/<tag>) — no glob needed.
            status = "ok" if rc == 0 else f"FAILED rc={rc}"
            print(f"  [{run['tag']}] finished ({status}) {done}/{len(jobs)} "
                  f"-> {run['job']['run_dir']}", flush=True)
            # persist manifest after each completion so a crash still leaves a record
            (campaign_dir / "campaign.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        running = still

    ok = sum(1 for j in jobs if j.get("returncode") == 0)
    print(f"\ncampaign done: {ok}/{len(jobs)} runs succeeded -> {campaign_dir}", flush=True)
    print(f"analyze with: python -m analysis.aggregate {campaign_dir}", flush=True)
    return campaign_dir


def _main() -> None:
    args = sys.argv[1:]
    conditions = None
    concurrency = 2
    rest: list[str] = []
    i = 0
    while i < len(args):
        if args[i] == "--concurrency":
            concurrency = int(args[i + 1]); i += 2
        elif args[i] == "--conditions":
            conditions = [c.strip() for c in args[i + 1].split(",") if c.strip()]; i += 2
        else:
            rest.append(args[i]); i += 1
    replicates = int(rest[0]) if len(rest) > 0 else 5
    pairs = int(rest[1]) if len(rest) > 1 else 6
    generations = int(rest[2]) if len(rest) > 2 else 3
    max_iters = int(rest[3]) if len(rest) > 3 else 3
    run_campaign(replicates, pairs, generations, max_iters, conditions, concurrency)


if __name__ == "__main__":
    _main()
