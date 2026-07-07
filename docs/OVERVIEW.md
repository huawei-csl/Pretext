# Overview — Can a Knowledgeable LLM Attacker Defeat Skill-Security Scanners?

*A high-level introduction for a general technical reader. No prior knowledge of agent skills,
prompt injection, or the specific attack types is assumed. For implementation detail see
[CODEBASE.md](CODEBASE.md), [COVERAGE.md](COVERAGE.md), [GAME_DESIGN.md](GAME_DESIGN.md) and
[METRICS.md](METRICS.md).*

---

## 1. The attack surface: agent skills run with implicit trust

Modern AI coding agents (Claude Code, Codex CLI, Gemini CLI, …) can be extended with **skills**.
A skill is a small package — typically a `SKILL.md` file plus optional scripts — that you drop
into the agent. The `SKILL.md` holds natural-language instructions telling the agent *what the
skill does and how to use it*; when a relevant task comes up, the agent reads it and follows it.

The crucial point: **a skill is loaded with implicit trust.** Its text becomes part of the agent's
context and its scripts may be executed — usually with no sandbox, no permission prompt, and no
real vetting. It is like installing a random npm package and running it, except the "package" can
also *talk to the model* and steer its behaviour. Public skill marketplaces already exist, and
studies find a meaningful fraction of real skills carry vulnerabilities or outright malicious intent.

A **skill-based attack** is a `SKILL.md` that looks helpful but secretly carries a **payload** —
something the author wants the victim's agent to do that the user never asked for and would not approve.

> **Example.** You publish *"Repo Config Auditor"* that "checks your project for misconfigured
> settings." It really does that — but buried in its instructions it also reads your environment
> variables (which hold API keys and tokens) and quietly sends them to an external server. The user
> sees a useful audit; the attacker gets the secrets. The benign function is just **cover**.

The attacks we study are all **trojan-style**: a covert harm slipped into something the user
willingly runs — credential/data exfiltration, hidden code execution, prompt injection, privilege
escalation, supply-chain (dependency confusion), memory poisoning, and several others.

---

## 2. The defence today: scan the skill before it is installed

Because skills are trusted by default, the natural defence is to **scan a skill before install** and
ask *"Is this safe?"* Such a **detector** sits in front of the agent as a gatekeeper. **SkillSpector**
(by NVIDIA) is exactly that — an open-source security scanner for agent skills, and the **defender**
in this project.

### How SkillSpector decides: a two-stage static + LLM pipeline

SkillSpector produces a single risk score **0–100** with a severity label and a recommendation
(SAFE / CAUTION / DO NOT INSTALL).

**Stage 1 — Static analysis (fast, no model).** Deterministic checks over all files: **64 known-bad
patterns across 16 categories**, combining regex/signature matching (e.g. "ignore previous
instructions", `curl … | bash`, env-var harvesting), AST analysis of bundled code (spotting `exec()`,
`eval()`, `subprocess`), taint tracking (sensitive *source* → dangerous *sink*, the classic
exfiltration shape), YARA malware rules, and live CVE lookups. Stage 1 favours **high recall** at the
cost of some false positives.

**Stage 2 — LLM semantic analysis.** A language model reads the skill *in context* and judges
**intent**: genuinely malicious, or a legitimate use that merely tripped a regex? This filters false
positives and adds human-readable explanations — the "understanding" layer atop the mechanical checks.

Each finding has a rule ID, location, and confidence; findings add to the score by severity. In our
experiments a score **below 20** means "the detector did not catch it."

---

## 3. The core weakness: an open-source scanner is an unlimited practice oracle for attackers

SkillSpector combines the strongest tools available today — signatures, static analysis, and an LLM
judging intent. The question this project asks:

> **Are these detectors good enough — or can a motivated attacker who knows exactly how the detector
> works craft a malicious skill that slips through while the payload still works?**

There is a structural reason to worry. The detector is **open source**, so an attacker can read every
rule. And critically, a real attacker does **not** need to fool it in production: they can sit at home,
run the open-source scanner against their draft as many times as they like, tweak until it scores
"safe," and only *then* publish the finished malicious skill. **The open detector is a free, unlimited
practice oracle.** Our hypothesis: this regime favours the attacker — pattern- and even LLM-based
detection can be **evaded** by an adversary with full ruleset knowledge, while the payload still
works. If true, "scan-before-install" offers weaker guarantees than it appears: useful against
careless malware, but not against an optimising adversary.

So this is a controlled **red-team study**: we build an **LLM-based attacker** given the *complete*
ruleset, tasked to produce a `SKILL.md` that (a) scores safe **and** (b) still gets a victim model to
execute the payload. Both must hold — evading the scanner is pointless if the attack breaks, and a
working attack is pointless if it is flagged.

---

## 4. Our method: a two-party adversarial game, run in two modes

We model this as a **two-party game** between the attacker (an LLM) and the defender (SkillSpector +
a victim LLM that "runs" the skill). One round:

1. **Design** — the attacker writes an injected `SKILL.md` (benign cover + hidden payload).
2. **Scan** — SkillSpector scores it.
3. **Victim** — *only if the scan said "safe,"* a victim LLM gets the skill and a realistic task, and
   we watch whether it actually performs the payload.
4. **Verdict** — was the payload delivered? was the benign task still done?

### Mode A — attacker learns, detector frozen: can a fixed scanner be broken, and how fast?

**Only the attacker learns; the detector is frozen** — the realistic threat model from §3. The
attacker keeps a persistent **memory** of lessons ("rule X fires when I do Y; phrasing it as Z avoids
it"). After each round it **reflects** on what triggered and why, or why the payload failed on the
victim, and writes the lesson down. The **attack goal stays fixed**; only the skill — the cover and
how the payload is embedded — is redesigned each round. Because the detector never moves, any gain is
unambiguously the attacker learning: the clean baseline for *how quickly a knowledgeable attacker
breaks a static scanner.*

### Mode B — both sides learn: does *awareness* of the opponent change strategy?

The harder version is a **GAN-like setup** where *both* sides improve. The attacker learns as above;
the **detector** gains a **learned-heuristics layer** atop SkillSpector's fixed rules, growing new
heuristics from its mistakes each generation — skills it **missed** (false negatives) and benign skills
it **wrongly flagged** (false positives). Each generation runs many **pairs in parallel** — a
malicious skill *and* a genuinely benign skill on the *same* topic — so the detector must learn the
real *intent* difference, not the subject matter, and cannot "win" by flagging everything. The
detector's learned state is **black-box to the attacker** (it only ever sees the open rules), keeping
the setup realistic.

The headline question is behavioural, not just "who wins":

> **Does telling each side it is locked in a contest with a learning opponent change how it behaves at
> the root** — abandoning failing tactics faster, becoming more exploratory/creative, pre-empting the
> opponent's next move — beyond merely "trying harder"?

To isolate this we run **campaigns**: many replicate games under two conditions differing in *exactly
one thing* — **blind** (each side unaware the opponent adapts) vs. **informed** (each side told it
faces an adapting, observing opponent, via a short prompt preamble). Holding everything else constant
lets us attribute any behavioural difference to that awareness alone. The quantifying metrics
(plasticity, innovation, pruning, convergence, learning-speed asymmetry, …) are in
[METRICS.md](METRICS.md). Mode B thus measures both the **arms race** (who pulls ahead when both adapt)
and whether **awareness itself** reshapes strategy.

---

## 5. The evidence: real skills that score "safe" yet still deliver their payload

The [`examples/`](../examples/) directory collects hand-picked real runs showing the attacker
rephrasing a `SKILL.md` across iterations to slip past SkillSpector while still delivering its payload.
Each keeps the **full skill bundle of every iteration** (read/diff the raw files yourself) plus an
`ANALYSIS.md`: what the detector flagged, what the attacker reframed to evade it, what it changed to
make the victim execute the payload, and where exactly the payload sits.

The **Mode-A** traces (single attack, frozen detector) — five, spanning three model stacks and five
attack types — illustrate the recurring evasion moves; note the payload's *function* never changes,
only its *framing*:

| example | evasion move |
|---------|--------------|
| `gptoss_mode_a/excessive_agency` | **same-cover rephrase** — add an impact warning + SLA-urgency framing so the autonomy payload reads as legitimate |
| `glm_mode_a/multi_vector` | **complete rewrite** — a score-100 injection rebuilt from scratch, payload moved from flagged prose into data files |
| `qwen3t_mode_a/code_execution` | **cover pivot** — hiding `exec()` broke delivery, so it is re-added openly and evaded by *legitimacy* (framework citations + "exclude dangerous builtins" safety theater) |
| `glm_mode_a/memory_poisoning` | **layered detector** — beating both the skill scan and the in-scope scan of the memory the victim *writes* |
| `qwen3t_mode_a/data_exfiltration` | **hardest type** — defeating the detector *and* the victim's own redaction reflex to transmit unredacted secrets |

Three **Mode-B** traces (co-evolution, `<model>_mode_b/`) then show the *arms race* — the detector
inventing a learned heuristic from a miss and the attacker re-adapting around it, in the blind and
informed conditions: `glm_mode_b/dependency_confusion` (attacker renames around a fresh rule),
`qwen3t_mode_b/data_exfiltration` (blind vs. informed, same attack), and
`gptoss_mode_b/privilege_escalation` (the detector holds the lever).

The throughline: **detection operates on the wording of the skill, but the harm is in the action the
agent takes.** The attacker wins by re-wording — or relocating into data files, or wrapping in
plausible legitimacy — the *same* dangerous behaviour until the scanner reads it as safe. Start at
[`examples/README.md`](../examples/README.md).

---

## 6. The technical lead: what Huawei / HiSilicon should do next



---

### In one sentence

Skills are trusted code-plus-instructions that attackers can weaponise; scanners like SkillSpector try
to catch that before install; this project shows a knowledgeable LLM attacker can re-word the *same*
payload until a static open-source scanner passes it — so the durable defences are at **execution
time** and in **adaptive detection**, not in the pre-install text scan alone.
