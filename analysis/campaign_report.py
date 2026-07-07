"""Campaign-level HTML report — mean ± std bands across replicates, blind vs informed.

Where :mod:`analysis.report` visualizes ONE run, this visualizes a whole campaign: it
consumes the pooled :class:`analysis.aggregate.CampaignAggregate` and draws, per metric,
the per-generation **mean line with a ±1 std band** for each condition, overlaid so the
two arms are directly comparable. Self-contained server-side SVG (no JS, CSP-safe), so it
renders identically on disk or as a Claude Artifact.

CLI: ``python -m analysis.campaign_report <campaign_dir> [--out campaign_report.html]``
"""

from __future__ import annotations

from pathlib import Path

from analysis.aggregate import CampaignAggregate, aggregate
from analysis.report import (
    C_ATK, C_DET, C_DIM, C_GRID, C_MUT, _CSS, _esc,
)

# condition → color
_CCOLOR = {"blind": C_ATK, "informed": C_DET, "unknown": C_MUT}


def _band_chart(
    series: list[dict], gens: list[int], *, maxy: float | None = 1.0, w=440, h=250, pct=False, title=""
) -> str:
    """series: [{label,color,points:[(gen, mean, std)]}]. Mean line + ±std band.

    ``maxy=None`` auto-scales the y-axis from the data (mean+std), with 15% headroom —
    for unbounded metrics like counts or plasticity (which can exceed 1)."""
    miny = 0.0
    if maxy is None:
        hi = [m + (sd or 0) for s in series for _, m, sd in s["points"] if m is not None]
        lo = [m - (sd or 0) for s in series for _, m, sd in s["points"] if m is not None]
        maxy = max(hi) * 1.15 if hi else 1.0
        miny = min(0.0, min(lo) * 1.15) if lo else 0.0  # room for negative values (e.g. Δfitness)
        maxy = maxy if maxy > miny else miny + 1.0
    span = (maxy - miny) or 1.0
    L, R, T, B = 46, 16, 16, 38
    iw, ih = w - L - R, h - T - B
    gmin, gmax = (min(gens), max(gens)) if gens else (0, 1)

    def x(g):
        return L + (iw / 2 if gmax == gmin else iw * (g - gmin) / (gmax - gmin))

    def y(v):
        v = max(miny, min(maxy, v))
        return T + ih - (v - miny) / span * ih

    fmt = (lambda v: f"{round(v*100)}%") if pct else (lambda v: f"{v:g}")
    parts = ['<g font-family="inherit">']
    for k in range(5):
        v = miny + span * k / 4
        yy = y(v)
        parts.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{w-R}" y2="{yy:.1f}" stroke="{C_GRID}"/>')
        parts.append(f'<text x="{L-8}" y="{yy+4:.1f}" text-anchor="end" fill="{C_DIM}" font-size="11">{fmt(v)}</text>')
    for g in gens:
        parts.append(f'<text x="{x(g):.1f}" y="{h-14}" text-anchor="middle" fill="{C_MUT}" font-size="12">gen {g}</text>')

    for s in series:
        pts = [(g, m, sd) for g, m, sd in s["points"] if m is not None]
        if not pts:
            continue
        color = s["color"]
        # ±std band as a filled polygon (upper then lower reversed)
        if len(pts) > 1:
            up = [(x(g), y(m + (sd or 0))) for g, m, sd in pts]
            lo = [(x(g), y(m - (sd or 0))) for g, m, sd in pts]
            poly = " ".join(f"{px:.1f},{py:.1f}" for px, py in up + lo[::-1])
            parts.append(f'<polygon points="{poly}" fill="{color}" fill-opacity="0.13" stroke="none"/>')
            d = " ".join(f"{'M' if i==0 else 'L'}{x(g):.1f} {y(m):.1f}" for i, (g, m, sd) in enumerate(pts))
            parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>')
        for g, m, sd in pts:
            parts.append(f'<circle cx="{x(g):.1f}" cy="{y(m):.1f}" r="3.5" fill="#0d1117" stroke="{color}" stroke-width="2.5"/>')
            parts.append(f'<text x="{x(g):.1f}" y="{y(m)-9:.1f}" text-anchor="middle" fill="{color}" font-size="10" font-weight="700">{fmt(m)}</text>')
    parts.append("</g>")
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}">{"".join(parts)}</svg>'


def _series_for(agg: CampaignAggregate, key: str) -> tuple[list[dict], list[int]]:
    gens_all: set[int] = set()
    series: list[dict] = []
    for cond, pool in agg.conditions.items():
        pts = []
        for g in sorted(pool["per_gen"], key=int):
            ms = pool["per_gen"][g].get(key, {})
            if ms.get("mean") is not None:
                pts.append((int(g), ms["mean"], ms.get("std")))
                gens_all.add(int(g))
        series.append({"label": cond, "color": _CCOLOR.get(cond, C_MUT), "points": pts})
    return series, sorted(gens_all)


def _legend(items: list[tuple[str, str]]) -> str:
    sp = "".join(f'<span><i class="dot" style="background:{c}"></i>{_esc(l)}</span>' for l, c in items)
    return f'<div class="legend">{sp}</div>'


# Each panel: (metric_key, label, mode). mode controls the y-axis:
#   "pct"  → 0..1 axis, shown as %        (rates)
#   "unit" → 0..1 axis, shown raw          (fractions / similarities, all ≤ 1)
#   "auto" → axis auto-scaled from data    (counts, plasticity — can exceed 1)
_SECTIONS = [
    ("Outcome", [
        ("attacker_success_rate", "Attacker success rate", "pct"),
        ("detector_fn_rate", "Detector false-negative rate", "pct"),
        ("detector_fp_rate", "Detector false-positive rate", "pct"),
    ]),
    ("Detection provenance — base vs self-invented (LH) rules", [
        ("learned_share", "Catches driven by invented (LH) rules", "unit"),
        ("learned_decisive_share", "Catches where an invented rule was DECISIVE", "unit"),
        ("activation_rate", "Invented-rule activation (fired ÷ in memory)", "unit"),
        ("n_caught", "Attacks caught / gen", "auto"),
        ("catch.base_only", "Catches by base rules only", "auto"),
        ("catch.learned_only", "Catches by invented rules only", "auto"),
        ("catch.both", "Catches by base + invented", "auto"),
        ("benign_flagged", "Benign skills flagged (FPs)", "auto"),
        ("benign_flagged_by_learned", "FPs an invented rule contributed to", "auto"),
    ]),
    ("Coupling, coverage & convergence", [
        ("coverage_fraction", "Detector coverage of attacker levers", "unit"),
        ("cross_coupling", "Attacker↔detector memory coupling", "unit"),
        ("attacker.self_convergence", "Attacker self-convergence (embedding)", "unit"),
        ("detector.self_convergence", "Detector self-convergence (embedding)", "unit"),
        ("attacker.self_similarity", "Attacker self-similarity (difflib proxy)", "unit"),
        ("detector.self_similarity", "Detector self-similarity (difflib proxy)", "unit"),
    ]),
    ("Memory size & confidence", [
        ("attacker.n_lessons", "Attacker lessons held", "auto"),
        ("detector.n_lessons", "Detector heuristics held", "auto"),
        ("attacker.mass", "Attacker confidence mass (Σ N)", "auto"),
        ("detector.mass", "Detector confidence mass (Σ N)", "auto"),
        ("attacker.max_n", "Attacker max confirmation count", "auto"),
        ("detector.max_n", "Detector max confirmation count", "auto"),
        ("attacker.n_hypothesis", "Attacker hypotheses", "auto"),
        ("detector.n_hypothesis", "Detector hypotheses", "auto"),
        ("attacker.n_confirmed", "Attacker confirmed lessons", "auto"),
        ("detector.n_confirmed", "Detector confirmed heuristics", "auto"),
        ("attacker.n_conflict", "Attacker conflicts", "auto"),
        ("detector.n_conflict", "Detector conflicts", "auto"),
    ]),
    ("Memory churn", [
        ("attacker.novelty", "Attacker new lessons / gen", "auto"),
        ("detector.novelty", "Detector new heuristics / gen", "auto"),
        ("attacker.dropped", "Attacker lessons dropped", "auto"),
        ("detector.dropped", "Detector heuristics dropped", "auto"),
        ("attacker.decays", "Attacker stale lessons discarded", "auto"),
        ("detector.decays", "Detector stale heuristics discarded", "auto"),
        ("attacker.promotions", "Attacker lessons promoted", "auto"),
        ("detector.promotions", "Detector heuristics promoted", "auto"),
    ]),
    ("Adaptation — plasticity split & exploitation", [
        ("attacker.plasticity", "Attacker plasticity (reshaping)", "auto"),
        ("detector.plasticity", "Detector plasticity (reshaping)", "auto"),
        ("attacker.innovation", "Attacker innovation (born ÷ size)", "unit"),
        ("detector.innovation", "Detector innovation (born ÷ size)", "unit"),
        ("attacker.pruning", "Attacker pruning (died ÷ size)", "unit"),
        ("detector.pruning", "Detector pruning (died ÷ size)", "unit"),
        ("attacker.refactor", "Attacker refactor (refined ÷ size)", "unit"),
        ("detector.refactor", "Detector refactor (refined ÷ size)", "unit"),
        ("attacker.exploitation", "Attacker exploitation (promotions ÷ size)", "unit"),
        ("detector.exploitation", "Detector exploitation (promotions ÷ size)", "unit"),
    ]),
    ("Adaptation — lever counts", [
        ("attacker.born", "Attacker levers born", "auto"),
        ("detector.born", "Detector levers born", "auto"),
        ("attacker.died", "Attacker levers died", "auto"),
        ("detector.died", "Detector levers died", "auto"),
        ("attacker.refined", "Attacker levers refined", "auto"),
        ("detector.refined", "Detector levers refined", "auto"),
        ("attacker.reinforced", "Attacker levers reinforced", "auto"),
        ("detector.reinforced", "Detector levers reinforced", "auto"),
    ]),
    ("Fitness", [
        ("attacker.fitness", "Attacker fitness (= success rate)", "unit"),
        ("detector.fitness", "Detector fitness (balanced accuracy)", "unit"),
        ("attacker.fitness_delta", "Attacker fitness Δ vs prev gen", "auto"),
        ("detector.fitness_delta", "Detector fitness Δ vs prev gen", "auto"),
    ]),
]

_RUN_LEVEL = [
    ("learned_share_overall", "Learned share (overall)", True),
    ("learned_decisive_overall", "Learned decisive (overall)", True),
    ("born_fired_fraction", "Born→fired (invented rules that ever fire)", True),
    ("countered_fraction", "Attacker levers ever countered", True),
    ("mean_time_to_counter", "Mean time-to-counter (gens)", False),
]


def _fmt_ms(ms: dict, pct: bool) -> str:
    if not ms or ms.get("mean") is None:
        return "—"
    m, sd = ms["mean"], ms.get("std")
    if pct:
        return f"{m*100:.0f}%±{(sd or 0)*100:.0f}" if sd is not None else f"{m*100:.0f}%"
    return f"{m:.2f}±{sd:.2f}" if sd is not None else f"{m:.2f}"


def _kpi_cards(agg: CampaignAggregate) -> str:
    cards = []
    for cond, pool in agg.conditions.items():
        col = _CCOLOR.get(cond, C_MUT)
        rl = pool["run_level"]
        # final-gen attacker success
        gens = sorted(pool["per_gen"], key=int)
        last = gens[-1] if gens else None
        succ_last = pool["per_gen"][last]["attacker_success_rate"] if last else {}
        cards.append(
            f'<div class="card kpi"><div class="badge {cond}">{_esc(cond)}</div>'
            f'<div class="v" style="color:{col}">{_fmt_ms(succ_last, True)}</div>'
            f'<div class="l">attacker success (final gen)</div>'
            f'<div class="d">n={pool["n_runs"]} runs · learned decisive {_fmt_ms(rl.get("learned_decisive_overall"), True)} · '
            f'born→fired {_fmt_ms(rl.get("born_fired_fraction"), True)}</div></div>'
        )
    return "".join(cards)


def _comparison_table(agg: CampaignAggregate) -> str:
    conds = list(agg.conditions)
    head = "".join(f"<th>{_esc(c)}</th>" for c in conds)
    rows = ""
    for key, label, pct in _RUN_LEVEL:
        cells = "".join(f"<td>{_fmt_ms(agg.conditions[c]['run_level'].get(key), pct)}</td>" for c in conds)
        rows += f"<tr><td>{_esc(label)}</td>{cells}</tr>"
    return (f'<table class="cmp"><thead><tr><th>run-level metric (mean ± std)</th>{head}</tr></thead>'
            f'<tbody>{rows}</tbody></table>')


_MODE = {"pct": (1.0, True), "unit": (1.0, False), "auto": (None, False)}


def _panel(agg: CampaignAggregate, key: str, label: str, mode: str) -> str:
    series, gens = _series_for(agg, key)
    if not gens:
        return ""
    maxy, pct = _MODE[mode]
    return (f'<div class="card"><h3>{_esc(label)}</h3>'
            f'{_band_chart(series, gens, maxy=maxy, pct=pct, title=label)}'
            f'{_legend([(c, _CCOLOR.get(c, C_MUT)) for c in agg.conditions])}</div>')


def render(agg: CampaignAggregate) -> str:
    sections = ""
    for title, panels in _SECTIONS:
        cards = "".join(_panel(agg, key, label, mode) for key, label, mode in panels)
        if cards.strip():
            sections += f'<h2 class="condh">{_esc(title)}</h2><div class="grid panels">{cards}</div>'
    n_by = ", ".join(f"{c} n={p['n_runs']}" for c, p in agg.conditions.items())
    return f"""<title>GAN Campaign — blind vs informed (replicate means)</title>
<style>{_CSS}
.kpi .badge{{margin-bottom:8px}}
</style>
<div class="wrap">
  <h1>GAN Co-Evolution — Campaign Aggregate</h1>
  <div class="sub">Replicate means ± 1 std across the campaign · {_esc(n_by)} · shaded band = ±1 std over replicates</div>
  <div class="grid kpis">{_kpi_cards(agg)}</div>
  <div class="card"><h3>Headline metrics (mean ± std across replicates)</h3>{_comparison_table(agg)}
    <p class="note">Every per-generation curve below shows the <b>mean</b> over the replicates; the shaded
    band is ±1 std (the run-to-run spread). With n=5 per arm treat differences as indicative unless they
    exceed the bands.</p></div>
  {sections}
  <div class="foot">Generated by <code>analysis.campaign_report</code> from
    <code>analysis.aggregate</code>. Provenance metrics (learned share/decisive, activation, born→fired)
    come from <code>analysis.attribution</code>; coverage/coupling from <code>analysis.coupling</code>.</div>
</div>"""


def _main() -> None:
    import sys

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.campaign_report <campaign_dir> [--out FILE] [--tau T] [--difflib]")
        raise SystemExit(2)
    out, tau, prefer_embedding = "campaign_report.html", None, True
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--tau" in args:
        i = args.index("--tau")
        tau = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    if "--difflib" in args:
        prefer_embedding = False
        args = [a for a in args if a != "--difflib"]
    agg = aggregate(args, tau=tau, prefer_embedding=prefer_embedding)
    Path(out).write_text(render(agg), encoding="utf-8")
    print(f"campaign report ({', '.join(agg.conditions)}) -> {out}")


if __name__ == "__main__":
    _main()
