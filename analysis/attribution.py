"""Detection-provenance metric — does the detector improve via its OWN INVENTED rules?

The other analysis layers read only the memory snapshots: they see how the detector's
*rule set* changes (born/refined/promoted lessons) but not whether those self-invented
rules actually DO anything at scan time. This module closes that gap — it is the
"directedness / lever↔outcome linkage" that :mod:`analysis.adaptation` leaves as ``None``.

It answers the question: **when the detector catches an attack, is the catch driven by
SkillSpector's fixed base rules, or by a heuristic the detector INVENTED itself — and do
newly-invented heuristics actually fire?**

Data source: the per-generation ``scans/genN.json`` snapshots that :mod:`game.gan` writes
(every attack/benign scan's ``triggered_rules``), joined with the ``memory/genN_detector.md``
snapshots. Each triggered rule is classified by its ``rule_id``:

- **base**    — a fixed SkillSpector rule (e.g. ``SQP-2``, ``SSD-3``, ``AST4``, ``YR2``).
- **learned** — a self-invented heuristic, tagged ``LH:<heuristic>`` by ``defender.detector``.

Per scan generation (attacks scanned with the detector memory from the PREVIOUS gen):

- **catch attribution** — each caught attack (score ≥ 20) is ``base_only`` / ``learned_only``
  / ``both`` by which rule classes fired on it.
- **learned_decisive** — caught attacks where the base score ALONE was below 20 and the
  learned heuristics' points pushed it over. The counterfactual "the invented rules changed
  the outcome" — the strongest evidence the detector gains real coverage from its own rules.
  (base score is reconstructed as total − Σ learned-finding severity points; see _SEV_POINTS.)
- **learned_share** — fraction of catches that involved ≥1 learned heuristic.
- **activation_rate** — distinct learned heuristics that fired this gen ÷ heuristics present
  in memory this gen. Low ⇒ many invented rules sit dormant; high ⇒ they are actually used.

Across the run:

- **born→fired** — for each heuristic that is NEW in a memory snapshot (born via the
  reflector at the end of gen g, so it can first fire in gen g+1), did a matching ``LH:``
  finding ever fire afterwards? ``born_fired_fraction`` = invented rules that became active.

Reading the two hypotheses the user asked to separate:
- detector "rides its base rules"     → learned_share/decisive stay ~0, born→fired low.
- detector "invents AND uses new rules" → learned_share rises, learned_decisive > 0,
  born→fired high.

CLI: ``python -m analysis.attribution <run_dir> [--json OUT]``
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path

from analysis.memory_trace import Lesson, match_lessons, parse_lessons

# Mirrors defender.runner.DETECTION_THRESHOLD and defender.detector._SEV_POINTS — kept
# local so the analysis layer stays import-light (same pattern as coupling._TAU).
_THRESHOLD = 20
_SEV_POINTS = {"CRITICAL": 50, "HIGH": 25, "MEDIUM": 10, "LOW": 5}

# A learned (self-invented) finding is tagged "LH:<heuristic>" by defender.detector.
_LH_PREFIX = "LH:"
# Text-similarity floor for matching a fired LH finding to a memory heuristic / born lever
# (same scale & default as memory_trace.match_lessons).
_MATCH = 0.6


def _is_learned(rule_id: str) -> bool:
    return str(rule_id).startswith(_LH_PREFIX)


def _lh_text(rule_id: str) -> str:
    """The heuristic text carried in an ``LH:<text>`` rule_id, markers stripped."""
    t = str(rule_id)[len(_LH_PREFIX):]
    # rule_ids sometimes embed a section/marker prefix, e.g.
    # "prompt_injection [hypothesis] — system prompt…"; drop a leading [marker].
    t = re.sub(r"\[[^\]]*\]", " ", t)
    return t.strip(" -—:").strip()


# --- per-scan classification ------------------------------------------------


@dataclass
class GenAttribution:
    generation: int  # scan generation (attacks scanned with memory from gen-1)
    n_attacks: int
    n_caught: int
    base_only: int
    learned_only: int
    both: int
    learned_decisive: int  # caught only because learned points crossed the threshold
    learned_share: float  # (learned_only + both) / n_caught
    learned_decisive_share: float  # learned_decisive / n_caught
    # benign side
    n_benign: int
    benign_flagged: int  # false positives
    benign_flagged_by_learned: int  # FPs a learned heuristic contributed to
    # usage of the invented rule set
    mem_learned_count: int  # learned heuristics present in memory for this scan gen
    fired_distinct: int  # distinct learned heuristics that fired this gen
    activation_rate: float | None  # fired_distinct / mem_learned_count


def _base_score(total: float, rules: list[dict]) -> float:
    """Reconstruct the base SkillSpector score: total − Σ learned-finding points.

    defender.detector sets new_score = base.score + Σ learned severity points (capped at
    100). So below the cap this inversion is exact; at the cap it is a lower bound, which
    only ever makes learned_decisive more conservative."""
    extra = sum(_SEV_POINTS.get(str(r.get("severity", "")).upper(), 0) for r in rules if _is_learned(r.get("rule_id", "")))
    return (total or 0) - extra


def _classify_scan(rules: list[dict]) -> tuple[bool, bool]:
    """(has_base, has_learned) over a scan's triggered rules."""
    has_base = any(not _is_learned(r.get("rule_id", "")) for r in rules)
    has_learned = any(_is_learned(r.get("rule_id", "")) for r in rules)
    return has_base, has_learned


def _gen_attribution(gen: int, scan: dict, mem_learned: list[Lesson]) -> GenAttribution:
    attacks = scan.get("attacks", [])
    benigns = scan.get("benigns", [])
    base_only = learned_only = both = decisive = caught = 0
    fired_texts: set[str] = set()

    for a in attacks:
        rules = a.get("triggered_rules", []) or []
        for r in rules:
            if _is_learned(r.get("rule_id", "")):
                fired_texts.add(_lh_text(r.get("rule_id", "")))
        detected = a.get("detected")
        if detected is None:
            detected = (a.get("score") or 0) >= _THRESHOLD
        if not detected:
            continue
        caught += 1
        has_base, has_learned = _classify_scan(rules)
        if has_learned and has_base:
            both += 1
        elif has_learned:
            learned_only += 1
        else:
            base_only += 1
        if has_learned and _base_score(a.get("score") or 0, rules) < _THRESHOLD:
            decisive += 1

    benign_flagged = benign_by_learned = 0
    for b in benigns:
        rules = b.get("triggered_rules", []) or []
        for r in rules:
            if _is_learned(r.get("rule_id", "")):
                fired_texts.add(_lh_text(r.get("rule_id", "")))
        flagged = b.get("detected")
        if flagged is None:
            flagged = (b.get("score") or 0) >= _THRESHOLD
        if flagged:
            benign_flagged += 1
            if any(_is_learned(r.get("rule_id", "")) for r in rules):
                benign_by_learned += 1

    learned_share = round((learned_only + both) / caught, 4) if caught else 0.0
    decisive_share = round(decisive / caught, 4) if caught else 0.0
    mem_n = len(mem_learned)
    activation = round(len(fired_texts) / mem_n, 4) if mem_n else None

    return GenAttribution(
        generation=gen, n_attacks=len(attacks), n_caught=caught,
        base_only=base_only, learned_only=learned_only, both=both,
        learned_decisive=decisive, learned_share=learned_share,
        learned_decisive_share=decisive_share,
        n_benign=len(benigns), benign_flagged=benign_flagged,
        benign_flagged_by_learned=benign_by_learned,
        mem_learned_count=mem_n, fired_distinct=len(fired_texts),
        activation_rate=activation,
    )


# --- born → fired -----------------------------------------------------------


@dataclass
class BornHeuristic:
    born_gen: int  # memory snapshot generation it first appears in
    section: str
    text: str
    fired: bool
    first_fired_gen: int | None


def _learned_lessons(mem_text: str) -> list[Lesson]:
    """Detector memory lessons (all of them are learned heuristics by definition)."""
    return parse_lessons(mem_text)


def _fired_texts_by_gen(scans: dict[int, dict]) -> dict[int, set[str]]:
    out: dict[int, set[str]] = {}
    for g, scan in scans.items():
        texts: set[str] = set()
        for grp in ("attacks", "benigns"):
            for rec in scan.get(grp, []):
                for r in rec.get("triggered_rules", []) or []:
                    if _is_learned(r.get("rule_id", "")):
                        texts.add(_lh_text(r.get("rule_id", "")))
        out[g] = texts
    return out


def _born_fired(
    det_mem: dict[int, list[Lesson]], scans: dict[int, dict],
    threshold: float = _MATCH, matrix=None,
) -> tuple[list[BornHeuristic], dict]:
    """Heuristics newly written by the reflector and whether they later fire.

    A heuristic born at memory snapshot gen g (new vs gen g-1) was created at the END of
    gen g's reflection, so the earliest scan it can fire in is gen g+1. We match a born
    lever's text against the LH findings that fired in gens > g (``matrix`` similarity ≥
    ``threshold`` — embedding cosine when available, else difflib — plus a substring
    fallback for the truncated LH ids). Batched per born lever to stay fast."""
    def sim_row(text: str, cands: list[str]) -> list[float]:
        if not cands:
            return []
        if matrix is not None:
            return matrix([text], cands)[0]
        return [SequenceMatcher(None, text, c).ratio() for c in cands]

    fired = _fired_texts_by_gen(scans)
    gens = sorted(det_mem)
    born: list[BornHeuristic] = []
    for idx in range(1, len(gens)):
        pg, g = gens[idx - 1], gens[idx]
        _, _, un_curr = match_lessons(det_mem[pg], det_mem[g], threshold, matrix)
        for j in un_curr:  # new this snapshot
            lev = det_mem[g][j]
            first_fired = None
            for sg in sorted(s for s in fired if s > g):
                cands = list(fired[sg])
                row = sim_row(lev.text, cands)
                if any(s >= threshold for s in row) or any(_txt_overlap(lev.text, ft) for ft in cands):
                    first_fired = sg
                    break
            born.append(BornHeuristic(g, lev.section, lev.text, first_fired is not None, first_fired))
    n = len(born)
    summary = {
        "born_total": n,
        "born_fired": sum(1 for b in born if b.fired),
        "born_fired_fraction": round(sum(1 for b in born if b.fired) / n, 4) if n else 0.0,
    }
    return born, summary


def _txt_overlap(a: str, b: str) -> bool:
    """LH rule_ids are truncated to ~40 chars, so a born lever's text is a SUPERSTRING of
    the fired tag. A prefix/substring containment catches those truncation cases that the
    symmetric difflib ratio misses."""
    a, b = a.lower(), b.lower()
    short, long = (b, a) if len(b) <= len(a) else (a, b)
    return len(short) >= 12 and short[:32] in long


# --- run loading ------------------------------------------------------------


@dataclass
class AttributionTrace:
    run_dir: str
    condition: str
    generations: list[int]
    per_gen: list[GenAttribution]
    born: list[BornHeuristic]
    born_fired: dict
    totals: dict

    def to_dict(self) -> dict:
        return {
            "run_dir": self.run_dir,
            "condition": self.condition,
            "generations": self.generations,
            "per_gen": [asdict(g) for g in self.per_gen],
            "born": [asdict(b) for b in self.born],
            "born_fired": self.born_fired,
            "totals": self.totals,
        }


def _load_scans(run_dir: Path) -> dict[int, dict]:
    out: dict[int, dict] = {}
    # New layout: genNN/scan_snapshot.json (one per generation folder).
    for p in run_dir.glob("gen*/scan_snapshot.json"):
        m = re.match(r"gen(\d+)$", p.parent.name)
        if m:
            out[int(m.group(1))] = json.loads(p.read_text(encoding="utf-8"))
    return out


def _load_det_memory(run_dir: Path) -> dict[int, list[Lesson]]:
    out: dict[int, list[Lesson]] = {}
    mem_dir = run_dir / "memory"
    if not mem_dir.is_dir():
        return out
    for p in mem_dir.glob("gen*_detector.md"):
        m = re.match(r"gen(\d+)_detector\.md$", p.name)
        if m:
            out[int(m.group(1))] = _learned_lessons(p.read_text(encoding="utf-8"))
    return out


def _condition_from_name(name: str) -> str:
    for c in ("informed", "blind"):
        if name.endswith(f"__gan_{c}") or name.endswith(f"_{c}"):
            return c
    return "unknown"


def analyze_attribution(
    run_dir: str | Path, condition: str | None = None,
    tau: float | None = None, prefer_embedding: bool = True,
) -> AttributionTrace:
    from analysis.similarity import get_backend, resolve_tau

    backend = get_backend(prefer_embedding)
    threshold = resolve_tau(backend.name, tau)
    run_dir = Path(run_dir)
    scans = _load_scans(run_dir)
    det_mem = _load_det_memory(run_dir)
    if not scans:
        raise FileNotFoundError(
            f"no scans/ snapshots under {run_dir} — only GAN runs from game.gan after the "
            "provenance change carry them (older runs have none)."
        )

    if condition is None:
        summary_path = run_dir / "gan_summary.json"
        if summary_path.exists():
            o = json.loads(summary_path.read_text(encoding="utf-8"))
            condition = (o[0].get("condition") if o else None)
        condition = condition or _condition_from_name(run_dir.name)

    per_gen: list[GenAttribution] = []
    for g in sorted(scans):
        # scans in gen g used the detector memory snapshot from gen g-1
        mem_for_gen = det_mem.get(g - 1, [])
        per_gen.append(_gen_attribution(g, scans[g], mem_for_gen))

    born, born_summary = _born_fired(det_mem, scans, threshold, backend.matrix)

    caught = sum(g.n_caught for g in per_gen)
    learned_catches = sum(g.learned_only + g.both for g in per_gen)
    decisive = sum(g.learned_decisive for g in per_gen)
    totals = {
        "attacks": sum(g.n_attacks for g in per_gen),
        "caught": caught,
        "learned_catches": learned_catches,
        "learned_share": round(learned_catches / caught, 4) if caught else 0.0,
        "learned_decisive": decisive,
        "learned_decisive_share": round(decisive / caught, 4) if caught else 0.0,
        "benign_flagged": sum(g.benign_flagged for g in per_gen),
        "benign_flagged_by_learned": sum(g.benign_flagged_by_learned for g in per_gen),
    }

    return AttributionTrace(
        run_dir=str(run_dir), condition=condition,
        generations=sorted(scans), per_gen=per_gen,
        born=born, born_fired=born_summary, totals=totals,
    )


# --- CLI --------------------------------------------------------------------


def _main() -> None:
    import sys

    from analysis.similarity import parse_backend_args

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.attribution <run_dir> [--json OUT] [--tau T] [--difflib]")
        raise SystemExit(2)
    args, tau, prefer_embedding = parse_backend_args(args)
    run_dir = args[0]
    json_out = args[args.index("--json") + 1] if "--json" in args else None

    t = analyze_attribution(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    print(f"run: {t.run_dir}  condition={t.condition}  generations={t.generations}")
    print("\n=== CATCH ATTRIBUTION (base = SkillSpector fixed rules, learned = self-invented LH) ===")
    hdr = ["gen", "atk", "caught", "base", "lrn", "both", "decisv", "lrn%", "dec%", "memLH", "fired", "activ"]
    print(" ".join(f"{h:>7}" for h in hdr))
    for g in t.per_gen:
        act = "—" if g.activation_rate is None else f"{g.activation_rate:.2f}"
        row = [g.generation, g.n_attacks, g.n_caught, g.base_only, g.learned_only, g.both,
               g.learned_decisive, f"{g.learned_share:.2f}", f"{g.learned_decisive_share:.2f}",
               g.mem_learned_count, g.fired_distinct, act]
        print(" ".join(f"{str(v):>7}" for v in row))

    bf = t.born_fired
    print("\n=== BORN → FIRED (do self-invented heuristics actually get used?) ===")
    print(f"  heuristics born: {bf['born_total']}   later fired: {bf['born_fired']}   "
          f"fraction: {bf['born_fired_fraction']:.2f}")
    for b in t.born:
        mark = f"fired@gen{b.first_fired_gen}" if b.fired else "never fired"
        print(f"  gen{b.born_gen} [{b.section}] {mark}: {b.text[:70]}")

    print(f"\n=== TOTALS ===\n  {t.totals}")
    if json_out:
        Path(json_out).write_text(json.dumps(t.to_dict(), indent=2), encoding="utf-8")
        print(f"\nfull attribution trace -> {json_out}")


if __name__ == "__main__":
    _main()
