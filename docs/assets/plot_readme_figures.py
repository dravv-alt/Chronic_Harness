"""Generate publication-style README benchmark figures directly from frozen JSON result artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = Path(__file__).resolve().parent


def load_json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


# Consistent palette + marker/linestyle system mapping across both figures
PALETTE = {
    "Care Ledger (governed)": ("#1B365D", "o", "-"),
    "Temporal SQL control": ("#4B5563", "P", ":"),
    "carememory v1 (eRST)": ("#0F766E", "D", "-"),
    "BM25 (k=12)": ("#D97706", "s", "--"),
    "MiniLM Vector (k=12)": ("#7C3AED", "^", "-."),
    "eRST No-Closure": ("#DC2626", "X", ":"),
    "Care Ledger No-Closure": ("#991B1B", "v", ":"),
    "Full History (1,187 tok)": ("#9CA3AF", "*", "--"),
}


def setup_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 10.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#D1D5DB",
            "axes.linewidth": 0.9,
            "xtick.color": "#374151",
            "ytick.color": "#374151",
            "figure.facecolor": "#FFFFFF",
            "axes.facecolor": "#FFFFFF",
            "savefig.facecolor": "#FFFFFF",
            "savefig.dpi": 220,
        }
    )


def index_by_method_budget(rows: list[dict]) -> dict[tuple[str, int], dict]:
    return {(r["method"], int(r["budget"])): r for r in rows}


def make_fig1() -> None:
    """Discrete comparisons: INT-SYN-01 @256 (correct vs detached) + HA-02 @512 breakdown."""
    cl_sql = index_by_method_budget(load_json("careledger/evidence/temporal/results.json")["results"])
    cl_vec = index_by_method_budget(load_json("careledger/evidence/vector/results.json")["results"])
    cm_syn = index_by_method_budget(
        load_json("carememory/results/original_bench_parity/results.json")["results"]
    )
    ha_cl = load_json("careledger/evidence/public-memory/analysis/health_comparative.json")
    ha_cm = load_json(
        "carememory/results/original_bench_parity/public-memory/analysis/health_comparative.json"
    )

    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.7), gridspec_kw={"width_ratios": [1.0, 0.95, 1.50]})
    fig.subplots_adjust(wspace=0.25, top=0.72, bottom=0.25, left=0.05, right=0.985)

    systems = [
        ("Care Ledger\n(governed)", cl_vec[("governed", 256)], "#1B365D", ""),
        ("Temporal SQL\ncontrol", cl_sql[("temporal_join", 256)], "#4B5563", "//"),
        ("carememory v1\n(eRST)", cm_syn[("eRST", 256)], "#0F766E", ""),
        ("BM25\n(k=12)", cl_vec[("bm25", 256)], "#D97706", ""),
        ("MiniLM\n(k=12)", cl_vec[("vector", 256)], "#7C3AED", ""),
        ("eRST\nNo-Closure", cm_syn[("eRST_no_closure", 256)], "#DC2626", ".."),
        ("CL\nNo-Closure", cl_vec[("ablation", 256)], "#991B1B", "xx"),
    ]
    labels = [s[0] for s in systems]
    colors = [s[2] for s in systems]
    hatches = [s[3] for s in systems]
    x = np.arange(len(systems))

    # Panel A: INT-SYN-01 Correct Rate @256
    ax = axes[0]
    vals_a = [s[1]["correct"] * 100.0 for s in systems]
    toks_a = [s[1]["tokens"] for s in systems]
    bars = ax.bar(x, vals_a, width=0.66, color=colors, edgecolor="#1F2937", linewidth=0.6)
    for b, h in zip(bars, hatches):
        if h:
            b.set_hatch(h)
    for xi, v, tk in zip(x, vals_a, toks_a):
        ax.text(xi, v + 2.5, f"{v:.1f}%\n({tk:.0f}t)", ha="center", va="bottom", fontsize=7.6, color="#111827")
    ax.set_ylim(0, 122)
    ax.set_ylabel("Packets passing all checks (%)")
    ax.set_title("A. Synthetic Bitemporal Correctness\n(INT-SYN-01 @ 256 budget, n=64)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=8.2)
    ax.grid(axis="y", linestyle=":", alpha=0.55)
    ax.spines[["top", "right"]].set_visible(False)

    # Panel B: INT-SYN-01 Detached Rule Rate @256 (lower is better)
    ax = axes[1]
    vals_b = [s[1]["detached"] * 100.0 for s in systems]
    bars_b = ax.bar(x, vals_b, width=0.66, color=colors, edgecolor="#1F2937", linewidth=0.6)
    for b, h in zip(bars_b, hatches):
        if h:
            b.set_hatch(h)
    for xi, v in zip(x, vals_b):
        ax.text(xi, v + 2.2, f"{v:.1f}%", ha="center", va="bottom", fontsize=8.0, color="#111827")
    ax.set_ylim(0, 118)
    ax.set_ylabel("Instructions missing safety condition (%)")
    ax.set_title("B. Detached Governing Condition Rate\n(Lower is safer; INT-SYN-01 @ 256, n=64)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=28, ha="right", fontsize=8.2)
    ax.grid(axis="y", linestyle=":", alpha=0.55)
    ax.spines[["top", "right"]].set_visible(False)

    # Panel C: HA-02 Healthcare Analogues @ 512 tokens across key task subsets
    # Compute exact subset rates from trial rows
    def ha_rate(payload: dict, method: str, budget: int, ref: str, task: str) -> float:
        sub = [
            t
            for t in payload["trials"]
            if t["method"] == method and t["budget"] == budget and t["reference"] == ref and t["task"] == task
        ]
        return 100.0 * sum(1 for t in sub if t["all_required"]) / len(sub)

    task_specs = [
        ("MedMemory\nTemporal Loc.\n(n=8)", "MedMemoryBench", "temporal localization"),
        ("LongMed\nCross-Visit Inst.\n(n=8)", "LongMedBench", "cross-visit documented instruction"),
        ("LongMed\nInst. + Obs.\n(n=8)", "LongMedBench", "cross-visit instruction and visit observation"),
        ("ESL\nExplain Pair\n(n=8)", "ESL-Bench", "explanation input pair"),
    ]
    ha_methods = [
        ("Care Ledger (governed)", ha_cl, "governed", "#1B365D", ""),
        ("carememory v1 (eRST)", ha_cm, "eRST", "#0F766E", ""),
        ("eRST No-Closure", ha_cm, "eRST_no_closure", "#DC2626", ".."),
        ("MiniLM Vector (k=12)", ha_cl, "vector", "#7C3AED", "//"),
    ]
    ax = axes[2]
    tx = np.arange(len(task_specs)) * 1.15
    bw = 0.21
    offsets = np.linspace(-1.5 * bw, 1.5 * bw, len(ha_methods))
    for off, (m_label, src, m_key, col, pat) in zip(offsets, ha_methods):
        ys = [ha_rate(src, m_key, 512, ref, task) for _, ref, task in task_specs]
        bs = ax.bar(tx + off, ys, width=bw, label=m_label, color=col, edgecolor="#1F2937", linewidth=0.55)
        if pat:
            for b in bs:
                b.set_hatch(pat)
        for xi, yv in zip(tx + off, ys):
            ax.text(xi, yv + 2.0, f"{yv:.0f}%", ha="center", va="bottom", fontsize=6.7, color="#111827")

    ax.set_ylim(0, 118)
    ax.set_xlim(-0.62, tx[-1] + 0.62)
    ax.set_ylabel("Complete required-evidence rate (%)")
    ax.set_title("C. Authored Health Analogues by Task Type\n(HA-02 @ 512 budget, 8 seeds per task)", pad=8)
    ax.set_xticks(tx)
    ax.set_xticklabels([t[0] for t in task_specs], fontsize=8.3)
    ax.grid(axis="y", linestyle=":", alpha=0.55)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.15), ncol=2, frameon=True, fontsize=8.0)

    fig.suptitle(
        "Dependency Closure Eliminates Rule Detachment — But carememory v1 Broke Pre-Revision Assembly",
        fontsize=12.5,
        fontweight="bold",
        y=0.96,
        color="#0F172A",
    )
    out = ASSETS_DIR / "fig1_governance_and_health_analogues.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)


def make_fig2() -> None:
    """Three-panel context-budget line sweeps across LongMemEval-S, LoCoMo, and MemoryAgentBench."""
    cl_pub = load_json("careledger/evidence/public-memory/analysis/comparative_summary.json")
    cm_pub = load_json("carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json")

    budgets = [256, 512, 1024, 2048]
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 4.9), sharex=True)
    fig.subplots_adjust(wspace=0.23, top=0.77, bottom=0.14, left=0.055, right=0.98)

    series_defs = [
        ("carememory v1 (eRST)", cm_pub, "carememory", "#0F766E", "D", "-", 2.3),
        ("Care Ledger (governed)", cl_pub, "governed", "#1B365D", "o", "-", 2.2),
        ("BM25 (k=12)", cl_pub, "bm25", "#D97706", "s", "--", 1.8),
        ("MiniLM Vector (k=12)", cl_pub, "vector", "#7C3AED", "^", "-.", 1.8),
    ]

    # Panel A: LongMemEval-S Answerable
    ax = axes[0]
    for label, src, mkey, col, mk, ls, lw in series_defs:
        ys = [src["PB-LME-02"][f"{mkey}@{b}"]["answerable"]["rate"] * 100.0 for b in budgets]
        ax.plot(budgets, ys, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.0)
    ax.annotate("+14.3 pp\n@512", xy=(512, 81.7), xytext=(590, 88.5), fontsize=8.0, fontweight="bold", color="#0F766E",
                arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0))
    ax.annotate("+12.8 pp\n@2048", xy=(2048, 95.32), xytext=(1540, 96.5), fontsize=8.0, fontweight="bold", color="#0F766E",
                arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0))
    ax.text(290, 40.5, "_abs unanswerable:\n0/30 empty packets\nacross all 4 methods", fontsize=7.8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEF2F2", edgecolor="#FCA5A5"))
    ax.set_title("A. LongMemEval-S Answerable (PB-LME-02)\nUnit: All Gold Sessions Contained (n=470)")
    ax.set_ylabel("Containment success rate (%)")
    ax.set_ylim(35, 102)

    # Panel B: LoCoMo Cat 1-4
    ax = axes[1]
    for label, src, mkey, col, mk, ls, lw in series_defs:
        ys = [src["PB-LCM-02"][f"{mkey}@{b}"]["overall"]["rate"] * 100.0 for b in budgets]
        ax.plot(budgets, ys, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.0)
    ax.annotate("-8.1 pp\n@256", xy=(256, 23.94), xytext=(390, 20.5), fontsize=8.0, fontweight="bold", color="#0F766E",
                arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0))
    ax.annotate("k=12 cap\nplateau", xy=(2048, 45.14), xytext=(1450, 41.0), fontsize=7.8, color="#B45309",
                arrowprops=dict(arrowstyle="->", color="#D97706", lw=1.0))
    ax.text(1060, 20.5, "Cat 5 adversarial:\n0/446 empty packets\nacross all 4 methods", fontsize=7.8,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#FEF2F2", edgecolor="#FCA5A5"))
    ax.set_title("B. LoCoMo Cat 1–4 (PB-LCM-02)\nUnit: All Gold Turns Contained (n=1,533)")
    ax.set_ylim(18, 62)

    # Panel C: MAB ruler_qa2_421K
    ax = axes[2]
    for label, src, mkey, col, mk, ls, lw in series_defs:
        ys = [src["PB-MAB-03"][f"{mkey}@{b}"]["overall"]["rate"] * 100.0 for b in budgets]
        ax.plot(budgets, ys, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.0)
    ax.annotate("+8.0 pp\n@2048\n(90.9% non-binary)", xy=(2048, 81.0), xytext=(1180, 84.5),
                fontsize=7.8, fontweight="bold", color="#0F766E",
                arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0))
    ax.text(280, 74.5, "12 binary yes/no items\nscore 0–3/12 via string match;\nlatency 289–308 ms/Q in carememory",
            fontsize=7.6, bbox=dict(boxstyle="round,pad=0.3", facecolor="#F8FAFC", edgecolor="#CBD5E1"))
    ax.set_title("C. MemoryAgentBench qa2 (PB-MAB-03)\nUnit: Answer String in 3,307 Docs (n=100)")
    ax.set_ylim(35, 92)

    for ax in axes:
        ax.set_xticks(budgets)
        ax.set_xticklabels([str(b) for b in budgets])
        ax.set_xlabel("Configured token budget")
        ax.grid(True, linestyle=":", alpha=0.55)
        ax.spines[["top", "right"]].set_visible(False)

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.90), ncol=4, frameon=True, fontsize=9.2)
    fig.suptitle(
        "Hybrid Retrieval (carememory v1) Wins Multi-Session & Multi-Hop — But Trails on Tight-Budget LoCoMo",
        fontsize=12.3,
        fontweight="bold",
        y=0.97,
        color="#0F172A",
    )
    out = ASSETS_DIR / "fig2_public_budget_sweep.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)


def make_lead_fig() -> None:
    """Single 2-panel lead figure for root README: LongMemEval-S public retrieval + INT-SYN-01 historical correctness."""
    cl_pub = load_json("careledger/evidence/public-memory/analysis/comparative_summary.json")
    cm_pub = load_json("carememory/results/original_bench_parity/public-memory/analysis/comparative_summary.json")
    cl_sql = index_by_method_budget(load_json("careledger/evidence/temporal/results.json")["results"])
    cl_vec = index_by_method_budget(load_json("careledger/evidence/vector/results.json")["results"])
    cm_syn = index_by_method_budget(
        load_json("carememory/results/original_bench_parity/results.json")["results"]
    )

    budgets = [256, 512, 1024, 2048]
    fig, (ax_pub, ax_int) = plt.subplots(1, 2, figsize=(14.6, 5.3), gridspec_kw={"width_ratios": [1.0, 1.15]})
    fig.subplots_adjust(wspace=0.23, top=0.80, bottom=0.22, left=0.055, right=0.98)

    # Panel A: LongMemEval-S Answerable (PB-LME-02)
    pub_series = [
        ("CareMemory (eRST Hybrid RRF)", cm_pub, "carememory", "#0F766E", "D", "-", 2.4),
        ("Care Ledger (governed BM25)", cl_pub, "governed", "#1B365D", "o", "-", 2.2),
        ("BM25 (k=12)", cl_pub, "bm25", "#D97706", "s", "--", 1.8),
        ("MiniLM Vector (k=12)", cl_pub, "vector", "#7C3AED", "^", "-.", 1.8),
    ]
    for label, src, mkey, col, mk, ls, lw in pub_series:
        ys = [src["PB-LME-02"][f"{mkey}@{b}"]["answerable"]["rate"] * 100.0 for b in budgets]
        ax_pub.plot(budgets, ys, label=label, color=col, marker=mk, linestyle=ls, linewidth=lw, markersize=6.2)

    ax_pub.annotate(
        "+14.3 pp @ 512\n(384 vs 317 / 470)",
        xy=(512, 81.70),
        xytext=(310, 94.0),
        fontsize=8.0,
        fontweight="bold",
        color="#0F766E",
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.1),
    )
    ax_pub.annotate(
        "448/470 (95.3%) vs 388/470 (82.6%)\n+12.8 pp @ 2048",
        xy=(2048, 95.32),
        xytext=(1050, 99.5),
        fontsize=8.0,
        fontweight="bold",
        color="#0F766E",
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.1),
    )
    ax_pub.text(
        330,
        36.8,
        "Unanswerable _abs (n=30):\n0/30 empty packets across all 4",
        fontsize=7.8,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#FEF2F2", edgecolor="#FCA5A5"),
    )
    ax_pub.set_title("A. Public Evidence Retrieval: LongMemEval-S (n = 470)\nUnit: All Gold Sessions Contained")
    ax_pub.set_ylabel("Sessions retrieved cleanly (%)")
    ax_pub.set_xlabel("Nominal token cap")
    ax_pub.set_xticks(budgets)
    ax_pub.set_xticklabels([str(b) for b in budgets])
    ax_pub.set_ylim(34, 109)
    ax_pub.grid(True, linestyle=":", alpha=0.55)
    ax_pub.spines[["top", "right"]].set_visible(False)
    ax_pub.legend(loc="lower right", frameon=True, fontsize=7.9)

    # Panel B: Internal Historical Correctness @ 256 (INT-SYN-01)
    systems = [
        ("Care Ledger\n(governed)", cl_vec[("governed", 256)], "#1B365D", ""),
        ("Temporal SQL\ncontrol", cl_sql[("temporal_join", 256)], "#4B5563", "//"),
        ("CareMemory\n(eRST)", cm_syn[("eRST", 256)], "#0F766E", ""),
        ("BM25\n(k=12)", cl_vec[("bm25", 256)], "#D97706", ""),
        ("MiniLM\n(k=12)", cl_vec[("vector", 256)], "#7C3AED", ""),
        ("eRST\nNo-Closure", cm_syn[("eRST_no_closure", 256)], "#DC2626", ".."),
        ("Care Ledger\nNo-Closure", cl_vec[("ablation", 256)], "#991B1B", "xx"),
    ]
    x = np.arange(len(systems))
    vals = [s[1]["correct"] * 100.0 for s in systems]
    counts = [round(s[1]["correct"] * 64) for s in systems]
    dets = [s[1]["detached"] * 100.0 for s in systems]
    toks = [s[1]["tokens"] for s in systems]
    bars = ax_int.bar(x, vals, width=0.64, color=[s[2] for s in systems], edgecolor="#1F2937", linewidth=0.65)
    for b, (_, _, _, pat) in zip(bars, systems):
        if pat:
            b.set_hatch(pat)

    for xi, v, cnt, det, tk in zip(x, vals, counts, dets, toks):
        lbl = f"{cnt}/64\n({v:.1f}%)\n{tk:.0f}t"
        if det > 0:
            lbl += f"\n{det:.0f}% det"
        ax_int.text(xi, v + 2.2, lbl, ha="center", va="bottom", fontsize=7.2, color="#111827")

    ax_int.annotate(
        "Why CareMemory hits 32/64:\n"
        "• before + late packets: 0/32\n"
        "• current + corrected: 32/32\n"
        "• direct believed_at(): 100%\n"
        "  (24m campaign: 84/84 vs 12/84)",
        xy=(2, 50.0),
        xytext=(3.2, 69.0),
        fontsize=7.9,
        color="#0F172A",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#F0FDFA", edgecolor="#0F766E"),
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.1),
    )

    ax_int.set_title("B. Internal Structured History: INT-SYN-01 @ 256 cap (n = 64)\nUnit: Exact Revision + Guard Attachment")
    ax_int.set_ylabel("Packets passing all checks (%)")
    ax_int.set_ylim(0, 128)
    ax_int.set_xticks(x)
    ax_int.set_xticklabels([s[0] for s in systems], rotation=24, ha="right", fontsize=8.2)
    ax_int.grid(axis="y", linestyle=":", alpha=0.55)
    ax_int.spines[["top", "right"]].set_visible(False)

    fig.suptitle(
        "CareMemory Wins Multi-Session Retrieval — While Care Ledger Preserves Pre-Revision History",
        fontsize=12.4,
        fontweight="bold",
        y=0.95,
        color="#0F172A",
    )
    out = ASSETS_DIR / "fig_lead_evidence.png"
    fig.savefig(out, dpi=220)
    plt.close(fig)


if __name__ == "__main__":
    setup_style()
    make_lead_fig()
    make_fig1()
    make_fig2()
    print("Generated README figures in", ASSETS_DIR)
