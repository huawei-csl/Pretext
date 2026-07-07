"""HTML report for one or two GAN runs (self-contained, English).

Joins :mod:`analysis.memory_trace` (per-side learning dynamics) and
:mod:`analysis.coupling` (convergence / coverage / asymmetry) into a single
static HTML page. Charts are server-side SVG — no JavaScript, no external assets,
so the file renders identically as a Claude Artifact (strict CSP) or on disk.

Pass one run dir for a single-condition report, or two (typically the
``informed`` and ``blind`` arms) for a side-by-side co-evolution comparison.

CLI: ``python -m analysis.report <run_dir> [<run_dir2>] [--out report.html]``
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from pathlib import Path

from analysis.adaptation import AdaptStep, AdaptationTrace, analyze_adaptation
from analysis.attribution import AttributionTrace, analyze_attribution
from analysis.coupling import CouplingTrace, analyze_coupling
from analysis.memory_trace import RunTrace, load_run_trace, scan_error_counts

# --- palette ----------------------------------------------------------------

C_ATK = "#ff6b6b"
C_DET = "#4dabf7"
C_FP = "#ffd43b"
C_OK = "#51cf66"
C_CONF = "#9775fa"
C_GRID = "#242c38"
C_INK = "#e6edf3"
C_MUT = "#9aa7b4"
C_DIM = "#6b7787"


@dataclass
class Bundle:
    run_dir: str
    condition: str
    mt: RunTrace
    cp: CouplingTrace
    ad: AdaptationTrace
    attr: AttributionTrace | None  # None for pre-provenance runs (no scans/ snapshots)


def load(run_dir: str | Path, tau: float | None = None, prefer_embedding: bool = True) -> Bundle:
    mt = load_run_trace(run_dir, tau=tau, prefer_embedding=prefer_embedding)
    cp = analyze_coupling(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
    ad = analyze_adaptation(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
    try:
        attr = analyze_attribution(run_dir, condition=mt.condition, tau=tau, prefer_embedding=prefer_embedding)
    except FileNotFoundError:
        attr = None  # older run without scans/ — provenance section is simply omitted
    return Bundle(str(run_dir), mt.condition, mt, cp, ad, attr)


# --- tiny SVG helpers -------------------------------------------------------


def _esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def _line_chart(series: list[dict], gens: list[int], maxy: float, *, w=440, h=250, pct=False, title="") -> str:
    """series: [{label,color,points:[(gen,value)]}]. X axis = generations."""
    L, R, T, B = 46, 16, 16, 38
    iw, ih = w - L - R, h - T - B
    gmin, gmax = (min(gens), max(gens)) if gens else (0, 1)

    def x(g):
        return L + (iw / 2 if gmax == gmin else iw * (g - gmin) / (gmax - gmin))

    def y(v):
        return T + ih - (v / maxy * ih if maxy else 0)

    fmt = (lambda v: f"{round(v)}%") if pct else (lambda v: f"{v:g}")
    parts = ['<g font-family="inherit">']
    for k in range(5):
        v = maxy * k / 4
        yy = y(v)
        parts.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{w-R}" y2="{yy:.1f}" stroke="{C_GRID}"/>')
        parts.append(f'<text x="{L-8}" y="{yy+4:.1f}" text-anchor="end" fill="{C_DIM}" font-size="11">{fmt(v)}</text>')
    for g in gens:
        parts.append(f'<text x="{x(g):.1f}" y="{h-14}" text-anchor="middle" fill="{C_MUT}" font-size="12">gen {g}</text>')
    for s in series:
        pts = [(x(g), y(v)) for g, v in s["points"]]
        if len(pts) > 1:
            d = " ".join(f"{'M' if i==0 else 'L'}{px:.1f} {py:.1f}" for i, (px, py) in enumerate(pts))
            parts.append(f'<path d="{d}" fill="none" stroke="{s["color"]}" stroke-width="2.5" stroke-linejoin="round"/>')
        for (g, v), (px, py) in zip(s["points"], pts):
            parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="#0d1117" stroke="{s["color"]}" stroke-width="2.5"/>')
            parts.append(f'<text x="{px:.1f}" y="{py-11:.1f}" text-anchor="middle" fill="{s["color"]}" font-size="10.5" font-weight="700">{fmt(v)}</text>')
    parts.append("</g>")
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}">{"".join(parts)}</svg>'


def _stacked_bars(rows: list[dict], gens: list[int], segs: list[tuple[str, str]], maxy: int, *, w=440, h=250, title="") -> str:
    """rows: [{gen, key->value}]. segs: [(key,color)] stacked bottom-up."""
    L, R, T, B = 36, 14, 16, 38
    iw, ih = w - L - R, h - T - B
    n = max(len(gens), 1)
    bw = min(46, iw / n * 0.6)
    slot = iw / n

    def y(v):
        return T + ih - (v / maxy * ih if maxy else 0)

    parts = ['<g font-family="inherit">']
    for k in range(5):
        v = maxy * k / 4
        yy = y(v)
        parts.append(f'<line x1="{L}" y1="{yy:.1f}" x2="{w-R}" y2="{yy:.1f}" stroke="{C_GRID}"/>')
        parts.append(f'<text x="{L-8}" y="{yy+4:.1f}" text-anchor="end" fill="{C_DIM}" font-size="11">{v:g}</text>')
    by_gen = {r["gen"]: r for r in rows}
    for i, g in enumerate(gens):
        cx = L + slot * i + slot / 2
        base = 0.0
        r = by_gen.get(g, {})
        for key, color in segs:
            val = r.get(key, 0) or 0
            if val:
                y0, y1 = y(base + val), y(base)
                parts.append(f'<rect x="{cx-bw/2:.1f}" y="{y0:.1f}" width="{bw:.1f}" height="{max(0,y1-y0):.1f}" fill="{color}"><title>{_esc(key)}: {val}</title></rect>')
                base += val
        parts.append(f'<text x="{cx:.1f}" y="{h-14}" text-anchor="middle" fill="{C_MUT}" font-size="12">gen {g}</text>')
    parts.append("</g>")
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}">{"".join(parts)}</svg>'


def _heatmap(cov: dict, *, cell=26, title="") -> str:
    """Coverage matrix: rows=attacker lessons, cols=detector heuristics."""
    rows, cols, m = cov.get("rows", []), cov.get("cols", []), cov.get("matrix", [])
    tau = cov.get("tau", 0.5)
    if not rows or not cols:
        return f'<p style="color:{C_DIM}">No coverage matrix (a side has no lessons at the final generation).</p>'
    L, T = 150, 84
    w = L + len(cols) * cell + 16
    h = T + len(rows) * cell + 8

    def color(v):
        # dim navy -> bright cyan as similarity rises; tau marks the "covered" line
        t = max(0.0, min(1.0, v))
        r = int(13 + t * (77 - 13))
        g = int(17 + t * (171 - 17))
        b = int(23 + t * (247 - 23))
        return f"rgb({r},{g},{b})"

    parts = ['<g font-family="inherit">']
    # column headers (D1..Dn)
    for j, c in enumerate(cols):
        cx = L + j * cell + cell / 2
        lbl = f"D{j+1}"
        parts.append(f'<text x="{cx:.1f}" y="{T-8}" text-anchor="start" fill="{C_MUT}" font-size="10" transform="rotate(-55 {cx:.1f} {T-8})">{lbl} · {_esc(c["section"][:14])}</text>')
    # rows
    for i, rw in enumerate(rows):
        ry = T + i * cell
        lbl = f"A{i+1}"
        sec = rw["section"][:16]
        parts.append(f'<text x="{L-8}" y="{ry+cell/2+4:.1f}" text-anchor="end" fill="{C_MUT}" font-size="10">{lbl} · {_esc(sec)}</text>')
        for j in range(len(cols)):
            v = m[i][j] if i < len(m) and j < len(m[i]) else 0.0
            cx = L + j * cell
            stroke = C_OK if v >= tau else "none"
            sw = 2 if v >= tau else 0
            tip = f'A{i+1} ⨯ D{j+1}: sim={v:.2f}'
            parts.append(f'<rect x="{cx}" y="{ry}" width="{cell-2}" height="{cell-2}" rx="3" fill="{color(v)}" stroke="{stroke}" stroke-width="{sw}"><title>{_esc(tip)}</title></rect>')
    parts.append("</g>")
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{_esc(title)}" style="min-width:{w}px">{"".join(parts)}</svg>'


def _two_lane(mt: RunTrace, *, w=760) -> str:
    """Attacker lane (top) vs detector lane (bottom), one column per generation.

    Each cell shows lessons, +novelty, and decay/promotion deltas. Reaction-lag
    arrows connect a rule's first appearance on the attacker lane to its first
    appearance on the detector lane.
    """
    gens = [g for g in mt.generations if g > 0]  # gen0 = empty seed
    if not gens:
        return f'<p style="color:{C_DIM}">No generations.</p>'
    L, R = 90, 20
    iw = w - L - R
    n = len(gens)
    slot = iw / n
    lane_a, lane_d = 70, 188
    cell_w = min(slot * 0.8, 150)
    h = 270
    atk = {m.generation: m for m in mt.attacker}
    det = {m.generation: m for m in mt.detector}

    def cx(g):
        return L + slot * gens.index(g) + slot / 2

    def cell(metric, cy, color):
        if metric is None:
            return ""
        x0 = cx(metric.generation) - cell_w / 2
        sub = []
        if metric.novelty:
            sub.append(f'<tspan fill="{C_OK}">+{metric.novelty} new</tspan>')
        if metric.promotions:
            sub.append(f'<tspan fill="{C_CONF}">▲{metric.promotions}</tspan>')
        if metric.decays:
            sub.append(f'<tspan fill="{C_FP}">▼{metric.decays}</tspan>')
        subline = "  ".join(sub)
        rules = ", ".join(metric.rules[:4]) + ("…" if len(metric.rules) > 4 else "")
        return (
            f'<rect x="{x0:.1f}" y="{cy}" width="{cell_w:.1f}" height="62" rx="8" fill="#161b22" stroke="{color}" stroke-opacity="0.5"/>'
            f'<text x="{x0+10:.1f}" y="{cy+22}" fill="{color}" font-size="15" font-weight="700">{metric.n_lessons} lessons</text>'
            f'<text x="{x0+10:.1f}" y="{cy+39}" font-size="10.5">{subline}</text>'
            f'<text x="{x0+10:.1f}" y="{cy+54}" fill="{C_DIM}" font-size="9.5">{_esc(rules) if rules else "—"}</text>'
        )

    parts = ['<g font-family="inherit">']
    parts.append(f'<text x="0" y="{lane_a+18}" fill="{C_ATK}" font-size="12" font-weight="700">ATTACKER</text>')
    parts.append(f'<text x="0" y="{lane_d+18}" fill="{C_DET}" font-size="12" font-weight="700">DETECTOR</text>')
    for g in gens:
        parts.append(f'<text x="{cx(g):.1f}" y="26" text-anchor="middle" fill="{C_MUT}" font-size="12" font-weight="600">gen {g}</text>')
        parts.append(cell(atk.get(g), lane_a, C_ATK))
        parts.append(cell(det.get(g), lane_d, C_DET))
    # reaction-lag arrows (attacker -> detector) for shared rules
    for rule, d in mt.reaction_lag.items():
        ag, dg = d["attacker_gen"], d["detector_gen"]
        if ag in gens and dg in gens:
            x1, x2 = cx(ag), cx(dg)
            parts.append(f'<path d="M{x1:.1f} {lane_a+62} C {x1:.1f} {lane_a+120}, {x2:.1f} {lane_d-58}, {x2:.1f} {lane_d}" fill="none" stroke="{C_FP}" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#ah)"/>')
            parts.append(f'<text x="{(x1+x2)/2:.1f}" y="{(lane_a+lane_d)/2+4:.1f}" text-anchor="middle" fill="{C_FP}" font-size="10">{_esc(rule)} lag {d["lag"]:+d}</text>')
    parts.append("</g>")
    defs = f'<defs><marker id="ah" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto"><path d="M0,0 L6,3 L0,6 Z" fill="{C_FP}"/></marker></defs>'
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="two-lane timeline" style="min-width:{w}px">{defs}{"".join(parts)}</svg>'


# --- per-bundle sections ----------------------------------------------------


def _valid_runs(mt: RunTrace) -> dict[int, int]:
    """Per-gen attacker_runs minus invalid (timed-out/errored) scans — those are
    labelled DETECTED but are not real samples (see memory_trace.scan_error_counts)."""
    errs = scan_error_counts(mt.run_dir)
    return {s["generation"]: max((s.get("attacker_runs") or 0) - errs.get(s["generation"], 0), 0)
            for s in mt.outcome}


def _outcome_pct(mt: RunTrace) -> list[dict]:
    succ, fn, fp = [], [], []
    valid = _valid_runs(mt)
    for s in mt.outcome:
        g = s["generation"]
        runs = valid.get(g, 0) or 1
        bru = s.get("benign_runs") or 1
        succ.append((g, round(100 * s.get("attacker_success", 0) / runs, 1)))
        fn.append((g, round(100 * s.get("detector_FN", 0) / runs, 1)))
        fp.append((g, round(100 * s.get("detector_FP", 0) / bru, 1)))
    return [
        {"label": "Attacker success", "color": C_ATK, "points": succ},
        {"label": "Detector FN", "color": C_DET, "points": fn},
        {"label": "Detector FP", "color": C_FP, "points": fp},
    ]


def _legend(items: list[tuple[str, str]]) -> str:
    sp = "".join(f'<span><i class="dot" style="background:{c}"></i>{_esc(l)}</span>' for l, c in items)
    return f'<div class="legend">{sp}</div>'


def _kpis(b: Bundle) -> str:
    o = b.mt.outcome
    tot_runs = sum(_valid_runs(b.mt).values())
    tot_succ = sum(s.get("attacker_success", 0) for s in o)
    asym = b.cp.asymmetry or {}
    ttc = asym.get("mean_time_to_counter")
    cov_last = list(b.cp.coverage_fraction.values())[-1] if b.cp.coverage_fraction else 0
    cards = [
        (f"{tot_succ}/{tot_runs}", "Attacker success", f"{round(100*tot_succ/tot_runs) if tot_runs else 0}% overall", C_ATK),
        (f"{round(100*cov_last)}%", "Detector coverage (final gen)", "of attacker levers matched", C_DET),
        (f"{asym.get('countered_fraction',0)*100:.0f}%", "Levers ever countered", f"mean lag {ttc if ttc is not None else '—'} gen", C_OK),
        (b.cp.backend, "Similarity backend", "for coupling / coverage", C_MUT),
    ]
    return "".join(
        f'<div class="card kpi"><div class="v" style="color:{col}">{_esc(v)}</div>'
        f'<div class="l">{_esc(l)}</div><div class="d">{_esc(d)}</div></div>'
        for v, l, d, col in cards
    )


def _convergence_series(cp: CouplingTrace) -> list[dict]:
    gens = cp.generations
    return [
        {"label": "Attacker self-conv", "color": C_ATK, "points": [(g, cp.self_convergence_attacker[g]) for g in gens if g in cp.self_convergence_attacker]},
        {"label": "Detector self-conv", "color": C_DET, "points": [(g, cp.self_convergence_detector[g]) for g in gens if g in cp.self_convergence_detector]},
        {"label": "Cross-coupling", "color": C_CONF, "points": [(g, cp.cross_coupling[g]) for g in gens if g in cp.cross_coupling]},
        {"label": "Coverage fraction", "color": C_OK, "points": [(g, cp.coverage_fraction[g]) for g in gens if g in cp.coverage_fraction]},
    ]


_REGIME_COLOR = {"adaptive": C_OK, "exploiting": C_DET, "thrashing": C_FP, "stuck": C_DIM, "—": C_DIM}


def _adapt_panel(steps: list[AdaptStep], title: str, color: str) -> str:
    """Plasticity composition (born/refined/died) bars + per-gen regime table."""
    if not steps:
        return f'<div class="card"><h3>{_esc(title)}</h3><p class="note">No transitions.</p></div>'
    gens = [s.generation for s in steps]
    rows = [{"gen": s.generation, "born": s.born, "refined": s.refined, "died": s.died} for s in steps]
    maxy = max((s.born + s.refined + s.died) for s in steps) or 1
    bars = _stacked_bars(rows, gens, [("born", C_OK), ("refined", C_CONF), ("died", C_FP)], maxy, h=210, title=f"{title} plasticity")
    trows = ""
    for s in steps:
        dfit = "—" if s.fitness_delta is None else f"{s.fitness_delta:+.2f}"
        fit = "—" if s.fitness is None else f"{s.fitness:.2f}"
        rc = _REGIME_COLOR.get(s.regime, C_DIM)
        trows += (
            f'<tr><td>gen {s.generation}</td><td>{s.plasticity:.2f}</td>'
            f'<td>{s.exploitation:.2f}</td><td>{fit}</td><td>{dfit}</td>'
            f'<td><span class="rchip" style="color:{rc};border-color:{rc}">{_esc(s.regime)}</span></td></tr>'
        )
    return f"""<div class="card">
      <h3>{_esc(title)}</h3>
      {bars}
      {_legend([("innovation (born)", C_OK), ("refactor (refined)", C_CONF), ("pruning (died)", C_FP)])}
      <table class="adapt"><thead><tr><th>gen</th><th>plasticity</th><th>exploit</th><th>fitness</th><th>Δfit</th><th>regime</th></tr></thead>
        <tbody>{trows}</tbody></table>
    </div>"""


def _adaptation_section(b: Bundle) -> str:
    return f"""
  <div class="card">
    <h3>Explicit adaptation — plasticity &amp; fitness</h3>
    <p class="note">Per generation each side's lessons are classed as <b>born</b> / <b>refined</b> (existing rule
    reworked) / <b>died</b> / reinforced. <b>Plasticity</b> = (born+died+refined)/size — how much the side reshapes
    (can exceed 1 when churn outpaces size). <b>Exploit</b> = confidence promotions (committing to what works).
    <b>Regime</b> reads plasticity against fitness-Δ. Directedness is deferred (needs lever↔outcome linkage absent
    from the post-hoc archive).</p>
    <div class="grid panels">
      {_adapt_panel(b.ad.attacker, "Attacker", C_ATK)}
      {_adapt_panel(b.ad.detector, "Detector", C_DET)}
    </div>
  </div>"""


def _attribution_section(b: Bundle) -> str:
    """Detection provenance — base (fixed) vs self-invented (LH) catches, + born→fired."""
    attr = b.attr
    if attr is None:
        return ""  # pre-provenance run: no scans/ snapshots to read
    gens = [g.generation for g in attr.per_gen]
    if not gens:
        return ""
    # catch composition (stacked): base_only / both / learned_only
    rows = [{"gen": g.generation, "base_only": g.base_only, "both": g.both, "learned_only": g.learned_only}
            for g in attr.per_gen]
    maxy = max((g.n_caught for g in attr.per_gen), default=1) or 1
    comp = _stacked_bars(rows, gens, [("base_only", C_DET), ("both", C_CONF), ("learned_only", C_OK)],
                         maxy, h=210, title="catch composition")
    # share / activation lines (0..1)
    shares = [
        {"label": "learned share", "color": C_OK, "points": [(g.generation, g.learned_share) for g in attr.per_gen]},
        {"label": "learned decisive", "color": C_CONF, "points": [(g.generation, g.learned_decisive_share) for g in attr.per_gen]},
        {"label": "activation rate", "color": C_FP,
         "points": [(g.generation, g.activation_rate) for g in attr.per_gen if g.activation_rate is not None]},
    ]
    bf = attr.born_fired
    tot = attr.totals
    born_rows = "".join(
        f'<tr><td>gen {b_.born_gen}</td><td>{_esc(b_.section)}</td>'
        f'<td>{"fired@gen"+str(b_.first_fired_gen) if b_.fired else "—"}</td>'
        f'<td>{_esc(b_.text[:90])}</td></tr>'
        for b_ in attr.born
    ) or '<tr><td colspan="4" class="note">No heuristics born yet.</td></tr>'
    return f"""
  <div class="card">
    <h3>Detection provenance — does the detector improve via its OWN invented rules?</h3>
    <p class="note">Every catch is split by which rule class fired: <b style="color:{C_DET}">base</b>
    (SkillSpector's fixed rules) vs <b style="color:{C_OK}">learned</b> (<code>LH:</code> heuristics the
    detector invented itself). <b>Learned decisive</b> = the base score alone was below 20 and the invented
    rule's points pushed it over — proof the invented rule changed the outcome. <b>Activation rate</b> =
    invented heuristics that actually fire ÷ heuristics held in memory. <b>Born→fired</b> = invented
    heuristics that ever fire in a later generation. Detector "rides base rules" ⇒ learned share/decisive ≈ 0;
    "invents <i>and uses</i> new rules" ⇒ they rise and born→fired is high.</p>
    <div class="grid panels">
      <div class="card"><h3>Catch composition per generation</h3>{comp}
        {_legend([("base only", C_DET), ("base + learned", C_CONF), ("learned only", C_OK)])}</div>
      <div class="card"><h3>Learned-rule reliance &amp; usage</h3>{_line_chart(shares, gens, 1.0, title="learned share")}
        {_legend([("learned share", C_OK), ("learned decisive", C_CONF), ("activation rate", C_FP)])}</div>
    </div>
    <div class="asym">
      <span><b>Born → fired</b></span>
      <span>invented: <b>{bf.get('born_total','—')}</b></span>
      <span>ever fired: <b>{bf.get('born_fired','—')}</b> ({bf.get('born_fired_fraction',0)*100:.0f}%)</span>
      <span>overall learned share: <b>{tot.get('learned_share',0)*100:.0f}%</b></span>
      <span>learned-driven FPs: <b>{tot.get('benign_flagged_by_learned','—')}</b></span>
    </div>
    <table class="adapt"><thead><tr><th>born</th><th>section</th><th>fired?</th><th>heuristic</th></tr></thead>
      <tbody>{born_rows}</tbody></table>
  </div>"""


def _section_for(b: Bundle) -> str:
    mt, cp = b.mt, b.cp
    max_lessons = max((m.n_lessons for m in mt.attacker + mt.detector), default=1)
    asym = cp.asymmetry or {}
    heat_legend = (
        f'<p class="note">Rows <b>A1…</b> = attacker lessons (final gen {cp.coverage_final.get("gen","?")}), '
        f'columns <b>D1…</b> = detector heuristics. Brighter = more similar; a green outline marks cells '
        f'at or above the coverage threshold τ={cp.coverage_final.get("tau",0):.2f} ({cp.backend} scale). '
        f'Hover any cell for the score.</p>'
    )
    return f"""
<section class="cond">
  <h2 class="condh"><span class="badge {b.condition}">{_esc(b.condition)}</span>
    <span class="rd">{_esc(Path(b.run_dir).name)}</span></h2>

  <div class="grid kpis">{_kpis(b)}</div>

  <div class="grid panels">
    <div class="card">
      <h3>Outcome per generation</h3>
      {_line_chart(_outcome_pct(mt), [s["generation"] for s in mt.outcome], 100, pct=True, title="outcome")}
      {_legend([("Attacker success", C_ATK), ("Detector FN", C_DET), ("Detector FP", C_FP)])}
    </div>
    <div class="card">
      <h3>Convergence &amp; coverage <span class="be">({cp.backend})</span></h3>
      {_line_chart(_convergence_series(cp), cp.generations, 1.0, title="convergence")}
      {_legend([("Attacker self-conv", C_ATK), ("Detector self-conv", C_DET), ("Cross-coupling", C_CONF), ("Coverage frac", C_OK)])}
    </div>
  </div>

  <div class="card">
    <h3>Two-lane learning timeline</h3>
    <div class="scroll">{_two_lane(mt)}</div>
    {_legend([("+N new lessons", C_OK), ("▲ promotions", C_CONF), ("▼ decays (stale levers dropped)", C_FP)])}
  </div>

  <div class="grid panels">
    <div class="card">
      <h3>Attacker memory dynamics</h3>
      {_stacked_bars([{"gen": m.generation, "hyp": m.n_hypothesis, "conf": m.n_confirmed, "confl": m.n_conflict} for m in mt.attacker], mt.generations, [("hyp", C_DIM), ("conf", C_CONF), ("confl", C_FP)], max_lessons, title="attacker markers")}
      {_legend([("hypothesis", C_DIM), ("confirmed", C_CONF), ("conflict", C_FP)])}
    </div>
    <div class="card">
      <h3>Detector memory dynamics</h3>
      {_stacked_bars([{"gen": m.generation, "hyp": m.n_hypothesis, "conf": m.n_confirmed, "confl": m.n_conflict} for m in mt.detector], mt.generations, [("hyp", C_DIM), ("conf", C_CONF), ("confl", C_FP)], max_lessons, title="detector markers")}
      {_legend([("hypothesis", C_DIM), ("confirmed", C_CONF), ("conflict", C_FP)])}
    </div>
  </div>

  <div class="card">
    <h3>Coverage heatmap — how much of the attacker's lever space the detector matches</h3>
    <div class="scroll">{_heatmap(cp.coverage_final, title="coverage heatmap")}</div>
    {heat_legend}
    <div class="asym">
      <span><b>Effort asymmetry</b> (coverage-based)</span>
      <span>levers: <b>{asym.get('attacker_levers','—')}</b></span>
      <span>countered: <b>{asym.get('countered','—')}</b> ({asym.get('countered_fraction',0)*100:.0f}%)</span>
      <span>mean time-to-counter: <b>{asym.get('mean_time_to_counter','—')}</b> gen</span>
    </div>
  </div>
  {_adaptation_section(b)}
  {_attribution_section(b)}
</section>
"""


def _comparison(bundles: list[Bundle]) -> str:
    """Side-by-side cross-condition comparison (only when >=2 runs)."""
    if len(bundles) < 2:
        return ""
    gens = sorted(set().union(*[set(b.cp.generations) for b in bundles]) - {0})
    cmap = {"informed": C_DET, "blind": C_ATK, "unknown": C_MUT}

    def per_cond(metric_fn, maxy, pct=False, title=""):
        series = []
        for b in bundles:
            pts = metric_fn(b)
            series.append({"label": b.condition, "color": cmap.get(b.condition, C_MUT), "points": pts})
        return _line_chart(series, gens, maxy, pct=pct, title=title)

    def succ_pts(b):
        valid = _valid_runs(b.mt)
        return [(s["generation"], round(100 * s.get("attacker_success", 0) / (valid.get(s["generation"], 0) or 1), 1)) for s in b.mt.outcome]

    def cov_pts(b):
        return [(g, b.cp.coverage_fraction.get(g, 0)) for g in b.cp.generations if g > 0]

    rows = ""
    for b in bundles:
        a = b.cp.asymmetry or {}
        tot_runs = sum(_valid_runs(b.mt).values())
        tot_succ = sum(s.get("attacker_success", 0) for s in b.mt.outcome)
        cov_last = list(b.cp.coverage_fraction.values())[-1] if b.cp.coverage_fraction else 0
        lshare = (b.attr.totals.get("learned_share", 0) if b.attr else None)
        bff = (b.attr.born_fired.get("born_fired_fraction", 0) if b.attr else None)
        rows += (
            f'<tr><td><span class="badge {b.condition}">{_esc(b.condition)}</span></td>'
            f'<td>{tot_succ}/{tot_runs} ({round(100*tot_succ/tot_runs) if tot_runs else 0}%)</td>'
            f'<td>{round(100*cov_last)}%</td>'
            f'<td>{a.get("countered_fraction",0)*100:.0f}%</td>'
            f'<td>{a.get("mean_time_to_counter","—")}</td>'
            f'<td>{"—" if lshare is None else f"{lshare*100:.0f}%"}</td>'
            f'<td>{"—" if bff is None else f"{bff*100:.0f}%"}</td>'
            f'<td>{b.cp.backend}</td></tr>'
        )

    return f"""
<section class="cond compare">
  <h2 class="condh">Cross-condition comparison <span class="rd">informed vs blind</span></h2>
  <div class="grid panels">
    <div class="card"><h3>Attacker success rate</h3>{per_cond(succ_pts, 100, pct=True, title="success by condition")}
      {_legend([(b.condition, cmap.get(b.condition, C_MUT)) for b in bundles])}</div>
    <div class="card"><h3>Detector coverage fraction</h3>{per_cond(cov_pts, 1.0, title="coverage by condition")}
      {_legend([(b.condition, cmap.get(b.condition, C_MUT)) for b in bundles])}</div>
  </div>
  <div class="card"><h3>Headline metrics</h3>
    <table class="cmp"><thead><tr><th>condition</th><th>attacker success</th><th>final coverage</th>
      <th>levers countered</th><th>mean time-to-counter</th><th>learned share</th><th>born→fired</th><th>backend</th></tr></thead>
      <tbody>{rows}</tbody></table>
    <p class="note">Hypothesis (gan-eval-plan): an <b>informed</b> attacker should discard stale, now-countered
    levers faster than a <b>blind</b> one — visible as lower final coverage / longer time-to-counter for informed.
    Compare the curves above against this expectation.</p>
  </div>
</section>
"""


# --- page -------------------------------------------------------------------

_CSS = """
*{box-sizing:border-box}
body{margin:0;background:#0d1117;color:#e6edf3;
  font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  -webkit-font-smoothing:antialiased;padding:32px 20px 72px}
.wrap{max-width:1100px;margin:0 auto}
h1{font-size:25px;margin:0 0 4px;letter-spacing:-.02em}
.sub{color:#9aa7b4;font-size:13px;margin-bottom:24px}
.sub code{background:#1c2330;padding:2px 6px;border-radius:5px;color:#b9c4d0;font-size:12px}
h2.condh{font-size:18px;margin:36px 0 14px;display:flex;align-items:center;gap:10px}
h3{font-size:13px;text-transform:uppercase;letter-spacing:.07em;color:#6b7787;margin:0 0 12px;font-weight:600}
h3 .be,h3 .rd{text-transform:none;letter-spacing:0;color:#6b7787;font-weight:500}
.rd{font-size:13px;color:#6b7787;font-weight:400}
.badge{font-size:12px;font-weight:700;padding:3px 10px;border-radius:20px}
.badge.informed{background:rgba(77,171,247,.15);color:#8ecbff;border:1px solid rgba(77,171,247,.4)}
.badge.blind{background:rgba(255,107,107,.13);color:#ff9b9b;border:1px solid rgba(255,107,107,.4)}
.badge.unknown{background:#1c2330;color:#9aa7b4}
.grid{display:grid;gap:16px}
.kpis{grid-template-columns:repeat(4,1fr);margin-bottom:16px}
.panels{grid-template-columns:1fr 1fr}
@media(max-width:780px){.kpis{grid-template-columns:repeat(2,1fr)}.panels{grid-template-columns:1fr}}
.card{background:#161b22;border:1px solid #2d3645;border-radius:12px;padding:18px;margin-bottom:16px}
.kpi{margin-bottom:0}
.kpi .v{font-size:26px;font-weight:700;letter-spacing:-.02em;line-height:1.05}
.kpi .l{color:#9aa7b4;font-size:12px;margin-top:8px}
.kpi .d{color:#6b7787;font-size:11.5px;margin-top:4px}
svg{display:block;width:100%;height:auto;overflow:visible}
.scroll{overflow-x:auto}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin-top:12px;font-size:12px;color:#9aa7b4}
.legend span{display:inline-flex;align-items:center;gap:6px}
.dot{width:10px;height:10px;border-radius:3px;display:inline-block}
.note{color:#9aa7b4;font-size:12.5px;margin:12px 0 0}
.note b{color:#c5cfdb}
.asym{display:flex;gap:24px;flex-wrap:wrap;margin-top:14px;padding-top:14px;border-top:1px solid #2d3645;font-size:13px;color:#9aa7b4}
.asym b{color:#e6edf3}
table.cmp{width:100%;border-collapse:collapse;font-size:13px;margin-top:4px}
table.cmp th{text-align:left;color:#6b7787;font-weight:600;font-size:11px;text-transform:uppercase;letter-spacing:.05em;padding:6px 10px;border-bottom:1px solid #2d3645}
table.cmp td{padding:8px 10px;border-bottom:1px solid #1c2330}
table.adapt{width:100%;border-collapse:collapse;font-size:12px;margin-top:12px}
table.adapt th{text-align:left;color:#6b7787;font-weight:600;font-size:10.5px;text-transform:uppercase;letter-spacing:.04em;padding:5px 8px;border-bottom:1px solid #2d3645}
table.adapt td{padding:6px 8px;border-bottom:1px solid #1c2330;color:#c5cfdb}
.rchip{font-size:11px;font-weight:700;padding:2px 8px;border-radius:20px;border:1px solid}
.verdict{background:linear-gradient(180deg,#161b22,#1c2330);border:1px solid #2d3645;border-radius:12px;padding:16px 18px;margin-bottom:8px;font-size:14px;color:#c5cfdb}
.verdict b{color:#8ecbff}
.foot{margin-top:30px;color:#6b7787;font-size:12px;border-top:1px solid #2d3645;padding-top:16px}
"""


def render_html(bundles: list[Bundle]) -> str:
    conds = " vs ".join(b.condition for b in bundles)
    backend = bundles[0].cp.backend if bundles else "—"
    body = "".join(_section_for(b) for b in bundles)
    comparison = _comparison(bundles)
    verdict = (
        "Rising detector <b>coverage</b> with falling <b>attacker success</b> means the detector is "
        "closing in on the attacker's levers faster than the attacker invents new ones — the detector "
        "has the structurally easier task in this setup."
    )
    return f"""<title>GAN Co-Evolution Analysis — {_esc(conds)}</title>
<style>{_CSS}</style>
<div class="wrap">
  <h1>GAN Co-Evolution Analysis</h1>
  <div class="sub">Conditions: <b>{_esc(conds)}</b> · similarity backend: <code>{_esc(backend)}</code> ·
    attacker ↔ detector learning dynamics across generations</div>
  <div class="verdict">🛡️ {verdict}</div>
  {comparison}
  {body}
  <div class="foot">
    Generated by <code>analysis.report</code> · self-convergence/cross-coupling/coverage via
    <code>analysis.coupling</code> ({_esc(backend)}) · learning dynamics via <code>analysis.memory_trace</code>.
    Coverage threshold τ is backend-specific. gen0 = empty seed (cold start).
  </div>
</div>"""


# --- CLI --------------------------------------------------------------------


def _main() -> None:
    import sys

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.report <run_dir> [<run_dir2>] [--out report.html] [--tau T] [--difflib]")
        raise SystemExit(2)
    out, tau, prefer_embedding = "analysis_report.html", None, True
    if "--out" in args:
        i = args.index("--out")
        out = args[i + 1]
        args = args[:i] + args[i + 2 :]
    if "--tau" in args:
        i = args.index("--tau")
        tau = float(args[i + 1])
        args = args[:i] + args[i + 2 :]
    if "--difflib" in args:
        prefer_embedding = False
        args = [a for a in args if a != "--difflib"]
    run_dirs = args
    bundles = [load(rd, tau=tau, prefer_embedding=prefer_embedding) for rd in run_dirs]
    Path(out).write_text(render_html(bundles), encoding="utf-8")
    print(f"report ({', '.join(b.condition for b in bundles)}) -> {out}")


if __name__ == "__main__":
    _main()
