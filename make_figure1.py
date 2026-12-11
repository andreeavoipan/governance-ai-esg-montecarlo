"""Figure 1: conceptual structural pathway diagram (no simulated data).

Run:  python make_figure1.py   -> results/figures/figure1_pathway_diagram.png
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon, FancyArrowPatch

OUT = Path(__file__).resolve().parent / "results" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.size": 9, "savefig.bbox": "tight"})
POS, NEG, FB = "#1f2937", "#a11d1d", "#8a8f98"

fig, ax = plt.subplots(figsize=(7.2, 5.6))
ax.set_xlim(-4, 104); ax.set_ylim(-3, 100); ax.axis("off")
H, L, R = 9, 17, 83
nodes = {"AI": (L, 86, "AI adoption (A)", 34), "GOV": (R, 86, "Governance strength (G)", 34),
         "INNOV": (L, 46, "Innovation performance", 34), "RISK": (50, 46, "Risk exposure", 20),
         "ESG": (R, 46, "ESG performance", 34), "PERF": (50, 10, "Firm performance", 28)}
for k, (x, y, lab, w) in nodes.items():
    col = NEG if k == "RISK" else POS
    ax.add_patch(FancyBboxPatch((x - w / 2, y - H / 2), w, H, boxstyle="round,pad=0.3,rounding_size=1.2",
                                fc="white", ec=col, lw=1.2, zorder=3))
    ax.text(x, y, lab, ha="center", va="center", fontsize=9, fontweight="bold", color=col, zorder=4)
ax.text(L, 92.5, "input; VSM System 4 (conceptual)", ha="center", va="bottom", fontsize=7, style="italic", color=FB)
ax.text(R, 92.5, "input; VSM System 3 (conceptual)", ha="center", va="bottom", fontsize=7, style="italic", color=FB)
dx, dy, cx, cy = 7, 5.5, 50, 72
ax.add_patch(Polygon([(cx, cy + dy), (cx + dx, cy), (cx, cy - dy), (cx - dx, cy)], closed=True,
                     fc="white", ec=POS, lw=1.2, zorder=3))
ax.text(cx, cy, "A × G", ha="center", va="center", fontsize=8, fontweight="bold", zorder=4)


def arrow(p0, p1, color=POS, ls="-", lw=1.2, label=None, t=0.5, rad=0.0):
    ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=10, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}", zorder=2, shrinkA=0, shrinkB=0))
    if label:
        x, y = p0[0] + (p1[0] - p0[0]) * t, p0[1] + (p1[1] - p0[1]) * t
        ax.text(x, y, label, ha="center", va="center", fontsize=8, fontweight="bold", color=color, zorder=5,
                bbox=dict(fc="white", ec="none", pad=0.8))


arrow((34.3, 84), (43.5, 73.5)); arrow((65.7, 84), (56.5, 73.5))
arrow((7, 81.3), (7, 50.7), label="P1")                         # AI -> innovation
arrow((17, 81.3), (46, 50.7), label="P2", t=0.3)                # AI -> risk
arrow((83, 81.3), (54, 50.7), color=NEG, label="P3", t=0.3)     # governance -| risk
arrow((93, 81.3), (93, 50.7), label="P4")                       # governance -> ESG
arrow((45.5, 68.5), (24, 50.7), label="P7", t=0.72)             # A x G -> innovation
arrow((74, 81.3), (28, 50.7), ls="--", lw=1.0, label="P8", t=0.62)   # governance -> innovation (secondary)
arrow((26, 81.3), (72, 50.7), ls="--", lw=1.0, label="P10", t=0.62)  # AI -> ESG (secondary)
arrow((60.3, 46), (65.7, 46), color=NEG)                        # risk -| ESG
ax.text(63, 50.6, "P11", ha="center", va="center", fontsize=8, fontweight="bold", color=NEG, zorder=5,
        bbox=dict(fc="white", ec="none", pad=0.8))
arrow((22, 41.3), (40, 14.7), label="P9")                       # innovation -> performance
arrow((50, 41.3), (50, 14.7), color=NEG, label="P6")            # risk -| performance
arrow((78, 41.3), (60, 14.7), label="P5")                       # ESG -> performance
arrow((36, 8), (-0.3, 82), color=FB, ls=":", rad=-0.42, lw=1.0)  # conceptual feedback, not simulated
arrow((64, 8), (100.3, 82), color=FB, ls=":", rad=0.42, lw=1.0)
ax.text(6, 8, "R2, B1\nconceptual\nfeedback", ha="center", va="center", fontsize=7, color=FB, style="italic")
ax.text(94, 8, "R1\nconceptual\nfeedback", ha="center", va="center", fontsize=7, color=FB, style="italic")
ax.text(50, 40.3, "ρ = deterministic risk floor", ha="center", va="top", fontsize=7, color=NEG, style="italic")
for i, (col, ls, t_) in enumerate([(POS, "-", "positive link"), (NEG, "-", "negative link"),
                                   (POS, "--", "secondary path"), (FB, ":", "conceptual feedback, not simulated")]):
    x0 = 2 + i * 24
    ax.plot([x0, x0 + 5], [-1.5, -1.5], color=col, ls=ls, lw=1.2, clip_on=False)
    ax.text(x0 + 6.5, -1.5, t_, va="center", fontsize=7, color="#333333" if col == POS else col)
fig.savefig(OUT / "figure1_pathway_diagram.png", dpi=400)
print("saved", OUT / "figure1_pathway_diagram.png")
