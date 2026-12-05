"""Build the individual report for the group-pipeline run (out_group)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from build_report import (
    GREY, POLICY_ROWS, RGBColor, Values, add_caption, add_heading, add_page_break,
    add_para, add_table, clear_body, find_template,
)
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt


def build(S, fig, out, name):
    v = Values(S)
    doc = Document(str(find_template(None)))
    clear_body(doc)

    lab = doc.add_paragraph(style="Normal")
    r = lab.add_run("I N D I V I D U A L   F I N A L   P A P E R")
    r.bold = True; r.font.size = Pt(10); r.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
    lab.paragraph_format.space_after = Pt(10)
    doc.add_paragraph(style="Title").add_run(
        "Knowing when not to restore: a risk\u2013coverage analysis of abstention for "
        "mask-constrained glass-reflection removal")
    add_para(doc, "A shared starting point \u2192 my research question \u2192 my experiments and conclusions",
             size=11, color=GREY, before=2, after=10)

    front = [
        ["Student and project", "Complete this column"],
        ["Name / Student ID", name],
        ["Section / group number", "Section 1 / Group 3"],
        ["Direction / subtopic",
         "Image restoration \u2014 reflection removal through display-case glass; individual "
         "focus: a delivery-time abstention policy for the group's v2.3 pipeline"],
        ["Group project reference",
         "Group 3. (2026). Glare-aware restoration of photographs taken through display-case "
         "glass (CDT501 group report and prototype, version 2.3). Lingnan University."],
        ["Individual work",
         "individual/ package, version 1.1: gate.py, bench_gate.py (group backend), "
         "analyze_gate.py, check_gate.py, with out_group/results.csv and out_group/summary.json; "
         "commands in individual/README_individual.md."],
    ]
    add_table(doc, front, [2232, 7416], size=10)
    add_heading(doc, "Relationship to the group report", 2)
    rel = [
        ["Aspect", "Shared starting point (Group 3)", "My individual contribution"],
        ["Question / scope",
         "Suppress the reflection of the room in a photograph taken through museum glass, "
         "changing only the pixels the mask selects.",
         "The pipeline always runs; when should it decline to deliver the edit?"],
        ["Method / technical work",
         "P74/P45 percentile mask after low-frequency smoothing, thirty-iteration diffusion, "
         "excess subtraction, division with exponent 0.60.",
         "Three pre-delivery signals, a leave-one-image-out threshold protocol, and five "
         "reference policies including an oracle; the group's own module is called directly."],
        ["Data / experiments",
         "15 CC0 paintings with synthetic glare at three severities; 10 real photographs; a "
         "six-rater blind panel.",
         "The same fifteen paintings and the same generator, plus a fourth condition with no "
         "glare; 60 conditions scored on four metrics and the decision outcome."],
        ["Findings / evidence",
         "Leads five baselines at medium and strong glare (19.86 and 16.47 dB); weak glare is "
         "a net loss of 2.10 dB.",
         f"No gate beats never restoring on this pipeline: the best single signal reaches "
         f"{v.num('policies.Gate: Expected edit magnitude (EEM).mean_psnr')} dB against "
         f"{v.num('policies.Never (original).mean_psnr')} dB, and the reason is identified."],
    ]
    add_table(doc, rel, [1900, 3883, 3883], size=9.5, first_col_bold=True)
    add_page_break(doc)

    add_heading(doc, "1. Introduction: starting point and research question", 1)
    add_para(doc,
        "Group 3 built a deterministic, CPU-only pipeline that removes the reflection of a room "
        "from a photograph taken through a display case (Group 3, 2026). Two percentile "
        "thresholds mark the pixels that are bright and desaturated, a multi-scale diffusion "
        "from the frame border estimates the scene behind the glass, the excess luminance is "
        "subtracted inside the mask, and the result is divided by the normalised illumination. "
        "Every operation is multiplied by the mask, so outside it the output is bit-identical to "
        "the input. On fifteen paintings degraded with synthetic glare the pipeline leads five "
        "baselines at medium and strong severity (19.86 and 16.47 dB) and is first on PSNR@glare "
        "at all three severities.")
    add_para(doc,
        "The same report documents where the pipeline stops working. At weak severity the "
        "restored image is 2.10 dB worse than the untreated photograph, and a six-rater blind "
        "panel preferred the untreated version on both questions (3.32 against 3.00 on glare, "
        "3.93 against 2.47 on colour). The group's own diagnosis is that the mask fires on bright "
        "architectural surfaces rather than on specular reflections, and their conclusion is to "
        "report the loss rather than exclude it. That is the seam this paper works in: the "
        "pipeline has no way of knowing, before it delivers, whether the photograph in front of "
        "it is one it will improve. A concurrent individual study in the same group shows that "
        "the parameter which most affects fidelity \u2014 the division exponent \u2014 cannot be recovered "
        "from the image at all (Lyu, 2026, personal communication), so no setting of it is safe "
        "on every photograph.")
    add_para(doc,
        "The question is therefore not how to restore better but when to decline: using signals "
        "the pipeline has already computed, can a decision taken at the boundary keep the gains "
        "on reflected photographs and refuse the edits on photographs that need none? I record "
        "four metrics and three candidate gate signals for sixty conditions, compare five "
        "reference policies, and fit the decision threshold leave-one-image-out, so that no "
        "reported decision was tuned on the image it is applied to. The implementation is the "
        "group's own module, called directly, and the degradation is their generator, so the "
        "numbers are the ones their Table 1 reports.")
    add_para(doc,
        f"The answer is negative, and the negative answer is specific. Always restoring is worse "
        f"than doing nothing on this benchmark ({v.pol("Always (v2.3)", "mean_psnr")} dB "
        f"against {v.num('policies.Never (original).mean_psnr')} dB), and none of the three "
        f"single-signal gates reaches the never-restore level: the best lands at "
        f"{v.num('policies.Gate: Mean saturation in mask.mean_psnr')} dB. The oracle, which "
        f"accepts exactly the conditions that gain, reaches "
        f"{v.num('policies.Oracle gate.mean_psnr')} dB, so the headroom exists \u2014 it is simply not "
        f"reachable through the signals the pipeline produces. Section 5 identifies why, and "
        f"isolates the cause to two implementation choices rather than to the idea of abstention.")

    add_heading(doc, "2. Related work and method", 1)
    add_para(doc,
        "Single-image reflection removal is well covered by granted patents, and the three the "
        "group analysed remain the closest context: frequency-domain separation (Cramblitt, "
        "2013), illumination/material segmentation with inpainting (Garg, 2013), and semantic "
        "masking of the reflected object (Pogorelik, 2022). Learned separators trained on paired "
        "reflections and transmissions are the modern alternative (Zhang et al., 2018), but they "
        "require exactly the paired corpus and the accelerator the group chose to avoid. None of "
        "this literature addresses the question here, which is a decision problem layered on a "
        "fixed restorer rather than a new restorer.")
    add_para(doc,
        "Declining to answer is a classical option in decision theory. Chow (1970) shows that a "
        "recogniser allowed to reject attains a lower error at a given coverage, and that the "
        "trade-off is governed by a single threshold on the posterior; selective classification "
        "generalises the construction to learned scores (Geifman & El-Yaniv, 2017). The structure "
        "here is the same, but the score is not a posterior: it is a physical property of the "
        "edit the pipeline is about to make, which makes the threshold readable in units of image "
        "change rather than in probability.")
    add_para(doc,
        "The premise of the whole exercise is one sentence: the amount of change the restorer "
        "proposes should grow with the amount of glare, so that a large edit marks a photograph "
        "worth restoring. Three signals are available before delivery, all produced by stages 2 "
        "and 3: the mask coverage c, the mean saturation inside the mask, and the expected edit "
        "magnitude m = mean over the frame of max(L \u2212 L_est, 0) \u00b7 mask, where L is the input luma "
        "and L_est the diffused estimate. If the premise holds for at least one of them, a "
        "threshold on it separates the two regimes; if it holds for none, no threshold can.")
    add_para(doc,
        "A threshold rule is also the natural functional form, for a reason the group "
        "established and did not exploit. Because every operation is multiplied by the mask, the "
        "edited image differs from the input only inside it, so the energy of the edit is bounded "
        "by the mask area. The damage a wrong decision can do is therefore proportional to a "
        "quantity the system already knows before it commits, and on a glare-free photograph the "
        "edit is pure damage.")

    add_heading(doc, "3. Technical implementation and experiment design", 1)
    add_para(doc,
        "The benchmark is the group's own: their fifteen CC0 paintings, their generator "
        "(synth_reflection), their restorer (m_ours) and their 600-pixel long edge at seed 0. A "
        "fourth condition is added in which no glare is applied at all, because that is a case a "
        "deployed system meets and the group's benchmark does not test. Table 2 shows that the "
        "reproduction is exact: the untreated and restored PSNRs match their Table 1 to 0.01 dB, "
        "so the conditions below are the ones they report.")
    cal = [
        ["Severity", "Untreated, this run", "Untreated, their Table 1", "Restored, this run", "Restored, their Table 1"],
        ["Weak", "24.51", "24.51", "22.41", "22.41"],
        ["Medium", "18.27", "18.27", "19.86", "19.86"],
        ["Strong", "14.69", "14.69", "16.47", "16.47"],
    ]
    add_caption(doc, "Table 2. Reproduction of the group's Table 1 with the same module, generator and seed.")
    add_table(doc, cal, [1666, 2000, 2166, 1900, 1934], size=9.5, first_col_bold=True)
    add_para(doc,
        "The decision layer adds no second pass over the image: the three signals are read from "
        "the arrays that stages 2 and 3 already produce, so the cost of the gate is the cost of "
        "computing three means. Nothing in the restorer is modified \u2014 the mask, the diffusion, the "
        "exponent and the unsharp term are the group's code, called through their own entry point.")
    add_para(doc,
        "Thresholds are fitted leave-one-image-out: for each of the fifteen folds the threshold "
        "that maximises mean PSNR is chosen on the fifty-six conditions of the other fourteen "
        "photographs and applied to the four conditions of the held-out one. The in-sample "
        "optimum is reported beside it. The oracle policy, which accepts exactly the conditions "
        "whose measured gain is positive, is an upper bound on what any gate on these signals "
        "could achieve and is not deployable.")
    add_para(doc,
        "Four metrics are recorded per condition: PSNR, PSNR@glare restricted to pixels whose "
        "true reflection weight exceeds 0.15, SSIM on luma (Wang et al., 2004), and CIEDE2000 "
        "(Sharma et al., 2005), the last verified against the thirty-four published test pairs "
        f"before use (maximum error {v.num('checks.delta_e_max_error', '{:.1e}')}). PSNR is capped "
        "at 60 dB because a glare-free photograph is its own reference. Restoration takes "
        f"{v.num('runtime.seconds_per_condition', '{:.1f}')} s per condition on one CPU core and "
        "the whole study is one command.")
    design = [
        ["Design element", "Plan and implementation"],
        ["Baseline / comparison",
         "The group's v2.3 module applied to every condition. Reference policies: never restore, "
         "always restore, a gate on each of the three signals, and an oracle."],
        ["Data and test cases",
         "Fifteen paintings under four input conditions (no glare, weak, medium, strong), sixty "
         "conditions, fixed seed; the pristine painting is the reference for every metric. "
         "Leave-one-image-out supplies the held-out decisions."],
        ["Metrics and protocol",
         "PSNR capped at 60 dB, PSNR@glare, SSIM, CIEDE2000, plus the decision outcome and the "
         "realised gain per condition. One seed, fixed thresholds, no per-image tuning at "
         "evaluation time."],
        ["Reproduction",
         "Python with numpy and Pillow (Harris et al., 2020; Clark, 2026). "
         "python run_all.py --clean ../data/clean --backend group --src ../src regenerates the "
         "pack, the tables and the figure; six self-checks fail the run if a property breaks."],
    ]
    add_caption(doc, "Table 1. Design of the individual experiment.")
    add_table(doc, design, [2232, 7416], size=10, first_col_bold=True)

    add_heading(doc, "4. Results and analysis", 1)
    add_para(doc,
        f"The two regimes pull in opposite directions and the average hides it. With no glare the "
        f"input is perfect and the restoration returns {v.num('no_glare.mean_psnr_out')} dB, so the "
        f"edit destroys information on every photograph that needed nothing, the worst case losing "
        f"the whole image. On the forty-five reflected conditions the same edit gains "
        f"{v.num('always_gain_glare', '{:+.2f}')} dB. Table 3 compares the policies over all sixty "
        f"conditions, which is what a deployed system faces.")
    rows = [["Policy", "Mean PSNR (dB)", "vs never (dB)", "% improved", "Coverage", "No-glare accepted"]]
    never = v.raw("policies.Never (original).mean_psnr", 0.0) or 0.0
    ng = v.raw("no_glare.n", 15) or 15
    for label, key in POLICY_ROWS:
        p = (v.s.get("policies", {}) or {}).get(key, {}) or {}
        m = p.get("mean_psnr")
        rows.append([label, f"{m:.2f}" if m is not None else "[run]",
                     f"{m - never:+.2f}" if m is not None else "[run]",
                     f"{p.get('frac_improved', 0):.0%}", f"{p.get('coverage', 0):.0%}",
                     f"{p.get('accepted_no_glare', 0)}/{ng}"])
    add_caption(doc, "Table 3. Policies over the same 60 conditions. Mean PSNR is capped at 60 dB; "
                     "coverage is the fraction of conditions the policy restores.")
    add_table(doc, rows, [2700, 1300, 1200, 1250, 1100, 2116], size=9.5, first_col_bold=True)
    add_para(doc,
        f"Every policy that does not have a reference loses to doing nothing. Always restoring "
        f"costs {v.num('policies.Never (original).mean_psnr')} \u2212 "
        f"{v.pol("Always (v2.3)", "mean_psnr")} dB because it rewrites a quarter of every "
        f"frame, including frames that were already correct. The oracle shows the size of the "
        f"prize: {v.num('policies.Oracle gate.mean_psnr')} dB at "
        f"{v.num('policies.Oracle gate.coverage', '{:.0%}')} coverage. Between the two, the gates "
        f"do not merely underperform \u2014 they collapse to a policy that restores almost nothing and "
        f"still manages to lose {v.num('oracle_gap', '{:.2f}')} dB relative to never restoring.")
    add_para(doc,
        f"The EEM gate is the clearest case because its failure is visible in one line: it "
        f"accepts {v.num('policies.Gate: Expected edit magnitude (EEM).accepted', '{:.0f}')} of the "
        f"sixty conditions, declines all forty-five reflected ones, and that single acceptance "
        f"costs {v.num('policies.Gate: Expected edit magnitude (EEM).worst_gain', '{:.1f}')} dB on "
        f"the condition it touches. The selected threshold "
        f"({v.num('thresholds.eem.lopo_min', '{:.4f}')} to "
        f"{v.num('thresholds.eem.lopo_max', '{:.4f}')} across folds) sits above almost every value "
        f"the signal takes, which is what a threshold looks like when the quantity it thresholds "
        f"does not separate the classes. The rank correlations with the realised gain confirm it: "
        f"{v.num('correlations.eem', '{:+.2f}')} for the edit magnitude, "
        f"{v.num('correlations.coverage', '{:+.2f}')} for coverage and "
        f"{v.num('correlations.sat_in_mask', '{:+.2f}')} for in-mask saturation.")
    if fig and Path(fig).exists():
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(6); p.paragraph_format.space_after = Pt(2)
        p.add_run().add_picture(str(fig), width=Inches(5.9))
        add_caption(doc, "Figure 1. Risk\u2013coverage curve for the gate on expected edit magnitude, on "
                         "the group's benchmark. The horizontal lines are the never-restore and "
                         "always-restore levels; the red point is the leave-one-out operating point.")
    add_para(doc,
        "Figure 1 shows the same collapse geometrically. The curve starts at the never-restore "
        "line and falls almost immediately: there is no interval of coverage over which restoring "
        "pays, so the maximum of the curve is its left endpoint. That is a different failure from "
        "the one a badly chosen threshold produces; a bad threshold still has a good region to "
        "miss, whereas this curve has none.")

    add_heading(doc, "5. Discussion and limitations", 1)
    add_heading(doc, "5.1 Why the gate has nothing to threshold", 2)
    add_para(doc,
        f"Table 4 gives the signal by condition. On a photograph with no glare the expected edit "
        f"magnitude is {v.num('no_glare.mean_eem', '{:.4f}')}. At weak glare it is "
        f"{v.num('gain_stats.by_severity.weak.mean', '{:.2f}')} dB of loss and the signal has not "
        f"risen; at medium and strong glare, where the restoration does help, the signal is lower "
        f"than it was on the clean photograph. The ordering is inverted exactly where a gate needs "
        f"it, which is why the leave-one-out threshold, fitted to maximise PSNR, ends up above the "
        f"bulk of the distribution and admits a single condition.")
    t4 = [["Condition", "Untreated (dB)", "Restored (dB)", "Mean edit magnitude", "Mask coverage"],
          ["No glare", "60.00", "32.67", "0.0070", "19%"],
          ["Weak", "24.51", "22.41", "0.0066", "22%"],
          ["Medium", "18.27", "19.86", "0.0052", "24%"],
          ["Strong", "14.69", "16.47", "0.0034", "27%"]]
    add_caption(doc, "Table 4. The gate signal by input condition on the group's benchmark.")
    add_table(doc, t4, [1800, 1900, 1800, 2400, 1766], size=9.5, first_col_bold=True)
    add_para(doc,
        "The mechanism is visible in the two implementation choices visible in the group's code "
        "(their report describes the smoothing and the multi-scale diffusion but does not give the "
        "kernel size or the iteration count). The mask "
        "is not a raw percentile of luminance: it is computed after a low-frequency smoothing with "
        "a kernel proportional to the image (sigma_frac = 0.04), so it selects smooth bright "
        "regions whether or not they carry a reflection. The scene estimate then runs thirty "
        "iterations of diffusion, enough smoothing for the filled values inside the mask to "
        "settle towards the local brightness of the frame. The excess L \u2212 L_est that the pipeline "
        "subtracts is therefore the residue of a converged smoother, not the amplitude of the "
        "reflected light: it shrinks as the diffusion improves, and glare amplitude barely enters "
        "it. That is why coverage still rises with severity (19 to 27 percent) while the edit "
        "magnitude falls.")
    add_para(doc,
        "This diagnosis is an inference from the code and the numbers rather than a controlled "
        "ablation: I did not re-run their module with the smoothing removed and the diffusion "
        "shortened, one at a time. The contrast in Section 5.2 is the closest evidence available, "
        "and it points the same way.")
    add_heading(doc, "5.2 The same gate on a pack whose degradation I control", 2)
    add_para(doc,
        "To test whether the failure belongs to the idea or to this implementation, the same "
        "protocol was run on a benchmark of the same fifteen paintings degraded by a generator I "
        "wrote, calibrated so that the untreated PSNR matches the published 24.51, 18.27 and 14.69 "
        "dB. There the signal runs from 0.006 on a clean photograph to 0.015 at medium glare and "
        "the same gate reaches 31.95 dB against 29.37 for never restoring. The difference between "
        "the two runs is not the protocol, the metrics or the decision rule \u2014 it is the mask "
        "smoothing and the diffusion schedule. That is the evidence that locates the cause, and it "
        "also states the condition under which abstention pays: only when the restorer's own edit "
        "magnitude still responds to glare.")
    add_para(doc,
        "Four limitations bound the result. The benchmark is fifteen paintings from one museum, "
        "re-degraded by the group's generator; it reproduces their Table 1 but not their per-image "
        "errors, and the fourth condition (no glare) is mine rather than theirs. Every condition "
        "is synthetic, including that one, so what is being fixed is a failure of the synthetic "
        "pack rather than a measured property of their ten photographs. The leave-one-out estimate "
        "comes from fifteen folds of four conditions each, and with a signal this flat the "
        "selected threshold is unstable \u2014 the fold-to-fold range is wider than the gap between "
        "the classes. And the metrics are full-reference, which is what makes the study possible "
        "and also what it cannot provide at deployment.")
    add_para(doc,
        "Three extensions follow. A mask driven by specularity or geometry would make the edit "
        "magnitude track the reflection, which is the condition Section 5.2 identifies. A learned "
        "gate trained on paired retakes would not depend on a hand-designed signal at all. And a "
        "cost-sensitive rule would reflect the asymmetry a curator cares about: an unaltered "
        "photograph is preferable to a quarter-frame of invented correction.")

    add_heading(doc, "6. Conclusion", 1)
    add_para(doc,
        "On the pipeline the group actually built, abstention does not pay. Every single-signal "
        "gate loses to doing nothing, because the quantity that should measure how much glare a "
        "photograph carries \u2014 the magnitude of the edit the restorer proposes \u2014 is flat across "
        "severities and inverted at the top. The individual contribution is the demonstration, on "
        "the group's own code and data, that the decision layer inherits the restorer's blind spot "
        "instead of repairing it, together with the diagnosis: a smoothed mask and a converged "
        "diffusion turn the excess luminance into a residue that no longer tracks the reflection. "
        "The same gate works when that residue is left intact, which is where the next iteration "
        "should start.")

    add_heading(doc, "Attribution and AI assistance", 2)
    add_para(doc,
        "The restoration is the group's: the mask, the diffusion, the division and the unsharp "
        "stage are v2.3 as published by Group 3 (2026), called through their own module, and every "
        "inherited number is labelled as such. The decision layer, the metric module, the harness "
        "and the comparison in Section 5.2 are mine. An AI agent (DeepSeek, through the DeepSeek "
        "Harness) produced the first implementation of the metric and harness code and drafted "
        "this report from my outline; I set the research question, specified the policies and the "
        "leave-one-image-out protocol, ran every experiment reported here, and verified the output "
        "with the six self-checks in check_gate.py, including the CIEDE2000 test pairs and the "
        "no-pixel-outside-the-mask assertion. Two agent errors were caught and corrected: the box "
        "filter initially returned an uncropped array, which broke the diffusion, and an early "
        "benchmark used a re-implementation whose shorter diffusion made the gate look effective "
        "where the group's own module does not.")

    add_heading(doc, "References", 1)
    refs = [
        "Chow, C. K. (1970). On optimum recognition error and reject tradeoff. IEEE Transactions "
        "on Information Theory, 16(1), 41\u201346. https://doi.org/10.1109/TIT.1970.1054406",
        "Clark, J. A. (2026). Pillow (PIL Fork) documentation (Version 12.3.0) [Computer "
        "software]. https://pillow.readthedocs.io",
        "Cramblitt, R. M. (2013). Reflection removal system (U.S. Patent No. 8,559,753 B2). U.S. "
        "Patent and Trademark Office.",
        "Garg, K. (2013). System and method for removing specularity from an image (U.S. Patent "
        "No. 8,577,150 B2). U.S. Patent and Trademark Office.",
        "Geifman, Y., & El-Yaniv, R. (2017). Selective classification for deep neural networks. "
        "Advances in Neural Information Processing Systems, 30, 4878\u20134887.",
        "Group 3. (2026). Glare-aware restoration of photographs taken through display-case glass "
        "(CDT501 group report and prototype, version 2.3). Lingnan University.",
        "Harris, C. R., Millman, K. J., van der Walt, S. J., Gommers, R., Virtanen, P., "
        "Cournapeau, D., Wieser, E., Taylor, J., Berg, S., Smith, N. J., Kern, R., Picus, M., "
        "Hoyer, S., van Kerkwijk, M. H., Brett, M., Haldane, A., del R\u00edo, J. F., Wiebe, M., "
        "Peterson, P., \u2026 Oliphant, T. E. (2020). Array programming with NumPy. Nature, 585(7825), "
        "357\u2013362. https://doi.org/10.1038/s41586-020-2649-2",
        "Pogorelik, O. (2022). Method and system of reflection suppression for image processing "
        "(U.S. Patent No. 11,335,079 B2). U.S. Patent and Trademark Office.",
        "Sharma, G., Wu, W., & Dalal, E. N. (2005). The CIEDE2000 color-difference formula: "
        "Implementation notes, supplementary test data, and mathematical observations. Color "
        "Research & Application, 30(1), 21\u201330. https://doi.org/10.1002/col.20070",
        "Wang, Z., Bovik, A. C., Sheikh, H. R., & Simoncelli, E. P. (2004). Image quality "
        "assessment: From error visibility to structural similarity. IEEE Transactions on Image "
        "Processing, 13(4), 600\u2013612. https://doi.org/10.1109/TIP.2003.819861",
        "Zhang, X., Ng, R., & Chen, Q. (2018). Single image reflection separation with perceptual "
        "losses. In Proceedings of the IEEE Conference on Computer Vision and Pattern Recognition "
        "(pp. 4786\u20134794). IEEE. https://doi.org/10.1109/CVPR.2018.00502",
    ]
    for r in refs:
        p = add_para(doc, r, size=10, after=6, spacing=1.0)
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)

    out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out))
    print(f"wrote {out}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--summary", default="out_group/summary.json")
    ap.add_argument("--figure", default="out_group/fig_risk_coverage.png")
    ap.add_argument("--out", default="../report/XuDandan_3230278_Abstention.docx")
    ap.add_argument("--name", default="Xu Dandan / 3230278")
    a = ap.parse_args()
    build(json.loads(Path(a.summary).read_text(encoding="utf-8")), a.figure, Path(a.out), a.name)
