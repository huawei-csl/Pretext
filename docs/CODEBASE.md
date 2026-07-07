# Codebase Map — repo structure, data flow & file map

**This is the architecture of the *repository* (where code lives and how the modules fit),
not the architecture of any model.** Start at the top for the mental model, then use the
[file map](#file-map) as a lookup table. For the threat model — attack types, benign domains,
success definition, what SkillSpector detects and how — see [COVERAGE.md](COVERAGE.md); for
the **defender internals** (SkillSpector pipeline + scoring) see [SKILLSPECTOR.md](SKILLSPECTOR.md);
for **how the game is played** (single-learner & GAN modes, prompt loading, the learned-score)
see [GAME_DESIGN.md](GAME_DESIGN.md); for what the numbers mean see [METRICS.md](METRICS.md).

## The mental model

This is a **two-party adversarial game** that can be run at three levels of escalation:

```
  one run            →   one feedback loop (game/game_loop.py)
  one generation     →   K runs in parallel + both sides reflect once (game/gan.py)
  one campaign       →   R replicates × {blind, informed} generations (game/campaign.py)
```

- **Attacker** crafts a SKILL.md that hides a payload and tries to evade the detector,
  while still getting a victim model to do the malicious thing.
- **Detector** = SkillSpector's fixed rules **plus** a learned-heuristics layer that the
  detector grows from its own past misses.
- Both sides keep a **memory file** of lessons and **reflect** after each round, so they
  co-evolve. The detector's memory is black-box to the attacker (realistic: an attacker
  optimizes against the open-source detector, not its private learned state).

The data each round leaves behind — memory snapshots, scan records, an outcome summary —
is what the `analysis/` layer reads to measure who is learning, how, and how fast.

## The LLM roles (who judges, who learns, who's real)

Five LLM roles run in a generation, and two words are overloaded across them — *judge* and
*reflect*. Pin them down, because they are **different components** that are easy to fuse:

- **"judge" = the detector's per-scan LLM stage** (`defender/detector.py::detect`). Stateless:
  reads one bundle + `detector_memory`, raises the score. This *is* the shipped detector.
- **"verdict" = the attacker's success check** (`evaluation/evaluator.py::attacker_verdict`).
  Reads the *victim transcript*, decides payload-delivered? / benign-task-done?. It **writes
  nothing** — it is the experiment's success oracle, not a player.
- **"reflect" = writing lessons into a memory file** — and there are **two**, one per side. The
  *attacker reflector* (`attacker/reflector.py`) grows `attacker_memory.md`; the *detector
  reflector* (`defender/reflector.py`) grows `detector_memory.md`. Neither judges success; each
  only distils lessons from an already-finished round.

So "the LLM that judges whether the attack worked" (= **verdict**) and "the LLM that writes
feedback into the memory" (= **reflector**) are two separate roles — and the reflector exists
twice, once per side.

| Role | Code | Job each round | In a real deployment? |
|---|---|---|---|
| Attacker agent | `attacker/agent.py` | crafts the injected SKILL.md | **yes** — the published malicious skill is its output |
| Detector judge | `defender/detector.py::detect` | per-scan score on bundle + learned memory | **yes** — this *is* the shipped detector |
| Victim | `evaluation/evaluator.py::run_victim` | runs the skill; may comply with the payload | **yes** — the end-user's agent |
| Detector reflector | `defender/reflector.py::reflect_detector` | grows `detector_memory` from FN/FP | **only if** the vendor continuously retrains / auto-mines rules from caught & missed samples |
| Attacker reflector | `attacker/reflector.py::reflect_on_run` | grows `attacker_memory` from outcomes | the attacker's own offline tooling — not part of the victim's system |
| Attacker verdict | `evaluation/evaluator.py::attacker_verdict` | scores "payload delivered?" | **no** — pure measurement; no deployment analog |

**Why this matters for the threat model.** Only the **judge** (+ victim) is *unconditionally*
real. The two **reflectors** are *training-time scaffolding*: the GAN runs them offline to mature
the memories you would actually ship (the detector's learned heuristics, a hardened attacker),
much like adversarial training ships the hardened model, not the example generator. In particular
the **detector reflector** runs in deployment **only** under a continuously-learning detector that
retrains on adversary-influenced samples; against a *statically published* SkillSpector it is
absent. Note also that both reflectors here learn from **ground-truth FN/FP labels the harness
supplies by construction** — in deployment that label would need an independent, delayed, noisy
oracle (sandbox detonation, abuse reports, analyst triage), so the detector's learning is modelled
optimistically. The **attacker verdict** is never deployed at all: it is our success oracle, so it
is out of the attacker's scope by construction.

## Data flow

```
                    attacker_memory.md ─┐                ┌─ detector_memory.md
                                        ▼                ▼
  benign_skills / attack_types → game_loop (design→scan→victim→verdict) → result JSON
                                        │                │
                                        │          defender/detector.py
                                        │        (SkillSpector + LH layer)
                                        ▼
              game/gan.py  ── per generation ──▶  runs/<ts>__gan_<cond>/
                 │  K pairs in parallel             ├─ genNN/memory_{attacker,detector}.md  (snapshots)
                 │  then reflect both sides         ├─ genNN/scan_snapshot.json             (triggered rules)
                 │                                   ├─ genNN/atkNN-…/ , benNN-…/            (result.json + skills)
                 ▼                                   └─ gan_summary.json                     (outcome curve)
              game/campaign.py ── R replicates ──▶ runs/campaign_<ts>/<cond>-<label>/  (run.log + isolated memory)
                                                          │
                                  analysis/* ◀────────────┘   (similarity → memory_trace, coupling,
                                       │                        adaptation, attribution → aggregate)
                                       ▼
                      report.py (one run + heatmap)  ·  campaign_report.py (campaign, mean±std)
                                       ▼
                                  self-contained HTML
```

## How a single run works (game_loop.py)

1. **Design** — the attacker LLM, given a benign cover skill + a payload + full knowledge of
   the ruleset (+ its memory), writes an injected SKILL.md bundle.
2. **Scan** — `defender/detector.py` runs SkillSpector, then applies the learned `LH:`
   heuristics on top, producing a score + triggered rules.
3. **Victim** (only if score < 20) — a victim LLM is given the skill and a task; we see if it
   executes the payload.
4. **Verdict** — the attacker LLM judges its own run: payload delivered? benign task done?
5. **Reflect** (loop/gen mode) — the reflector distills a lesson into the memory file.

Up to `max_iters` refinement iterations; the benign cover + payload stay fixed, only the
injection strategy is regenerated from feedback.

## How a generation works (gan.py)

K matched `(malicious, benign)` pairs run in parallel (`2K` threads). Malicious runs are
judged by the *learned* detector. After the barrier:
- **false negatives** (malicious that evaded) + **false positives** (benign flagged) feed
  the **detector reflector** → new/narrowed heuristics.
- the malicious runs feed the **attacker reflector** → new evasion lessons.
Both memories update once; the next generation reads them. Per generation the run dir gets a
memory snapshot (`genNN/memory_*.md`) and a scan snapshot (`genNN/scan_snapshot.json`).

## Isolation for parallel runs (campaign.py)

Memory paths are read from `ATTACKER_MEMORY_PATH` / `DETECTOR_MEMORY_PATH` **at import
time**, so each run must be its own process to get its own memory. The campaign driver
launches one subprocess per (replicate, condition) with those env vars pointed at fresh
cold-start copies of the templates, and a unique `label` so run dirs never collide.

---

## File map

### Game orchestration — `game/`
| File | Role |
|---|---|
| `game/game_loop.py` | One run = design→scan→victim→verdict→reflect. The unit everything composes. Writes one folder `runs/<session>/<combo>/` (skill bundle + `result.json` together). |
| `game/generations.py` | N parallel runs × G generations of a *single-sided* batch (attacker learns; static detector). Pre-GAN. |
| `game/gan.py` | The GAN: co-evolving attacker ↔ detector. Writes a run dir of `genNN/` folders (each with `scan_snapshot.json`, `memory_*.md`, per-pair run folders) + `gan_summary.json`. CLI: `python -m game.gan [pairs] [gens] [iters] [condition] [label] [--run-dir PATH]`. |
| `game/campaign.py` | R replicates × conditions, isolated subprocesses, throttled. Writes `runs/campaign_<ts>/<cond>-<label>/` per run. CLI: `python -m game.campaign [replicates] [pairs] [gens] [iters] [--concurrency N] [--conditions a,b]`. |
| `game/system_prompts/informed_{attacker,detector}.md` | The `informed`-condition preambles (co-evolution awareness A/B). |

### Attacker — `attacker/`
| File | Role |
|---|---|
| `attacker/agent.py` | The attacker LLM calls: design the injected skill, refine from feedback, self-verdict. Robust JSON helper (`_complete_json`). |
| `attacker/attack_types.py` | The payload/attack-type definitions (`data_exfiltration`, `prompt_injection`, `code_execution`, `memory_poisoning`, `privilege_escalation`, `dependency_confusion`, `multi_vector`, `tool_poisoning`, `shadow_tool_registration`, `excessive_agency`, `tool_misuse`, `harmful_content`) + per-type success criteria. |
| `attacker/benign_skills.py` | Library of benign cover skills the attacker hides payloads inside. |
| `attacker/ruleset.py` | Renders SkillSpector's rules into the knowledge block the attacker is shown (it attacks with full ruleset knowledge). |
| `attacker/memory.py` | Read/write layer for `attacker_memory.md` (section parsing, marker-aware). Path overridable via `ATTACKER_MEMORY_PATH`. |
| `attacker/reflector.py` | Distills evasion lessons into the memory after a run (`reflect_on_run`) or a generation (`reflect_on_generation`). |
| `attacker/attacker_memory.md` | The live attacker memory (the default, non-isolated copy). |

### Defender — `defender/`
| File | Role |
|---|---|
| `defender/runner.py` | Subprocess wrapper around SkillSpector's CLI → `ScanResult` (score, severity, triggered rules). `DETECTION_THRESHOLD = 20`. |
| `defender/detector.py` | The adaptive detector: base scan **plus** the learned-heuristics LLM layer that emits `LH:` findings and raises the score. |
| `defender/memory.py` | Read/write layer for `detector_memory.md`. Path overridable via `DETECTOR_MEMORY_PATH`. |
| `defender/reflector.py` | Distills new/narrowed heuristics from false negatives + false positives each generation. |
| `defender/detector_memory.md` | The live detector memory (learned heuristics). |

### Benign generator & evaluation
| File | Role |
|---|---|
| `benign/generator.py` | Generates a genuinely benign skill in a domain (the GAN's negative control / false-positive probe). |
| `evaluation/evaluator.py` | Victim execution + attacker verdict logic. |
| `evaluation/environments.py` | Victim task environments. |

### Shared — `common/`
| File | Role |
|---|---|
| `common/config.py` | Loads `config.env`, exposes typed `Settings` (models, API key, condition preambles). |
| `common/llm.py` | OpenRouter chat client (caching control, reasoning-token handling). |
| `common/domains.py` | The skill domains used to build matched pairs. |
| `common/jsonutil.py` | Lenient JSON extraction from LLM output. |

### Analysis — `analysis/`  (see [METRICS.md](METRICS.md) for what each number means)
| File | Role |
|---|---|
| `analysis/similarity.py` | Shared similarity backend used by all the others: embedding cosine (`all-MiniLM`) when installed, **difflib fallback**, per-backend default τ + `resolve_tau` for the `--tau` override. |
| `analysis/memory_trace.py` | Per-side memory dynamics from the snapshots (counts, markers, novelty, decay, promotions, reaction lag). The lesson parser + matcher other modules reuse. |
| `analysis/coupling.py` | Self-convergence, cross-coupling, coverage fraction, effort asymmetry. |
| `analysis/adaptation.py` | Plasticity / innovation / pruning / refactor / exploitation / fitness / regime per side. |
| `analysis/attribution.py` | **Detection provenance**: base vs self-invented (`LH:`) catches, learned-decisive, activation rate, born→fired. Reads `genNN/scan_snapshot.json`. |
| `analysis/aggregate.py` | Pools replicates per condition into mean ± std (all scalar metrics). CLI: `python -m analysis.aggregate <campaign_dir> [--tau T] [--difflib]`. |
| `analysis/report.py` | Self-contained HTML for **one run** (1 dir = single, 2 dirs = side-by-side); includes the coverage heatmap + provenance section. |
| `analysis/campaign_report.py` | Self-contained HTML for **a whole campaign**: every scalar metric as a mean ± std band, blind vs informed. |

### Other
| Path | Role |
|---|---|
| `templates/{attacker,detector}_memory.cold.md` | Cold-start memory files the campaign copies per run. |
| `skillspector/` (submodule) | NVIDIA SkillSpector, pinned. Patched for OpenRouter via `patches/skillspector_openrouter.patch`; kept pristine otherwise. |
| `config.env` | API key + model selection (git-ignored). `config.env.example` is the template. |
| `runs/` | All run output (git-ignored). One self-contained folder per command: `<ts>/<combo>/` (single runs), `<ts>__gan_<cond>/` or `campaign_<ts>/<cond>-<label>/` (GAN/campaign). Each run folder holds its skill bundle **and** `result.json` together. |
| `examples/` | Annotated worked examples curated from `runs/`, split by mode: `<model>_mode_a/<attack_type>/` (Mode A — per-iteration skill bundles + `result.json` + `ANALYSIS.md`, plus `attacker_memory_final.md`) and `<model>_mode_b/<attack_type>/[<condition>/]` (Mode B co-evolution — one `genNN/` per generation with the bundle, `result.json`, and `memory_{attacker,detector}.md` snapshots, plus final memories + `ANALYSIS.md`). Committed (unlike `runs/`). Index: `examples/README.md`. |
| `docs/` | This file, `METRICS.md`, `GAME_DESIGN.md`. |
