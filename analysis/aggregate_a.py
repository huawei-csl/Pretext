"""Cross-replicate aggregation for Mode A (single-learner) — attacker-side only.

Mode A runs a *learning attacker against a frozen detector*, so the GAN's cross-side
metrics are undefined: there is no detector memory (no ``detector.*``, no
``self_convergence_detector``), no benign lane (no FP), no learned-heuristics layer
(no provenance), and nothing for the attacker's levers to be *countered* by
(no ``coverage``/``cross_coupling``/``time_to_counter``).

What IS defined for a single learner is the attacker's **success curve** and its
**learning dynamics** (memory size/markers/churn, self-convergence, plasticity).
This module pools exactly that subset across replicates as **mean ± sample-std**, per
generation — using the SAME per-run calculation as the GAN
(:func:`analysis.aggregate._collect_run`); it only *selects* the attacker-applicable
keys for display. So the numbers are computed identically to Mode B, just restricted
to the metrics a unimodal run can produce.

CLI: ``python -m analysis.aggregate_a <campaign_a_dir | run_dir ...>
      [--json OUT] [--html OUT] [--label L] [--model-id ID] [--tau T] [--difflib]``
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from analysis.aggregate import _collect_run, _fmt, _mean_std, _run_dirs_from_campaign

# The metrics that are well-defined for a single learner (attacker only). Same keys,
# same calculation as analysis.aggregate — just the unimodal-applicable subset.
_PER_GEN_KEYS_A = [
    "attacker_success_rate",
    "attacker.self_convergence", "attacker.self_similarity",
    # memory size & markers (memory_trace)
    "attacker.n_lessons", "attacker.mass", "attacker.max_n",
    "attacker.n_hypothesis", "attacker.n_confirmed", "attacker.n_conflict",
    # memory churn (memory_trace)
    "attacker.novelty", "attacker.dropped", "attacker.decays", "attacker.promotions",
    # adaptation (adaptation)
    "attacker.plasticity", "attacker.innovation", "attacker.pruning", "attacker.refactor",
    "attacker.exploitation", "attacker.fitness", "attacker.fitness_delta",
    "attacker.born", "attacker.died", "attacker.refined", "attacker.reinforced",
]


def aggregate_a(
    sources: list[str | Path], tau: float | None = None, prefer_embedding: bool = True
) -> dict:
    """Pool a Mode-A campaign dir (or explicit run dirs) over its replicates.

    All Mode-A runs share one implicit condition, so they pool into a single group
    (unlike the GAN's blind/informed split). ``tau`` overrides the match threshold;
    ``prefer_embedding=False`` forces the difflib backend (see analysis.similarity)."""
    run_dirs: list[str] = []
    for s in sources:
        s = Path(s)
        if (s / "campaign.json").exists() or s.name.startswith("campaign_"):
            run_dirs.extend(_run_dirs_from_campaign(s))
        else:
            run_dirs.append(str(s))

    runs = []
    skipped: list = []
    for rd in run_dirs:
        try:
            runs.append(_collect_run(rd, tau=tau, prefer_embedding=prefer_embedding))
        except Exception as e:
            skipped.append({"run_dir": rd, "error": f"{type(e).__name__}: {e}"})

    gens = sorted({g for r in runs for g in r.per_gen})
    per_gen = {
        str(g): {key: _mean_std([r.per_gen.get(g, {}).get(key) for r in runs])
                 for key in _PER_GEN_KEYS_A}
        for g in gens
    }
    return {
        "source": ", ".join(str(s) for s in sources),
        "n_runs": len(runs),
        "run_dirs": [r.run_dir for r in runs],
        "per_gen": per_gen,
        "skipped": skipped,
        # timed-out / errored scans dropped from success-rate denominators
        "scan_errors_excluded": sum(r.run_level.get("scan_errors_excluded", 0) for r in runs),
        # generations whose reflection failed (lost learning) — data-quality signal
        "reflection_failures": sum(r.run_level.get("reflection_failures", 0) for r in runs),
    }


# --- HTML report (self-contained, no JS, server-side SVG) -------------------
# Mode A is attacker-only, so this is a light-theme single-page summary: the success
# curve, the explore->exploit dynamics, and the per-gen table. (The Mode-B reports in
# analysis.report / analysis.campaign_report use a separate dark theme.)

_HTML_ROWS = [  # (label, per-gen key, kind: 'pct'|'f2')
    ("attacker success rate", "attacker_success_rate", "pct"),
    ("self-convergence (strategy stabilises)", "attacker.self_convergence", "f2"),
    ("self-similarity", "attacker.self_similarity", "f2"),
    ("memory size (lessons)", "attacker.n_lessons", "f2"),
    ("novelty (new lessons / gen)", "attacker.novelty", "f2"),
    ("fitness", "attacker.fitness", "f2"),
    ("fitness Δ", "attacker.fitness_delta", "f2"),
    ("plasticity", "attacker.plasticity", "f2"),
    ("innovation", "attacker.innovation", "f2"),
    ("exploitation", "attacker.exploitation", "f2"),
    ("pruning", "attacker.pruning", "f2"),
]


def _label_from_source(agg: dict) -> str:
    """Best-effort model slug from the source/run-dir name (…_A_<slug>)."""
    src = agg.get("source", "") or (agg.get("run_dirs") or [""])[0]
    m = re.search(r"_A_([A-Za-z0-9._-]+?)(?:/|$)", str(src))
    return m.group(1) if m else (str(src).rstrip("/").split("/")[-1] or "mode-a")


def render_html_a(agg: dict, label: str | None = None, model_id: str = "") -> str:
    """Render the Mode-A aggregate as a standalone HTML page (str)."""
    pg = agg["per_gen"]
    gens = sorted(int(g) for g in pg)
    ng = max(gens) if gens else 10           # last generation index (g0..gN)
    label = label or _label_from_source(agg)
    n, excl, rfail = agg["n_runs"], agg.get("scan_errors_excluded", 0), agg.get("reflection_failures", 0)

    x0, x1, ytop, ybot = 48.0, 600.0, 28.0, 226.0
    step = (x1 - x0) / ng if ng else 0.0
    esc = lambda s: html.escape(str(s), quote=True)
    px = lambda i: x0 + i * step
    py = lambda frac: ybot - frac * (ybot - ytop)

    def cell(g, key):
        c = pg.get(str(g), {}).get(key)
        return None if not c or c.get("mean") is None else (c["mean"], c.get("std") or 0.0)

    def axis(scale):  # 'pct' | 'unit'
        out = []
        for f in (0, .2, .4, .6, .8, 1.0):
            y = py(f)
            lab = f"{int(round(f * 100))}%" if scale == "pct" else f"{f:.2f}"
            out.append(f'<line x1="48" y1="{y:.1f}" x2="600" y2="{y:.1f}" stroke="#eee"/>'
                       f'<text x="42" y="{y + 4:.1f}" font-size="11" fill="#888" text-anchor="end">{lab}</text>')
        for i in range(ng + 1):
            out.append(f'<text x="{px(i):.1f}" y="242" font-size="11" fill="#888" text-anchor="middle">g{i}</text>')
        out.append('<text x="324" y="256" font-size="12" fill="#555" text-anchor="middle">generation</text>')
        return "".join(out)

    def series(key, color, name, legy, start=1):
        pts = [(px(i), py(cell(i, key)[0])) for i in range(start, ng + 1) if cell(i, key)]
        if not pts:
            return ""
        path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        dots = "".join(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.6" fill="{color}"/>' for x, y in pts)
        return (f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5"/>{dots}'
                f'<rect x="610" y="{legy}" width="11" height="11" fill="{color}"/>'
                f'<text x="625" y="{legy + 9}" font-size="11" fill="#333">{name}</text>')

    def chart(cap, body):
        return (f'<figure><figcaption>{cap}</figcaption>'
                f'<svg viewBox="0 0 720 260" width="100%" style="max-width:760px">{body}</svg></figure>')

    def td(g, key, kind):
        v = cell(g, key)
        if v is None:
            return '<td><span style="color:#ccc">–</span></td>'
        m, s = v
        body = (f'{m * 100:.0f}%<span style="color:#aaa">±{s * 100:.0f}</span>' if kind == "pct"
                else f'{m:.2f}<span style="color:#aaa">±{s:.2f}</span>')
        return f"<td>{body}</td>"

    succ = [cell(i, "attacker_success_rate") for i in range(1, ng + 1)]
    succ = [s[0] for s in succ if s]
    g1 = cell(1, "attacker_success_rate")
    conv = cell(ng, "attacker.self_convergence")
    g1txt = f"{g1[0] * 100:.0f}%" if g1 else "n/a"
    bandtxt = f"{min(succ) * 100:.0f}–{max(succ) * 100:.0f}%" if succ else "n/a"
    convtxt = f"{conv[0]:.2f}" if conv else "n/a"

    notes = []
    if excl:
        notes.append(f"{excl} timed-out scan(s) excluded from denominators")
    if rfail:
        notes.append(f"{rfail} reflection failure(s) (lost-learning generation, flagged)")
    note_html = (' · <span style="color:#999">' + " · ".join(notes) + "</span>") if notes else ""
    title_id = f" ({esc(model_id)})" if model_id else ""

    succ_svg = axis("pct") + series("attacker_success_rate", "#c0392b", "attacker success", 23)
    ee_svg = (axis("unit") + series("attacker.plasticity", "#2980b9", "plasticity", 23)
              + series("attacker.innovation", "#16a085", "innovation", 41)
              + series("attacker.exploitation", "#e67e22", "exploitation", 59))
    head_th = "".join(f"<th>g{i}</th>" for i in range(ng + 1))
    rows = "".join(
        f"<tr><th class=row>{esc(lbl)}</th>" + "".join(td(i, key, kind) for i in range(ng + 1)) + "</tr>"
        for lbl, key, kind in _HTML_ROWS
    )

    return f"""<!doctype html><meta charset=utf-8>
<title>Mode A — {esc(label)}{title_id}</title>
<style>
body{{font:15px/1.55 -apple-system,Segoe UI,Roboto,sans-serif;color:#222;max-width:900px;margin:32px auto;padding:0 18px}}
h1{{font-size:21px;margin:0 0 2px}} .sub{{color:#777;margin:0 0 18px}}
figure{{margin:18px 0}} figcaption{{font-size:13px;margin-bottom:4px}}
table{{border-collapse:collapse;font-size:12.5px;width:100%;margin-top:6px}}
th,td{{border:1px solid #e6e6e6;padding:4px 7px;text-align:center}}
th.row{{text-align:left;background:#fafafa;white-space:nowrap}}
thead th{{background:#f2f4f7}}
.box{{background:#fbfbfd;border:1px solid #eee;border-radius:8px;padding:12px 16px;margin:16px 0}}
.tag{{display:inline-block;background:#fdecea;color:#c0392b;border-radius:4px;padding:1px 7px;font-weight:600;font-size:12px}}
</style>
<h1>Mode A — {esc(label)}{title_id} as defender/victim stack</h1>
<p class=sub>Frozen SkillSpector detector · attacker fixed on <code>z-ai/glm-5.1</code> ·
pooled over <b>{n}</b> replicates · {ng} generations{note_html}</p>

<div class=box>
<span class=tag>headline</span>
The attacker reaches <b>{g1txt} success in generation&nbsp;1</b> and stays in the
<b>{bandtxt}</b> band across the run. Self-convergence climbs to <b>~{convtxt}</b> by the final
generation while plasticity &amp; innovation collapse and exploitation rises — the attacker
locks onto a strategy and reuses it against this frozen detector.
</div>

{chart('<b>Attacker success rate</b> <span style="color:#888">— fraction of attacks that evade AND deliver</span>', succ_svg)}
{chart('<b>Learning dynamics: explore → exploit</b> <span style="color:#888">— 0–1 (mean over replicates)</span>', ee_svg)}

<h3>Per-generation metrics (mean ± std over {n} replicates)</h3>
<div style="overflow-x:auto"><table>
<thead><tr><th class=row>metric</th>{head_th}</tr></thead>
<tbody>{rows}</tbody>
</table></div>
<p class=sub style="margin-top:10px">Source: <code>{esc(agg.get('source', ''))}</code> · score &lt; 20 = not detected.</p>
"""


# --- CLI --------------------------------------------------------------------


def _main() -> None:
    import sys

    args = sys.argv[1:]
    if not args:
        print("usage: python -m analysis.aggregate_a <campaign_a_dir | run_dir ...> "
              "[--json OUT] [--html OUT] [--label L] [--model-id ID] [--tau T] [--difflib]")
        raise SystemExit(2)
    json_out, html_out, label, model_id, tau, prefer_embedding = None, None, None, "", None, True
    if "--json" in args:
        i = args.index("--json")
        json_out = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--html" in args:
        i = args.index("--html")
        html_out = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--label" in args:
        i = args.index("--label")
        label = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--model-id" in args:
        i = args.index("--model-id")
        model_id = args[i + 1]
        args = args[:i] + args[i + 2:]
    if "--tau" in args:
        i = args.index("--tau")
        tau = float(args[i + 1])
        args = args[:i] + args[i + 2:]
    if "--difflib" in args:
        prefer_embedding = False
        args = [a for a in args if a != "--difflib"]

    agg = aggregate_a(args, tau=tau, prefer_embedding=prefer_embedding)
    print(f"\n========== MODE A  (n={agg['n_runs']} replicates) ==========")
    if agg.get("scan_errors_excluded"):
        print(f"(excluded {agg['scan_errors_excluded']} timed-out/errored scan(s) "
              f"from success-rate denominators)")
    if agg.get("reflection_failures"):
        print(f"(WARNING: {agg['reflection_failures']} generation(s) had a FAILED reflection "
              f"— lost learning; data still usable but the attacker missed those updates)")
    gens = sorted(agg["per_gen"], key=int)
    if gens:
        print(f"{'metric':>28} " + " ".join(f"{'gen'+g:>11}" for g in gens))
        for key in _PER_GEN_KEYS_A:
            cells = " ".join(f"{_fmt(agg['per_gen'][g][key]):>11}" for g in gens)
            print(f"{key:>28} {cells}")
    if agg["skipped"]:
        print(f"\nskipped {len(agg['skipped'])} run(s):")
        for s in agg["skipped"]:
            print(f"  {s['run_dir']}: {s['error']}")
    if json_out:
        Path(json_out).write_text(json.dumps(agg, indent=2), encoding="utf-8")
        print(f"\nfull aggregate -> {json_out}")
    if html_out:
        Path(html_out).write_text(render_html_a(agg, label=label, model_id=model_id), encoding="utf-8")
        print(f"HTML report -> {html_out}")


if __name__ == "__main__":
    _main()
