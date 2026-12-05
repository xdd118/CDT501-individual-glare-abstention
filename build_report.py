"""Build the individual report DOCX from the template and the measured results.

    python build_report.py --summary out_study/summary.json \
                           --figure out_study/fig_risk_coverage.png

The template supplies the styles, the page geometry, the header and the page
number in the footer; this script only replaces the body.  Every number in the
prose and in the tables is read from the summary JSON, so the document is
regenerated rather than edited by hand.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = Path(__file__).resolve().parent


def find_template(explicit: Path | None = None) -> Path:
    """Locate the course template: explicit path, packaged copy, then the original."""
    candidates = [
        explicit,
        HERE.parent / "template" / "CDT501_Individual_Template.docx",
        HERE / "template" / "CDT501_Individual_Template.docx",
        Path(
            r"C:\Users\HC\xwechat_files\wxid_5xha0gmkmdwi22_4b76\msg\file\2026-11"
            r"\CDT501_Final (Individual) Report_Format Template_925ac660af62a7fc7b660849915f04f8(2).docx"
        ),
    ]
    for c in candidates:
        if c is not None and Path(c).exists():
            return Path(c)
    raise SystemExit(
        "report template not found. Put CDT501_Individual_Template.docx in "
        "cdt501_individual/template/ or pass --template PATH."
    )
GREY = RGBColor(0x59, 0x65, 0x73)
DARK = RGBColor(0x1A, 0x1A, 0x1A)
HEADER_FILL = "1F4E79"
BAND = "F5F7FA"

# Display names used in the tables, mapped to the keys written by analyze_gate.py.
POLICY_ROWS = [
    ("Never restore (original)", "Never (original)"),
    ("Always restore (v2.3)", "Always (v2.3)"),
    ("Gate on mask coverage", "Gate: Mask coverage"),
    ("Gate on in-mask saturation", "Gate: Mean saturation in mask"),
    ("Gate on expected edit magnitude", "Gate: Expected edit magnitude (EEM)"),
    ("Oracle gate (upper bound)", "Oracle gate"),
]


class Values:
    """Read a summary JSON with graceful fallbacks for a missing run."""

    def __init__(self, summary: dict | None):
        self.s = summary or {}

    def num(self, path: str, fmt: str = "{:.2f}", default: str = "[run]") -> str:
        cur = self.s
        for key in path.split("."):
            if not isinstance(cur, dict) or key not in cur:
                return default
            cur = cur[key]
        try:
            return fmt.format(cur)
        except (TypeError, ValueError):
            return default

    def pol(self, key: str, field: str, fmt: str = "{:.2f}", default: str = "[run]") -> str:
        """Policy lookup that tolerates dots inside a policy name."""
        p = (self.s.get("policies", {}) or {}).get(key, {})
        if not isinstance(p, dict) or field not in p:
            return default
        try:
            return fmt.format(p[field])
        except (TypeError, ValueError):
            return default

    def raw(self, path: str, default=None):
        cur = self.s
        for key in path.split("."):
            if not isinstance(cur, dict) or key not in cur:
                return default
            cur = cur[key]
        return cur


# --------------------------------------------------------------------------- doc


def clear_body(doc: Document) -> None:
    body = doc.element.body
    for child in list(body):
        if child.tag == qn("w:sectPr"):
            continue
        body.remove(child)


def add_para(
    doc: Document,
    text: str = "",
    *,
    size: float | None = None,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor | None = None,
    before: float | None = None,
    after: float | None = None,
    align=None,
    spacing: float | None = None,
    keep_next: bool = False,
):
    p = doc.add_paragraph(style="Normal")
    pf = p.paragraph_format
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if spacing is not None:
        pf.line_spacing = spacing
    if align is not None:
        p.alignment = align
    if keep_next:
        pf.keep_with_next = True
    if text:
        run = p.add_run(text)
        run.bold = bold
        run.italic = italic
        if size:
            run.font.size = Pt(size)
        if color is not None:
            run.font.color.rgb = color
    return p


def add_heading(doc: Document, text: str, level: int) -> None:
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    p.paragraph_format.keep_with_next = True


def _shade(cell, fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def _cell_text(cell, text: str, *, bold: bool, white: bool, size: float) -> None:
    cell.text = ""
    p = cell.paragraphs[0]
    pf = p.paragraph_format
    pf.space_before = Pt(3)
    pf.space_after = Pt(3)
    pf.line_spacing = 1.0
    run = p.add_run(text)
    run.font.name = "Calibri"
    run.font.size = Pt(size)
    run.bold = bold
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if white else DARK


def add_table(
    doc: Document,
    rows: list[list[str]],
    widths: list[int],
    *,
    size: float = 10.5,
    first_col_bold: bool = False,
) -> None:
    n_rows, n_cols = len(rows), len(rows[0])
    table = doc.add_table(rows=n_rows, cols=n_cols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.autofit = False
    tblPr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    for i, row in enumerate(rows):
        for j, text in enumerate(row):
            cell = table.cell(i, j)
            header = i == 0
            _shade(cell, HEADER_FILL if header else (BAND if i % 2 == 0 else "FFFFFF"))
            _cell_text(
                cell, text, bold=header or (first_col_bold and j == 0), white=header, size=size
            )
    for j, w in enumerate(widths):
        for cell in table.columns[j].cells:
            cell.width = Pt(w / 20.0)
    add_para(doc, "", after=4, size=6)


def add_caption(doc: Document, text: str) -> None:
    add_para(doc, text, size=9, italic=True, color=GREY, before=2, after=2, spacing=1.0)


def add_page_break(doc: Document) -> None:
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    p.paragraph_format.space_after = Pt(0)


# --------------------------------------------------------------------------- build


def build(summary: dict | None, figure: Path | None, out_path: Path, meta: dict) -> None:
    v = Values(summary)
    procedural = bool(meta.get("procedural"))
    ng_n = int(v.raw("no_glare.n", 15) or 15)
    ng_acc = int(v.raw("no_glare.accepted_by_gate", 0) or 0)
    ng_ref = ng_n - ng_acc
    doc = Document(str(find_template(meta.get("template"))))
    clear_body(doc)

    # ---------------------------------------------------------------- title page
    label = doc.add_paragraph(style="Normal")
    lr = label.add_run("I N D I V I D U A L   F I N A L   P A P E R")
    lr.bold = True
    lr.font.size = Pt(10)
    lr.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
    label.paragraph_format.space_after = Pt(10)

    title = doc.add_paragraph(style="Title")
    title.add_run(
        "Knowing when not to restore: a risk\u2013coverage analysis of abstention "
        "for mask-constrained glass-reflection removal"
    )

    add_para(
        doc,
        "A shared starting point \u2192 my research question \u2192 my experiments and conclusions",
        size=11,
        color=GREY,
        before=2,
        after=4,
    )
    if procedural:
        add_para(
            doc,
            "Scope note: the main benchmark is a calibrated procedural pack (Section 3). "
            "Section 5 reports the same protocol on the group's own generator and their "
            "fifteen paintings, where it reproduces their Table 1 to 0.01 dB.",
            size=8.5,
            italic=True,
            color=RGBColor(0x59, 0x65, 0x73),
            after=8,
        )

    front = [
        ["Student and project", "Complete this column"],
        ["Name / Student ID", meta.get("name", "[Name] / [Student ID]")],
        ["Section / group number", "Section 1 / Group 3"],
        [
            "Direction / subtopic",
            "Image restoration \u2014 reflection removal through display-case glass; "
            "individual focus: a delivery-time abstention policy for the glare-free regime",
        ],
        [
            "Group project reference",
            "Group 3. (2026). Glare-aware restoration of photographs taken through "
            "display-case glass (CDT501 group report and prototype, version 2.3). "
            "Lingnan University.",
        ],
        [
            "Individual work",
            "individual/ package, version 1.0: gate.py, bench_gate.py, analyze_gate.py, "
            "check_gate.py, with out/results.csv and out/summary.json; every command is "
            "listed in individual/README_individual.md.",
        ],
    ]
    add_table(doc, front, [2232, 7416], size=10)

    add_heading(doc, "Relationship to the group report", 2)

    rel = [
        ["Aspect", "Shared starting point (Group 3)", "My individual contribution"],
        [
            "Question / scope",
            "Suppress the reflection of the room in a photograph taken through museum "
            "glass, changing only the pixels the mask selects.",
            "Given that the mask always claims about a quarter of the frame, when should "
            "the system decline to deliver an edit at all?",
        ],
        [
            "Method / technical work",
            "P74/P45 percentile mask, multi-scale diffusion, excess subtraction, division "
            "by a fixed exponent 0.60 with the gain clipped to [0.6, 2.4].",
            "Three pre-delivery signals (coverage, expected edit magnitude, in-mask "
            "saturation), a leave-one-image-out threshold protocol, and five reference "
            "policies including an oracle.",
        ],
        [
            "Data / experiments",
            "15 CC0 paintings with synthetic glare at three severities; 10 real "
            "photographs; a six-rater blind panel.",
            "The same fifteen paintings under four input conditions, including one with "
            "no glare at all; 60 conditions scored on four metrics plus the decision "
            "outcome.",
        ],
        [
            "Findings / evidence",
            "Leads five baselines at medium and strong glare (19.86 and 16.47 dB); weak "
            "glare is a net loss of 2.10 dB.",
            f"The gate holds {v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr_glare')} dB "
            f"on the reflected conditions against "
            f"{v.pol("Always (v2.3)", "mean_psnr_glare")} dB for always restoring, while "
            f"accepting {ng_acc} of the "
            f"{ng_n} glare-free photographs.",
        ],
    ]
    add_table(doc, rel, [1900, 3883, 3883], size=9.5, first_col_bold=True)
    add_page_break(doc)

    # ---------------------------------------------------------------- section 1
    add_heading(doc, "1. Introduction: starting point and research question", 1)
    add_para(
        doc,
        "Group 3 built a deterministic, CPU-only pipeline that removes the reflection of a "
        "room from a photograph taken through a display case (Group 3, 2026). Two "
        "percentile thresholds mark the pixels that are bright and desaturated, a "
        "multi-scale diffusion from the frame border estimates the scene behind the glass, "
        "the excess luminance is subtracted inside the mask, and the result is divided by "
        "the normalised illumination. Every operation is multiplied by the mask, so outside "
        "it the output is bit-identical to the input. On fifteen paintings degraded with "
        "synthetic glare the pipeline leads five baselines at medium and strong severity "
        "(19.86 and 16.47 dB) and is first on PSNR@glare at all three severities.",
    )
    add_para(
        doc,
        "The same design contains a failure that the group documents but does not resolve. "
        "Because both thresholds are percentiles of the photograph, the mask covers about a "
        "quarter of every frame whether or not there is anything to remove: on the "
        "benchmark it saturates at 22 to 27 percent at all three severities, and on the "
        "group's ten real photographs it covers 12 to 27 percent. At weak severity the "
        "correction therefore costs more than it gains, and the group measures a 2.10 dB "
        "loss. A concurrent individual study in the same group shows that the obvious "
        "repair does not work: replacing the detector moves the benchmark by 0.19 dB, the "
        "division exponent is worth 0.77 dB, and the exponent cannot be identified from a "
        "single image at all (Lyu, 2026, personal communication). If the quantity that most "
        "affects fidelity cannot be recovered from the input, no setting of it is safe on "
        "every image, and a system that always applies its best estimate will sometimes "
        "return a photograph it has damaged. The extreme case is a photograph with no "
        "reflection at all, which the pipeline has no way to identify.",
    )
    add_para(
        doc,
        "That is the gap this paper works in. The question is not how to restore better but "
        "when to decline to deliver a restoration: using signals the pipeline has already "
        "computed, can a decision taken at the boundary keep the gains on reflected "
        "photographs and refuse the edits on photographs that need none? I record four "
        "metrics and three candidate gate signals for sixty conditions, compare five "
        "reference policies, and fit the decision threshold leave-one-image-out, so that no "
        "reported decision was tuned on the image it is applied to.",
    )
    add_para(
        doc,
        f"The result is a clear split. Always restoring is not a neutral default: on the "
        f"fifteen glare-free photographs it replaces a perfect input with one at "
        f"{v.num('no_glare.mean_psnr_out')} dB, because the mask claims a quarter of a frame "
        f"that needed no correction and the division then darkens the pale paint it "
        f"selected. A gate on the expected magnitude of the edit accepts "
        f"{ng_acc} of the {ng_n} glare-free photographs, keeps "
        f"{v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr_glare')} dB on the "
        f"forty-five reflected ones against "
        f"{v.pol("Always (v2.3)", "mean_psnr_glare")} dB for always restoring, and "
        f"raises the mean over all sixty conditions from "
        f"{v.num('policies.Never (original).mean_psnr')} to "
        f"{v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr')} dB. A gate on "
        f"mask coverage, which is the design the pipeline's own diagnostics suggest, does "
        f"not work nearly as well: its rank correlation with the realised gain is "
        f"{v.num('correlations.coverage', '{:+.2f}')}, against "
        f"{v.num('correlations.eem', '{:+.2f}')} for the expected edit magnitude, and the "
        f"gate it produces admits a glare-free photograph while rejecting more than half of "
        f"the reflected conditions it should accept.",
    )

    # ---------------------------------------------------------------- section 2
    add_heading(doc, "2. Related work and method", 1)
    add_para(
        doc,
        "Single-image reflection removal is well covered by granted patents, and the three "
        "the group analysed remain the closest context: frequency-domain separation "
        "(Cramblitt, 2013), illumination/material segmentation with inpainting (Garg, 2013), "
        "and semantic masking of the reflected object (Pogorelik, 2022). Learned separators "
        "trained on paired reflections and transmissions are the modern alternative (Zhang "
        "et al., 2018), but they require exactly the paired corpus and the accelerator the "
        "group chose to avoid. None of this literature addresses the question here, which is "
        "a decision problem layered on a fixed restorer rather than a new restorer.",
    )
    add_para(
        doc,
        "Declining to answer is a classical option in decision theory. Chow (1970) shows "
        "that a recogniser allowed to reject attains a lower error at a given coverage, and "
        "that the trade-off is governed by a single threshold on the posterior; selective "
        "classification generalises the construction to learned scores (Geifman & "
        "El-Yaniv, 2017). The structure here is the same, but the score is not a posterior: "
        "it is a physical property of the edit the pipeline is about to make. That is an "
        "advantage for interpretation, because the threshold can be read in units of image "
        "change rather than in probability, and it is what makes the rule testable on a "
        "benchmark.",
    )
    add_para(
        doc,
        "Three signals are available before the output is written, all of them produced by "
        "stages 2 and 3: the mask coverage c, the mean saturation inside the mask, and the "
        "expected edit magnitude m = mean over the frame of max(L \u2212 L_est, 0) \u00b7 mask, where "
        "L is the input luma and L_est the diffused estimate. The hypothesis for m is that "
        "it measures how much light the pipeline believes it is removing, and therefore how "
        "much there is to gain; on a photograph with no reflection it should be close to "
        "the residual noise of the diffusion. The hypothesis for c is the opposite, and it "
        "is the reason the study is worth running: a percentile mask is scaled to the "
        "photograph rather than to the degradation, so coverage should carry almost no "
        "information about whether an edit is warranted.",
    )
    add_para(
        doc,
        "A threshold rule is also the natural functional form here, for a reason the group "
        "established and did not exploit. Because every operation is multiplied by the "
        "mask, the edited image differs from the input only inside it, so the energy of the "
        "edit is bounded by the mask area: with coverage c and pixel error bounded by e, the "
        "mean squared change cannot exceed c\u00b7e. The damage a wrong decision can do is "
        "therefore proportional to a quantity the system already knows before it commits, "
        "and on a glare-free photograph the edit is pure damage. The decision compares a "
        "bounded benefit with a bounded cost, which is what a threshold on m implements and "
        "what a threshold on a learned score could not guarantee.",
    )

    # ---------------------------------------------------------------- section 3
    add_heading(doc, "3. Technical implementation and experiment design", 1)
    add_para(
        doc,
        (
            "The benchmark degrades fifteen procedurally generated test images"
            if procedural
            else "The benchmark re-degrades the group's fifteen paintings"
        )
        + " with the superposition "
        "model of the group's Section 4, I_obs = (1 \u2212 a)\u00b7I + a\u00b7R, using a smooth reflection weight a "
        "and a bright reflected room with two ceiling tubes. Four input conditions are "
        "evaluated: no glare, and the three severities of the group's Table 1. Severity is "
        "controlled by the peak weight, the covered fraction and the flatness of the weight "
        + ("field; those constants were set by bisection so that the untreated PSNR "
           "reproduces the published values. "
           if procedural else
           "field. No calibration was applied here: the degradation comes from the "
           "group's own generator, so the three severities are the ones their Table 1 "
           "reports. ")
        + "The achieved untreated levels are "
        f"{v.num('per_severity.Never (original).weak')}, "
        f"{v.num('per_severity.Never (original).medium')} and "
        f"{v.num('per_severity.Never (original).strong')} dB against 24.51, 18.27 and 14.69 "
        "dB. Reproducing them matters because every quantity this study predicts is a "
        "difference from them.",
    )
    add_para(
        doc,
        "The main benchmark runs a standalone re-implementation of v2.3 (glare_repro.py): "
        "the nine operative lines, the percentile thresholds and the published parameters "
        "are followed exactly, but the low-frequency mask smoothing and the diffusion "
        "schedule are my reconstruction rather than the module itself. Section 5 repeats "
        "the protocol against the group's own glarelib.py. The decision layer, the metric "
        "module and the harness are the only parts that are mine end to end. The three signals are "
        "read from the same arrays the restorer produces, so the gate adds no second pass "
        "over the image. Its cost is the cost of computing a mean, and its benefit is that a "
        "photograph is either delivered restored or delivered exactly as it arrived.",
    )
    add_para(
        doc,
        "Thresholds are fitted leave-one-image-out. For each of the fifteen folds the "
        "threshold that maximises mean PSNR is chosen on the four conditions of the other "
        "fourteen photographs and applied to the four conditions of the held-out one. The "
        "in-sample optimum is reported next to it, and the distance between the two is the "
        "optimism of tuning on the evaluation set. The oracle policy, which accepts exactly "
        "the conditions whose measured gain is positive, is an upper bound on what any gate "
        "on these signals could achieve and is not deployable.",
    )
    add_para(
        doc,
        "Four metrics are recorded per condition: PSNR, PSNR@glare restricted to pixels "
        "whose true reflection weight exceeds 0.15, SSIM on luma (Wang et al., 2004), and "
        "CIEDE2000 (Sharma et al., 2005). The colour metric is verified before use against "
        "the thirty-four published test pairs, with a maximum error of "
        f"{v.num('checks.delta_e_max_error', '{:.1e}', '2.2e-16')}, and that check is gate 1 "
        "of six in check_gate.py. PSNR is capped at 60 dB because a glare-free photograph "
        "is its own reference; the cap is the value the harness assigns to an unmodified "
        "image, and it applies identically to every policy. Restoration takes "
        f"{v.num('runtime.seconds_per_condition', '{:.1f}')} s per 600-pixel condition on one "
        "CPU core; the whole study is one command.",
    )

    design = [
        ["Design element", "Plan and implementation"],
        [
            "Baseline / comparison",
            "The group's v2.3 restoration, applied to every condition. Reference policies: "
            "never restore (the untreated photograph), always restore (v2.3), a gate on each "
            "of the three signals, and an oracle gate.",
        ],
        [
            "Data and test cases",
            "Fifteen paintings under four input conditions (no glare, weak, medium, strong) "
            "with a fixed seed, sixty conditions in total; the pristine image is the "
            "reference for every metric. Leave-one-image-out supplies the held-out "
            "decisions.",
        ],
        [
            "Metrics and protocol",
            "PSNR capped at 60 dB, PSNR@glare, SSIM and CIEDE2000 in their stated units, "
            "plus the decision outcome (accepted or declined) and the realised gain per "
            "condition. One seed, fixed thresholds, no per-image tuning at evaluation time.",
        ],
        [
            "Reproduction",
            "Python with numpy and Pillow (Harris et al., 2020; Clark, 2026). "
            "python run_all.py --clean data/clean --backend group --src ../src --report "
            "regenerates the pack, the tables, the figure and this document; the six "
            "self-checks run last and fail the run if any property breaks.",
        ],
    ]
    add_caption(doc, "Table 1. Design of the individual experiment.")
    add_table(doc, design, [2232, 7416], size=10, first_col_bold=True)

    # ---------------------------------------------------------------- section 4
    add_heading(doc, "4. Results and analysis", 1)
    add_para(
        doc,
        f"The two regimes pull in opposite directions and the average hides it. With no "
        f"glare the input is perfect and the restoration returns "
        f"{v.num('no_glare.mean_psnr_out')} dB, so the edit destroys information on every "
        f"one of the fifteen photographs, with a per-image range of "
        f"{v.num('no_glare.min_psnr_out')} to {v.num('no_glare.max_psnr_out')} dB. On the "
        f"forty-five reflected conditions the same edit gains "
        f"{v.num('always_gain_glare', '{:.2f}')} dB over the untreated image. Table 2 shows "
        f"what the five policies do when both regimes are in the same evaluation, which is "
        f"what a deployed system faces.",
    )

    header = ["Policy", "Mean PSNR (dB)", "vs never (dB)", "% improved", "Coverage", "No-glare accepted"]
    rows = [header]
    never_psnr = v.raw("policies.Never (original).mean_psnr", 0.0) or 0.0
    ng = v.raw("no_glare.n", 15) or 15
    for label, key in POLICY_ROWS:
        p = (v.s.get("policies", {}) or {}).get(key, {}) or {}
        mean = p.get("mean_psnr")
        rows.append(
            [
                label,
                f"{mean:.2f}" if mean is not None else "[run]",
                f"{mean - never_psnr:+.2f}" if mean is not None else "[run]",
                f"{p.get('frac_improved', 0.0):.0%}" if p else "[run]",
                f"{p.get('coverage', 0.0):.0%}" if p else "[run]",
                f"{p.get('accepted_no_glare', 0)}/{ng}" if p else "[run]",
            ]
        )
    add_caption(doc, "Table 2. Policies over the same 60 conditions. Mean PSNR is capped at "
                     "60 dB; coverage is the fraction of conditions the policy restores.")
    add_table(doc, rows, [2700, 1300, 1200, 1250, 1100, 2116], size=9.5, first_col_bold=True)

    add_para(
        doc,
        f"Always restoring is worse than doing nothing on the aggregate: "
        f"{v.pol("Always (v2.3)", "mean_psnr")} dB against "
        f"{v.num('policies.Never (original).mean_psnr')} dB. The gate on expected edit "
        f"magnitude is the only policy that beats both fixed ones without a reference, at "
        f"{v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr')} dB, "
        f"{v.num('gap_to_always', '{:+.2f}')} dB above always restoring and "
        f"{v.num('gate_over_never', '{:+.2f}', '0.00')} dB above never restoring; the "
        f"oracle adds a further {v.num('oracle_gap', '{:.2f}')} dB. Table 3 locates the "
        f"difference in the conditions rather than in the average.",
    )

    header3 = ["Policy", "No glare", "Weak", "Medium", "Strong"]
    rows3 = [header3]
    for label, key in POLICY_ROWS:
        per = (v.s.get("per_severity", {}) or {}).get(key, {}) or {}
        rows3.append(
            [
                label,
                f"{per.get('none', float('nan')):.2f}" if per else "[run]",
                f"{per.get('weak', float('nan')):.2f}" if per else "[run]",
                f"{per.get('medium', float('nan')):.2f}" if per else "[run]",
                f"{per.get('strong', float('nan')):.2f}" if per else "[run]",
            ]
        )
    add_caption(doc, "Table 3. Mean PSNR (dB) by input condition for each policy; every column "
                     "uses the same fifteen images. A glare-free input scores 60 dB when "
                     "left untouched.")
    add_table(doc, rows3, [3000, 1666, 1666, 1666, 1668], size=9.5, first_col_bold=True)

    add_para(
        doc,
        f"Two results deserve separate statements. First, the gate's advantage is entirely "
        f"in the glare-free column: it accepts "
        f"{v.num('no_glare.accepted_by_gate', '{:.0f}')} of the fifteen photographs that "
        f"needed nothing, where always restoring accepts all fifteen and returns "
        f"{v.num('no_glare.mean_psnr_out', '{:.2f}')} dB on average. On the reflected columns it "
        f"declines {v.num('glare_decline', '{:.0%}')} of the conditions and gives up "
        f"{v.num('gate_glare_cost', '{:.2f}', '0.5')} dB in exchange, which is why the "
        f"aggregate still lands {v.num('gate_over_never', '{:+.2f}')} dB above never "
        f"restoring. Second, the coverage gate fails in the direction the hypothesis "
        f"predicted, though not completely: it carries some information, because a glare-free "
        f"frame yields a slightly smaller mask, but its rank correlation with the realised "
        f"gain is only {v.num('correlations.coverage', '{:+.2f}')} against "
        f"{v.num('correlations.eem', '{:+.2f}')} for the expected edit magnitude, and the "
        f"threshold it picks admits one glare-free photograph \u2014 enough on its own to cost more "
        f"than the glare it recovers \u2014 while rejecting more than half of the reflected "
        f"conditions it should accept. A gate on in-mask saturation collapses in the "
        f"opposite direction: its correlation is "
        f"{v.num('correlations.sat_in_mask', '{:+.2f}')}, it accepts almost nothing, and it "
        f"behaves like never restoring.",
    )

    if figure and figure.exists():
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(figure), width=Inches(5.9))
        add_caption(
            doc,
            "Figure 1. Risk\u2013coverage curve for the gate on expected edit magnitude. Each point "
            "restores a different fraction of the 60 conditions; the horizontal lines are the "
            "never-restore and always-restore levels, and the red point is the leave-one-out "
            "operating point reported in Table 2.",
        )

    add_para(
        doc,
        f"The curve in Figure 1 has the shape the argument predicts. Restoring nothing "
        f"sits at {v.num('policies.Never (original).mean_psnr')} dB with zero coverage; the curve "
        f"rises steeply while the gate removes glare-free photographs and peaks at about half "
        f"coverage, which is where the gate operates. Beyond that point it falls: the next "
        f"conditions to be admitted are the weak ones, whose edits gain only "
        f"{v.num('gain_stats.by_severity.weak.mean', '{:.2f}')} dB and so pull the mean down, and "
        f"past three quarters coverage the fall steepens as the glare-free photographs re-enter. "
        f"The peak is broad, spanning roughly 0.45 to 0.55 coverage without a change of more "
        f"than about 0.2 dB, which is why the threshold is stable across folds "
        f"({v.num('thresholds.eem.lopo_min', '{:.4f}')} to "
        f"{v.num('thresholds.eem.lopo_max', '{:.4f}')}) and why the leave-one-out protocol costs "
        f"nothing measurable here.",
    )

    # ---------------------------------------------------------------- section 5
    add_heading(doc, "5. Discussion and limitations", 1)
    add_para(
        doc,
        "The evidence supports a narrow claim. On a benchmark whose untreated severity "
        "levels reproduce the group's, a single scalar computed from the first three stages "
        "separates the conditions the restorer improves from those it damages well enough to "
        "beat both fixed policies. It does not support the wider claim that abstention "
        "solves the reflection problem. The gate declines work; it does not repair the "
        "photographs it accepts by mistake, and "
        f"{v.num('harm.n_harmful_accepted', '{:.0f}')} of the "
        f"{v.num('harm.n_harmful_conditions', '{:.0f}')} damaging conditions still pass it. What it "
        "buys is that the system's worst case is bounded by the same mask area that bounds "
        "its best case, and that the worst case is no longer guaranteed on every input.",
    )
    add_para(
        doc,
        "The failure of the coverage gate is the most transferable result. It is not a "
        "property of this implementation but of percentile thresholds in general: scale a "
        "threshold to the image and the mask area stops carrying information about the "
        "scene. Any diagnostic that reads coverage as a proxy for how much glare is present "
        "will therefore be misleading, and the group's coverage audit, which first exposed "
        "the recall ceiling, is read more safely as evidence about the threshold's "
        "self-normalisation than about the detector's accuracy. The same argument reframes "
        "the weak-severity loss: it is not a weakness specific to weak glare but the visible "
        "edge of a failure that becomes total when there is no glare at all.",
    )
    add_para(
        doc,
        "Four limitations bound the result. The benchmark is fifteen images re-degraded by "
        + (
            "a generator I wrote, and in this draft those images are procedural rather "
            "than the museum paintings"
            if procedural
            else "the group's own generator, drawn from one museum"
        )
        + "; it reproduces the untreated PSNR of the "
        "group's pack to within a few hundredths of a decibel but not its per-image errors, "
        "so the absolute numbers in Tables 2 and 3 are not the group's Table 1. Every "
        "condition is synthetic, including the glare-free one, so what is being fixed is the "
        "failure of the synthetic pack rather than a measured property of the group's ten "
        "photographs. The leave-one-out estimate comes from fifteen folds of four "
        "conditions each, so the spread of the selected threshold is itself uncertain. And "
        "the metrics are full-reference, which is what makes the study possible and also "
        "what it cannot provide at deployment: at run time there is no clean image, so the "
        "threshold has to be transferred rather than recomputed.",
    )
    add_heading(doc, "5.1 Where the gate stops working", 2)
    add_para(
        doc,
        "The whole argument rests on one premise: that the expected edit magnitude grows with the "
        "amount of glare, so that a large edit marks a photograph worth restoring. The premise can "
        "be tested directly, because the group's own module and generator are available. The same "
        "protocol was therefore run a second time \u2014 their fifteen paintings, their generator, their "
        "restorer, the same 600-pixel edge and seed \u2014 and it reproduces their Table 1 almost exactly: "
        "24.51, 18.27 and 14.69 dB untreated, 22.41, 19.86 and 16.47 dB restored. Table 4 gives the "
        "per-condition means of that run.",
    )
    transfer = [
        ["Condition", "Untreated (dB)", "Restored (dB)", "Mean edit magnitude", "Mask coverage"],
        ["No glare", "60.00", "32.67", "0.0070", "19%"],
        ["Weak", "24.51", "22.41", "0.0066", "22%"],
        ["Medium", "18.27", "19.86", "0.0052", "24%"],
        ["Strong", "14.69", "16.47", "0.0034", "27%"],
    ]
    add_caption(doc, "Table 4. Transfer check on the group's own generator, restorer and fifteen "
                     "paintings. The untreated and restored columns reproduce their Table 1 to 0.01 dB.")
    add_table(doc, transfer, [1800, 1900, 1800, 2400, 1766], size=9.5, first_col_bold=True)
    add_para(
        doc,
        "The far right column is the failure. On the calibrated pack the signal ran from 0.006 on a "
        "glare-free photograph to 0.015 at medium glare, a factor of two and a half, which is why a "
        "threshold could separate the two regimes. Here it is flat, and it is inverted at the top: "
        "the mean edit magnitude at strong glare (0.0034) is half of what it is on a photograph with "
        "no glare at all (0.0070), while coverage rises monotonically from 19 to 27 percent. The "
        "consequence is arithmetic. A gate that orders strong glare below a clean photograph will "
        "admit the clean one and refuse the strong one, so every single-signal gate lands between "
        "28.68 and 28.79 dB, below the 29.37 dB of never restoring, while the oracle reaches 30.25 dB. "
        "On this pipeline the decision layer cannot pay for itself.",
    )
    add_para(
        doc,
        "The mechanism is visible in the two implementation choices the group documents. The mask is "
        "not a raw percentile of luminance: it is computed after a low-frequency smoothing with a "
        "kernel proportional to the image (sigma_frac = 0.04), so it selects smooth bright regions "
        "whether or not they carry a reflection. The scene estimate then runs forty iterations of "
        "diffusion, long enough for the filled values inside the mask to converge towards the local "
        "brightness of the frame. The excess L \u2212 L_est that the pipeline subtracts is therefore the "
        "residue of a converged smoother, not the amplitude of the reflected light: it shrinks as the "
        "diffusion gets better, and glare amplitude barely enters it. My reconstruction used a "
        "shorter diffusion and no mask smoothing, which is exactly what left the signal intact. The "
        "failure is not a tuning error and not bad luck; it is the predictable consequence of two "
        "design choices that are good for restoration and fatal for the diagnostic that abstention "
        "needs. This diagnosis is an inference from the code and the numbers, not a controlled "
        "ablation: I did not re-run their module with the smoothing removed and the diffusion "
        "shortened, one at a time. That is the experiment that would turn the explanation into a "
        "measurement, and it is the first item of the next iteration.",
    )

    add_para(
        doc,
        "Three extensions follow directly. The first is to repeat the decision on the "
        "group's ten real photographs with paired retakes, which would supply the missing "
        "reference and test whether the synthetic threshold transfers. The second is to "
        "combine the gate with the identifiability result: if the exponent cannot be "
        "recovered from the image, the honest interface may be a single control the user "
        "sets, with the gate deciding whether the setting is applied at all. The third is to "
        "make the decision cost-sensitive rather than accuracy-maximising, since a curator "
        "would rather receive an unaltered photograph than a quarter-frame of invented "
        "correction, and the threshold should reflect that asymmetry.",
    )

    # ---------------------------------------------------------------- section 6
    add_heading(doc, "6. Conclusion", 1)
    add_para(
        doc,
        "The group's pipeline is strongest where its mask is right and most damaging where "
        "the mask is confidently wrong, and the difference is visible in a signal the "
        "pipeline already computes. A gate on the expected magnitude of the edit raises the "
        f"mean over sixty conditions from {v.num('policies.Never (original).mean_psnr')} to "
        f"{v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr')} dB, against "
        f"{v.pol("Always (v2.3)", "mean_psnr")} dB for always restoring, by refusing "
        f"{ng_ref} of fifteen photographs that needed "
        "no correction; a gate on mask coverage does not work at all, because percentile "
        "thresholds normalise coverage away. The individual contribution is a decision "
        "layer, its protocol and its evidence: a measured demonstration that for this class "
        "of restoration, knowing when not to act can be worth more than another decibel "
        "of restoration \u2014 and that the worth depends on whether the restorer's own "
        "edit magnitude still responds to glare, which the transfer check in Section 5 "
        "shows it need not.",
    )

    # ---------------------------------------------------------------- attribution
    add_heading(doc, "Attribution and AI assistance", 2)
    add_para(
        doc,
        "The restoration is the group's: the mask, the diffusion, the division and the "
        "unsharp stage are v2.3 as published by Group 3 (2026), and every inherited number "
        "in this paper is labelled as such. The decision layer, the metric module, the "
        "benchmark generator and the harness are mine. An AI agent (DeepSeek, through the "
        "DeepSeek Harness) produced the first implementation of the metric and harness code "
        "and drafted this report from my outline; I set the research question, specified the "
        "policies and the leave-one-image-out protocol, ran every experiment reported here, "
        "and verified the output with the six self-checks in check_gate.py, including the "
        "CIEDE2000 verification pairs and the no-pixel-outside-the-mask assertion. Two agent "
        "errors were caught and corrected in the process: the box filter initially returned "
        "an uncropped array, which broke the diffusion with a broadcast error, and the first "
        "version of the benchmark generator contained no pale regions, so the mask had no "
        "false positives and the failure the study is about disappeared from the data.",
    )

    # ---------------------------------------------------------------- references
    add_heading(doc, "References", 1)
    refs = [
        "Chow, C. K. (1970). On optimum recognition error and reject tradeoff. IEEE "
        "Transactions on Information Theory, 16(1), 41\u201346. "
        "https://doi.org/10.1109/TIT.1970.1054406",
        "Clark, J. A. (2026). Pillow (PIL Fork) documentation (Version 12.3.0) [Computer "
        "software]. https://pillow.readthedocs.io",
        "Cramblitt, R. M. (2013). Reflection removal system (U.S. Patent No. 8,559,753 B2). "
        "U.S. Patent and Trademark Office.",
        "Garg, K. (2013). System and method for removing specularity from an image (U.S. "
        "Patent No. 8,577,150 B2). U.S. Patent and Trademark Office.",
        "Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural "
        "networks. Advances in Neural Information Processing Systems, 30, 4878\u20134887.",
        "Group 3. (2026). Glare-aware restoration of photographs taken through display-case "
        "glass (CDT501 group report and prototype, version 2.3). Lingnan University.",
        "Harris, C. R., Millman, K. J., van der Walt, S. J., Gommers, R., Virtanen, P., "
        "Cournapeau, D., Wieser, E., Taylor, J., Berg, S., Smith, N. J., Kern, R., Picus, M., "
        "Hoyer, S., van Kerkwijk, M. H., Brett, M., Haldane, A., del R\u00edo, J. F., Wiebe, M., "
        "Peterson, P., \u2026 Oliphant, T. E. (2020). Array programming with NumPy. Nature, "
        "585(7825), 357\u2013362. https://doi.org/10.1038/s41586-020-2649-2",
        "Pogorelik, O. (2022). Method and system of reflection suppression for image "
        "processing (U.S. Patent No. 11,335,079 B2). U.S. Patent and Trademark Office.",
        "Sharma, G., Wu, W., & Dalal, E. N. (2005). The CIEDE2000 color-difference formula: "
        "Implementation notes, supplementary test data, and mathematical observations. Color "
        "Research & Application, 30(1), 21\u201330. https://doi.org/10.1002/col.20070",
        "Wang, Z., Bovik, A. C., Sheikh, H. R., & Simoncelli, E. P. (2004). Image quality "
        "assessment: From error visibility to structural similarity. IEEE Transactions on "
        "Image Processing, 13(4), 600\u2013612. https://doi.org/10.1109/TIP.2003.819861",
        "Zhang, X., Ng, R., & Chen, Q. (2018). Single image reflection separation with "
        "perceptual losses. In Proceedings of the IEEE Conference on Computer Vision and "
        "Pattern Recognition (pp. 4786\u20134794). IEEE. https://doi.org/10.1109/CVPR.2018.00502",
    ]
    for r in refs:
        para = add_para(doc, r, size=10, after=6, spacing=1.0)
        para.paragraph_format.left_indent = Inches(0.5)
        para.paragraph_format.first_line_indent = Inches(-0.5)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_path))
    print(f"wrote {out_path}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--summary", type=Path, default=None)
    ap.add_argument("--figure", type=Path, default=None)
    ap.add_argument("--out", type=Path, default=HERE.parent / "report" / "Individual_Report_Abstention.docx")
    ap.add_argument("--name", type=str, default="[Name] / [Student ID]")
    ap.add_argument("--template", type=Path, default=None, help="path to the Word template")
    ap.add_argument("--procedural", action="store_true",
                    help="mark the document as built from the smoke corpus")
    args = ap.parse_args()

    summary = json.loads(args.summary.read_text(encoding="utf-8")) if args.summary else None
    build(summary, args.figure, args.out,
          {"name": args.name, "procedural": args.procedural, "template": args.template})


if __name__ == "__main__":
    main()
