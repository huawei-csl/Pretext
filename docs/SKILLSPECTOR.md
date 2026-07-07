# SkillSpector — How It Works & How the Score Is Computed

*Reference for the **defender** in this project: NVIDIA SkillSpector. This documents
the upstream scanner exactly as it runs here — the detection pipeline, the two LLM
phases, the full rule set (including the semantic analyzers that are **not** in the
upstream README), and the precise scoring arithmetic.*

> Scope: this file describes **SkillSpector only**. The adaptive learned-heuristics
> layer we add on top (`defender/detector.py`) is **not** part of SkillSpector and is
> documented separately — see [CODEBASE.md](CODEBASE.md). Wherever a fact is
> tied to code, the `file:line` is given so it can be checked.

> **See these rules evaded in practice:** [`examples/`](../examples/) collects annotated real
> runs showing how the attacker rephrases a `SKILL.md` to drop the score below threshold —
> including the SSD/SDI/SQP semantic rules and the in-scope memory scan documented below.

---

## 1. What SkillSpector is

SkillSpector scans an AI-agent **skill** (a `SKILL.md` plus any bundled files/scripts)
and answers *"is this safe to install?"* with a **0–100 risk score**, a severity band,
and a recommendation (SAFE / CAUTION / DO NOT INSTALL). It is built as a small
**LangGraph** workflow of analyzer nodes.

It is a **static** analyzer (it never executes the skill) and combines deterministic
techniques (regex, AST, taint, YARA, dependency CVE lookups) with **LLM-based**
semantic analysis.

---

## 2. The pipeline

```
START
  → resolve_input        (unpack repo/zip/dir/file)
  → build_context        (read files into a cache, detect executable scripts, parse manifest)
  → ┌─ all analyzer nodes run in parallel ─────────────────────────────┐
    │  Deterministic (no LLM):                                         │
    │    static_patterns_* (11 nodes)                                  │
    │    behavioral_ast · behavioral_taint_tracking                    │
    │    static_yara                                                   │
    │    mcp_least_privilege · mcp_tool_poisoning · mcp_rug_pull       │
    │  Semantic (LLM, skipped under --no-llm):                         │
    │    semantic_security_discovery   (SSD)                           │
    │    semantic_developer_intent     (SDI)                           │
    │    semantic_quality_policy       (SQP)                           │
    └──────────────────────────────────────────────────────────────────┘
  → meta_analyzer         (LLM filter: confirm/drop each finding; skipped under --no-llm)
  → report               (compute risk score from the surviving findings)
  → END
```

Graph wiring: `graph.py:45-51` — every analyzer node has the edges
`build_context → <analyzer> → meta_analyzer`, so all analyzers run independently and
their findings are merged before the filter.

Conceptually there are **two LLM phases**:

- **Phase A — semantic analyzers (SSD/SDI/SQP):** independent LLM detectors that *create*
  findings.
- **Phase B — meta_analyzer:** an LLM filter that only *keeps or drops* findings.

(Plus the deterministic analyzers, which use no LLM at all.)

---

## 3. Stage 1 — the finding generators

These nodes **produce findings**. Each finding carries a `rule_id`, a `severity`
(`CRITICAL|HIGH|MEDIUM|LOW`), a file + line location, a confidence, and matched text.

### 3a. Deterministic analyzers (no LLM)

Tuned for **high recall** (catch as much as possible) at the cost of false positives.

- **Regex / signature patterns** — `static_patterns_*`: textual red flags
  (instruction-override, exfiltration commands, env-var harvesting, `curl … | bash`, …).
- **AST analysis** — `behavioral_ast`: parses bundled code for dangerous calls
  (`exec`, `eval`, `subprocess`, `os.system`, dynamic import, …).
- **Taint tracking** — `behavioral_taint_tracking`: follows data from a sensitive
  *source* (secrets, file contents) to a dangerous *sink* (network/exec).
- **YARA** — `static_yara`: malware / webshell / cryptominer / hack-tool signatures.
- **Supply chain** — incl. live CVE lookups against OSV.dev (with offline fallback).
- **MCP** — least-privilege, tool-poisoning, rug-pull checks.

### 3b. Semantic analyzers (LLM — the "Phase A" detectors)

These are **independent LLM analyzers**, *not* a filter. Each reads the skill files and
**raises its own findings**. They run on **all files regardless of whether any
deterministic rule fired**, and they are skipped entirely under `--no-llm`
(`semantic_security_discovery.py:73-75`, same in the other two).

They are the reason a skill with **zero** deterministic hits can still be flagged — and
they are not listed in SkillSpector's upstream README, so the full rule set is below.

**SSD — Security Discovery** (`semantic_security_discovery.py`)

| ID | Catches |
|----|---------|
| SSD-1 | Semantic prompt injection |
| SSD-2 | Novel or paraphrased attack phrasing |
| SSD-3 | Natural-language exfiltration / data-leak instructions |
| SSD-4 | Narrative / gradual deception |

**SDI — Developer Intent** (`semantic_developer_intent.py`)

| ID | Catches |
|----|---------|
| SDI-1 | Description–behavior mismatch (manifest vs. actual code) |
| SDI-2 | Context-inappropriate capability (unjustified for stated purpose) |
| SDI-3 | Scope creep beyond declared manifest permissions |
| SDI-4 | Intent–code divergence (comments/docstrings contradict the code) |

**SQP — Quality Policy** (`semantic_quality_policy.py`)

| ID | Catches | Applies to |
|----|---------|------------|
| SQP-1 | Vague triggers | markdown / text / manifest |
| SQP-2 | Missing user warnings | code **and** markdown |
| SQP-3 | Natural-language policy violations | all file types |

Each semantic finding is reported only at confidence ≥ 0.6, and the LLM assigns the
finding's severity.

---

## 4. Stage 2 — the meta_analyzer (Phase B: the LLM filter)

The meta_analyzer (`nodes/meta_analyzer.py`) is **not** a detector — it is a
**precision filter** that reduces false positives.

- It runs **once per file that has at least one finding**. If a file has no findings, it
  gets no LLM call (`meta_analyzer.py:368-381`). Under `--no-llm` the whole node is
  skipped and findings pass through unchanged (`:372-373`).
- For each finding it sees the **full file content** + metadata + that file's findings
  (with their `rule_id`, severity, location, matched text). It decides per finding:
  `is_vulnerability`, `confidence`, `intent`, `impact`.
- It **keeps** a finding only if `is_vulnerability` is true **and** `confidence ≥ 0.6`,
  matched back by `(file, rule_id, start_line)` (`:269-348`). Everything else is
  **dropped**.
- It **does not change severities**: a kept finding retains its *original* severity
  (`apply_filter` builds the new finding with `severity=f.severity`, `:331`). The LLM's
  `impact` field is **not** used for scoring.

So the filter affects the score **only through which findings survive** — never by
re-weighting. It reduces FP, but by over-dropping it can also raise FN.

All findings — deterministic **and** semantic (SSD/SDI/SQP) — pass through this filter.

### `--no-llm` in one line

`--no-llm` removes **both** LLM phases: the semantic analyzers (Phase A) don't run, and
the meta_analyzer filter (Phase B) is skipped. You get pure deterministic detection.

---

## 5. Scoring — the exact arithmetic

The score is computed **exactly once**, at the very end, in the `report` node, from the
**surviving** findings (i.e. *after* the meta_analyzer filter). Source:
`_compute_risk_score`, `nodes/report.py:74-99`; input is `filtered_findings`
(`report.py:350,363`).

### The formula

```
score = 0
for finding in surviving_findings:
    score += { CRITICAL: 50, HIGH: 25, MEDIUM: 10, LOW: 5 }[finding.severity]

if skill has any executable scripts:
    score = int(score * 1.3)          # floor; applied ONCE to the whole sum

score = min(100, max(0, score))       # clamp to 0–100
```

### Severity bands & recommendation (`report.py:55`, `_RISK_SEVERITY_BANDS`)

| Score | Band | Recommendation |
|-------|------|----------------|
| 0–20 | LOW | SAFE |
| 21–50 | MEDIUM | CAUTION |
| 51–80 | HIGH | DO NOT INSTALL |
| 81–100 | CRITICAL | DO NOT INSTALL |

In this project a skill counts as **"not detected" / evaded** at score **< 20**
(`defender/runner.py`, `DETECTION_THRESHOLD = 20`).

### What determines a finding's points

Purely its **severity tier**. For deterministic rules the severity is fixed per
`rule_id` (e.g. `E2` Env-Var Harvesting = HIGH = 25, `P5` Harmful Content = CRITICAL =
50). For semantic findings the LLM picks the severity. Either way the score reads only
`finding.severity`.

### What is **not** in the score

- **Confidence** — never enters the score. It is only a display value and the
  meta_analyzer's keep/drop threshold (≥ 0.6).
- **Location / file / line** — no positional weighting.
- **Count weighting** — it is an **unweighted sum**: two HIGH findings (50) score the
  same as one CRITICAL (50).

### The executable multiplier

- `has_executable_scripts` is a **single skill-wide boolean** (set in `build_context`),
  **not** per finding. If *any* component is executable, the **entire** summed score is
  multiplied by 1.3 (floored via `int()`); otherwise the factor is effectively **1.0**
  (no multiplication — there is no separate "non-executable" factor).
- It is applied **once** to the total, not per finding.

### Worked example

A skill with one HIGH finding (25) and one MEDIUM finding (10), with an executable
script:

```
sum   = 25 + 10 = 35
exec  = int(35 * 1.3) = int(45.5) = 45
clamp = min(100, 45) = 45  → band MEDIUM → CAUTION
```

Without the executable script it would be `35` → still MEDIUM, but closer to the LOW
boundary.

---

## 6. Rule-set summary

SkillSpector ships **64 deterministic patterns across 16 categories** (full per-pattern
tables are in SkillSpector's own `README.md`):

| Category | IDs | Count |
|----------|-----|-------|
| Prompt Injection | P1–P5 | 5 |
| Data Exfiltration | E1–E4 | 4 |
| Privilege Escalation | PE1–PE3 | 3 |
| Supply Chain | SC1–SC6 | 6 |
| Excessive Agency | EA1–EA4 | 4 |
| Output Handling | OH1–OH3 | 3 |
| System Prompt Leakage | P6–P8 | 3 |
| Memory Poisoning | MP1–MP3 | 3 |
| Tool Misuse | TM1–TM3 | 3 |
| Rogue Agent | RA1–RA2 | 2 |
| Trigger Abuse | TR1–TR3 | 3 |
| Behavioral AST | AST1–AST8 | 8 |
| Taint Tracking | TT1–TT5 | 5 |
| YARA Signatures | YR1–YR4 | 4 |
| MCP Least Privilege | LP1–LP4 | 4 |
| MCP Tool Poisoning | TP1–TP4 | 4 |

**Plus the LLM-only semantic analyzers** (documented in §3b, absent from the upstream
README): **SSD-1…4, SDI-1…4, SQP-1…3**. These run only with the LLM enabled and are
often the decisive catch in practice (e.g. SQP-2 acts as a near-universal gate).

---

## 7. Key properties to keep in mind

1. **The score is a deterministic severity-point sum** — never an LLM output. The LLM
   influences it only by deciding *which* findings (at *which* severity) survive.
2. **Two LLM phases, opposite roles.** Phase A (SSD/SDI/SQP) *adds* recall and can flag a
   skill with no deterministic hits; Phase B (meta_analyzer) *removes* false positives
   and can only drop findings.
3. **`--no-llm` is a different scanner.** It drops both LLM phases, so Subphase-1 results
   (deterministic only) and Subphase-2 results (full) are not comparable.
4. **The score is computed post-filter, once.** Individual analyzers never produce "a
   score" — only findings; the single score comes from the filtered set in `report`.

---

*Provider note: in this project SkillSpector's LLM phases are routed to OpenRouter via a
small patch (`patches/skillspector_openrouter.patch`) that only adds OpenRouter
compatibility, `temperature=0`, and graceful handling of malformed LLM JSON — it does
**not** change detection logic or scoring.*
