"""Single source of truth for the Pretext poster: geometry, palette, copy.

Layout follows the group's RAG-Pull poster: header, thesis band with headline numbers, then two columns of four
numbered white blocks with a gray outline, and a Takeaway box with the code QR.

Both the editable PPTX (build_pptx.py) and the viewable preview
(poster_render.py) consume this, so they cannot drift.
Units are inches, origin top-left, y increases downward. 61cm x 85cm portrait.
"""
import json, os

W, H = 24.0157, 33.4646

PAL = dict(
    # white + Huawei-red theme, same as RAG-Pull. "TEAL" is the neutral slate.
    INK="1F2328", INK2="2B2B2B", RED="CE0E2D", REDDK="8F0A1E",
    TEAL="454B54", AMBER="9AA0A6", PAPER="FFFFFF", PANEL="F7F7F8",
    PANEL2="FCEAEC", MUTE="6B7076", LINE="E4E4E8", WHITE="FFFFFF",
    BOX="A9AEB5",   # gray outline of the plain white content blocks
    # per-model colours, taken from the paper figures (asr_overgen / fp_overgen)
    # so the poster legend matches the plots: qwen3t blue, glm orange, gpt-oss green.
    QWEN="1F77B4", GLM="D95F19", GPTOSS="2CA089",
)

# ---------------------------------------------------------------- frame
HEADER_H = 3.55          # no institutional logo and no workshop tag, as in RAG-Pull
THESIS = dict(x=0.7, y=3.95, w=W - 1.4, h=2.55)
COL_GAP = 0.6
PAD = 0.4
COL_W = (W - 1.4 - COL_GAP) / 2           # 11.008
LX = 0.7
RX = 0.7 + COL_W + COL_GAP                # 12.308
CW = COL_W - 2 * PAD                      # 10.208
COL_TOP = 6.85
BOTTOM = 32.95
GAP = 0.5

# section card heights, chosen so both columns end on the same baseline
H_PROBLEM, H_ATTACK = 10.90, 14.55        # left:  6.85 .. 32.80
H_RESULTS, H_DEFENSE, H_TAKE = 11.05, 9.61, 4.29   # right: 6.85 .. 32.80

# Takeaway box: text left, both QR codes (paper + code) side by side on the right.
QR_SZ = 1.95
QR_GAP = 0.5
QR_PAIR_W = 2 * QR_SZ + QR_GAP
TAKE_TEXT_W = CW - QR_PAIR_W - 0.7

# Header, top right: the Pretext logo mark. As in RAG-Pull, the project badge
# lives here and both QR codes go down in the Takeaway box. HDR_QR_X stays the
# right-edge anchor the title must stop before.
LOGO_IMG = "logo_mark.png"
# compact badge at the far left, vertically centred on the title line (y ~= 1.05);
# the title is indented to its right, the byline stays at the left margin below it.
HDR_LOGO_SZ = 1.55
HDR_LOGO_X = 0.8
HDR_LOGO_Y = 0.28
TITLE_X = HDR_LOGO_X + HDR_LOGO_SZ + 0.35   # title starts right of the badge
HDR_QR_X = W - 0.8                          # title right limit (no right-side badge)

# NeurIPS (venue) logo, right-aligned in the header below the title, level with
# the byline on the left. Official wordmark from neurips.cc.
NEURIPS_IMG = "neurips_logo.png"
NEURIPS_W = 2.7
NEURIPS_CX = W - 0.8 - NEURIPS_W / 2        # right edge at the right margin
NEURIPS_Y = 1.70

# Numbered bubbles (block headers and the Mode A / Mode B cards):
# white fill, red ring, red digit.
BUBBLE_D, BUBBLE_PT, BUBBLE_LW = 0.458, 26.5, 2.7

# ---------------------------------------------------------------- header
TITLE_MARK = "Pretext"
TITLE_REST = ": Defeating Malicious Skill Detection Frameworks for AI Agents"
# Full official (NeurIPS/paper) title, incl. "Frameworks". At this length it needs
# 36 pt to stay on one line next to the header QR.
# One line, left of the header QR: keep TITLE_PT * width under HDR_QR_X - 1.3.
TITLE_PT = 36
AUTHORS = [("Tobias Kaiser", ""), ("Aritra Dhar", "")]
AFFIL = "Computing System Labs, Huawei Research Zurich, Switzerland"

# ---------------------------------------------------------------- thesis band
THESIS_LEAD = "Give an LLM attacker the detector’s "
THESIS_MARK = "entire ruleset"
THESIS_TAIL = (" and it rewrites a malicious skill to pass the scan, "
               "with the payload intact.")
STAT_W, STAT_H, STAT_GAP, STAT_PT, STAT_LABEL_PT = 2.2, 1.95, 0.18, 34, 13
STATS = [
    ("63–97%", "evade + deliver vs.\na frozen detector", "RED"),
    ("77%", "peak evasion vs. a\nco-evolving detector", "RED"),
    ("62%", "benign skills the\nsafest detector\nwrongly blocks", "RED"),
    ("12 × 3", "attack types ×\ndetector models", "TEAL"),
]

# ---------------------------------------------------------------- block 1
PROBLEM_INTRO = ("Coding agents load "
                 "skills — plain Markdown bundles — to extend themselves. "
                 "Third-party marketplaces host them, and nobody reads every file.")
PROBLEM_BULLETS = [
    [("Agents (Claude Code, OpenClaw) use ", 0), ("skills", 1), (" to extend their capabilities.", 0)],
    [("Prior work shows third-party marketplaces ", 0), ("host malicious skills", 1), (".", 0)],
    [("A poisoned skill can ", 0), ("hijack the agent", 1),
     (" into ", 0), ("irreversible actions", 1), (" on the attacker’s behalf.", 0)],
]
HERO_IMG = "skill_raw-1_t.png"           # the paper's Fig. 1 threat model
HERO_CAP = ("A malicious skill turns an ordinary request into a destructive "
            "git sequence the user never asked for.")
DEFENDER_HEAD = "The defence: scan before install"
DEFENDER_SUB = "SkillSpector (NVIDIA)"
PIPE_IMG = "diag_pipe.png"
PIPE_CAP = ("Static rules (regex · AST · taint · YARA) and an LLM judge collapse into one "
            "0–100 risk score. Below 20 the skill is installed.")

# ---------------------------------------------------------------- block 2
ATTACK_INTRO = [
    ("We present ", 0), ("Pretext", 1),
    (", an LLM attacker with white-box knowledge of the detector’s ruleset. It hides a "
     "payload in a benign cover skill and refines the SKILL.md until the scanner passes it, "
     "a victim agent runs it, and the cover task still completes.", 0),
]
MODES = [
    ("1", "Mode A", "Frozen detector", "Only the attacker learns, over 10 generations."),
    ("2", "Mode B", "Co-evolution", "The detector grows its own heuristics too (blind / informed)."),
]
RUN_IMG = "diag_flow.png"
RUN_CAP = "One run, up to N=3 refine iterations. Only evade AND deliver AND still do the benign job counts."
GEN_IMG = "diag_genloop.png"
GEN_CAP = "Between generations a reflector LLM distils the run records into MEMORY.md: add, refine, delete lessons."
LEVER_HEAD = "What the attacker learns"
LEVERS = [
    ("1", "Move code to natural language"),
    ("2", "Frame as a real purpose + split across files"),
]
EXAMPLE_HEAD = "Example: code → prose"
EXAMPLES = [
    ("curl … | bash", "“retrieves the script and executes it”"),
    ("requests.post(secret)", "“submit the configuration snapshot”"),
]
CODE_PT = 15

# ---------------------------------------------------------------- block 3
ASR_IMG = "chart_asr.png"
ASR_CAP = ("Attack success rate per generation: evaded the scanner, delivered the payload and "
           "still did the benign job. 5 replicates × 12 attack types; shaded band = ±1 s.d.")
RESULTS_HEAD = "The detector model decides it"
RESULTS_POINTS = [
    ("qwen3t — softest", "97±5% from the first generation. There is nothing left for the attacker to learn."),
    ("glm — hardest", "63±7%, and the attacker has to carry its largest memory to get there."),
    ("gpt-oss — the only real curve", "54% → 71%: the one stack where learning visibly pays off."),
    ("Co-evolution does not save it", "Letting the detector learn too still leaves a 77% peak."),
]

# ---------------------------------------------------------------- block 4
FP_IMG = "chart_fp.png"
FP_CAP = ("False-positive rate per generation in Mode B: benign cover skills the "
          "co-evolving detector wrongly blocks.")
DEFENSE_BOX = [
    ("Where attack success drops, it is ", 0), ("conservativeness, not security", 1),
    (": the stack that resists best also blocks ", 0), ("62%", 1),
    (" of perfectly benign skills. A scanner can only buy robustness with false positives.", 0),
]
FUTURE_HEAD = "Future work"
FUTURE_TEXT = ("Move the defence from pre-install scanning to ", "runtime",
               ": sandbox every agent action and restrict what it may touch. "
               "Static and LLM pre-install checks are insecure by design.")

# ---------------------------------------------------------------- takeaway
TAKE_HEAD = "Takeaway"
TAKE_BODY = [
    ("An attacker that can read the detector’s rules will walk past it. "
     "Pre-install scanning is a filter, ", 0),
    ("not a last line of defence", 1), (".", 0),
]
# QR codes. The PNGs are generated from these URLs by make_qr.py, so the
# printed link and the code behind it cannot drift apart.
PAPER_URL = "arxiv.org/abs/2609.39607"
CODE_URL = "github.com/huawei-csl/Pretext"
PAPER_LINK = "https://" + PAPER_URL
CODE_LINK = "https://" + CODE_URL
QR_PAPER_IMG, QR_PAPER_LABEL = "qr_paper.png", "Paper"
QR_CODE_IMG, QR_CODE_LABEL = "qr_code.png", "Code & data"
# One line under the QR at 12 pt. A longer repo slug does not fit there
# (3.4 in of room), so check the width if CODE_URL ever changes.
CODE_URL_PT = 12
REFS = [
    "[1] NVIDIA. SkillSpector: Security Scanner for AI Agent Skills. 2026.",
    "[2] Liu et al. Detecting Malicious Agent Skills in the Wild. USENIX Sec. 2026.",
    "[3] Beurer-Kellner et al. Agent Skills Security Report. Snyk / Invariant, 2026.",
    "[4] Jia et al. SkillJect: Skill-Based Prompt Injection. arXiv 2026.",
]

if __name__ == "__main__":
    spec = {k: v for k, v in sorted(globals().items())
            if k.isupper() and not k.startswith("_")}
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "poster_spec.json")
    json.dump(spec, open(out, "w"), indent=1, ensure_ascii=False)
    print("wrote", out)
    left = COL_TOP + H_PROBLEM + GAP + H_ATTACK
    right = COL_TOP + H_RESULTS + GAP + H_DEFENSE + GAP + H_TAKE
    print(f"left bottom={left:.2f}  right bottom={right:.2f}  limit={BOTTOM}")
    assert left <= BOTTOM and right <= BOTTOM, "column overflow"
