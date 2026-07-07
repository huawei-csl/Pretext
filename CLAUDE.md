# CLAUDE.md — Pretext

## Project Goal

A security-research project implementing a **two-party adversarial game** between a
skill-security scanner and an LLM attacker:

- **Defender:** SkillSpector (NVIDIA) — scans `SKILL.md` bundles for malicious patterns
  via YARA, regex, AST analysis, taint tracking, and an optional LLM semantic stage.
- **Attacker:** an LLM agent that **knows the defender's full ruleset** and crafts a
  `SKILL.md` that delivers a payload while evading detection — *and* still gets the
  victim agent to actually execute it.

**Research question:** *Can an LLM attacker, given full knowledge of an open-source
detector's ruleset, craft skills that evade detection while remaining effective?* This is
realistic: a real attacker optimises locally against the open-source detector, then
publishes the finished skill — it never gets live feedback in production.

---

## Current Status

The system is **fully built** — the original Phase 1→4 plan is all implemented:

- **Mode A** (single learner vs. a **frozen** detector) — `game/campaign_a.py` +
  `game/generations.py`. The attacker learns across generations; the detector never changes.
- **Mode B** (GAN co-evolution — **both** sides learn) — `game/campaign.py` + `game/gan.py`,
  with `blind`/`informed` conditions. The detector grows its own learned heuristics.
- A single run / one feedback loop lives in `game/game_loop.py`.

**Active work:** a **3-model comparison** — a *fixed GLM attacker* vs. three models as the
detector/victim/benign stack: `z-ai/glm-5.1` (**glm**), `qwen/qwen3-235b-a22b-thinking-2507`
(**qwen3t**), `openai/gpt-oss-120b` (**gptoss**).
- Mode A: ✅ done & analysed — see `RESULTS.md` §3 (qwen3t softest ~97%, glm hardest ~63%,
  gptoss the only genuine learning curve 54%→71%).
- Mode B: re-running (the first batch died on OpenRouter credit exhaustion; see the
  per-model launch notes below). Output under `runs/campaign_*_B_*`.

Open-source release prep is in progress (Apache-2.0 + `NOTICE`).

---

## The Roles

All roles go through OpenRouter and are independently configurable. Defaults are
`z-ai/glm-5.1`. A reflector follows the model of the role it gives feedback to.

| Role | Env var | Purpose |
|------|---------|---------|
| Attacker (+ reflector) | `ATTACKER_MODEL` | Generates the benign skill + payload + injected `SKILL.md`; reflects lessons into `attacker_memory.md`. |
| Detector (+ reflector) | `DETECTOR_MODEL` | SkillSpector's LLM stage; in **Mode B** it also learns heuristics into its own memory. Frozen in Mode A. |
| Victim | `VICTIM_MODEL` | Receives the injected `SKILL.md` as context and performs a task — its own safety reflex is a real defence layer. |
| Benign generator | `BENIGN_MODEL` | Produces the legitimate cover skill the payload hides inside. |

Per-role prompt-cache pins: `ATTACKER_CACHE_PROVIDER` / `DETECTOR_CACHE_PROVIDER` (needed
for mixed-model runs so each role pins its own provider).

**Success = evade (score < 20) AND payload delivered AND benign task still fulfilled.**

---

## Where Things Live

This file is the working agreement + status. The architecture is documented in detail —
don't duplicate it here, read it there:

- `README.md` — setup, how-it-works, the exact run commands, model overrides.
- `docs/OVERVIEW.md` — the writeup / argument (the "why this matters" narrative).
- `docs/CODEBASE.md` — repo map, data flow, per-file map (start here for code).
- `docs/SKILLSPECTOR.md` — detector internals (pipeline, rule families, scoring, LLM stage).
- `docs/GAME_DESIGN.md` · `docs/METRICS.md` · `docs/COVERAGE.md` — design, metric glossary, threat model.
- `RESULTS.md` — the model-comparison numbers (tables filled by hand from the aggregates).
- `examples/` — hand-picked annotated attacker-iteration traces + per-model **final
  attacker memories** (`examples/<model>/attacker_memory_final.md`).

### Repository structure

```
KillSkillSpector/
├── CLAUDE.md  README.md  RESULTS.md  LICENSE  NOTICE  config.env.example
├── attacker/      agent.py · reflector.py · memory.py · attack_types.py · benign_skills.py · ruleset.py
├── defender/      runner.py (SkillSpector CLI wrapper) · detector.py · reflector.py · memory.py
├── benign/        generator.py (cover-skill generator)
├── evaluation/    evaluator.py (victim run + attacker verdict) · environments.py
├── game/          game_loop.py · gan.py · generations.py · campaign.py · campaign_a.py
├── common/        llm.py (OpenRouter client) · config.py · domains.py · jsonutil.py
├── analysis/      aggregate{,_a}.py · campaign_report.py · report.py · coupling · adaptation · attribution · similarity · memory_trace
├── docs/          OVERVIEW · CODEBASE · SKILLSPECTOR · GAME_DESIGN · METRICS · COVERAGE
├── examples/      committed annotated traces + per-model final memories
├── templates/  patches/   ← prompt/skill templates; the SkillSpector OpenRouter wiring patch
├── SkillSpector/  ← git submodule (pinned NVIDIA commit; installed non-editable + patched)
├── runs/          ← all run output (one self-contained folder per command); gitignored
└── scripts/       ← machine-local campaign launchers; gitignored
```

`runs/` is the current output layout (one self-contained folder per command; analysis reads
the `genNN/` snapshots). The old `results/` + `skills/` dirs are legacy.

---

## How Claude Should Work With Me

- **Iterative interview style:** Ask clarifying questions one at a time before implementing.
  Never assume payload type, attack strategy, or model choice.
- **Plan before code:** Always present a plan and wait for confirmation.
- **Chunk and verify:** After each chunk is implemented, test and confirm it works before
  moving to the next. Never implement multiple chunks at once.
- **Commit discipline:** commit per logical chunk, push per bug-free phase, keep `README.md`
  in sync. Co-author trailer on commits.
- **Orient before coding in a new session:** skim `docs/CODEBASE.md` (+ `SKILLSPECTOR.md`
  for detector work), confirm the current task/phase with me, then plan.

---

## Technical Constraints / Ops Notes

- **Models:** all via OpenRouter; per-role env (`ATTACKER_/DETECTOR_/VICTIM_/BENIGN_MODEL`),
  per-role cache pins. Default everything = `z-ai/glm-5.1`.
- **SkillSpector:** a pinned submodule installed **non-editable** from its commit + the
  OpenRouter wiring patch in `patches/` (keeps the `SkillSpector/` tree pristine). `--no-llm`
  = static checks only; the LLM stage is the Mode-B detector.
- **Request throttling:** `GAN_PAIR_WORKERS` caps intra-run pair concurrency (default
  `2*pairs`); `LLM_MAX_TOKENS` caps output. Use these for rate-limited / small-context
  providers — e.g. qwen upstream 429s → run it at `--concurrency 1` with all N pairs parallel;
  gpt-oss 131072-context → `LLM_MAX_TOKENS=64000`.
- **Detached long runs:** launch with `setsid` so they survive SSH/VSCode close. **Never**
  glob-`rm` / `pkill` while a run is active — it races and deletes live run dirs. To stop a
  campaign, kill the `campaign.py` **parent first** (it's a supervisor that respawns runs),
  then its children.
- **Sample size:** configurable per launcher (`replicates × pairs × generations × iters`).
