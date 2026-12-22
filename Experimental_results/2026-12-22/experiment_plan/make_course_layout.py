#!/usr/bin/env python3
"""Draw the L-course layout figure for the experiment plan (top view).

Run from this directory:
  python3 make_course_layout.py
Outputs course_layout.png (1200 dpi-independent, 300 dpi).
All dimensions are the current design values (2026-12-22) and are provisional
until the walls are installed and measured.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

plt.rcParams["font.family"] = "Noto Sans CJK JP"
plt.rcParams["axes.unicode_minus"] = False

LANE_W = 1.0
LEG = 2.0
HALF = LANE_W / 2.0
CONE_OFFSET = 0.18
CONE_DIST = 1.5
END_MARGIN = 0.5  # lane extends 0.5 m beyond the leg-2 end (stop line)
X_MAX = LEG + HALF
Y_MIN = -LEG - END_MARGIN

fig, ax = plt.subplots(figsize=(10.5, 8.2))

# Lane surface: union of leg 1 and leg 2 rectangles.
ax.add_patch(Rectangle((0, -HALF), X_MAX, LANE_W, facecolor="#e8f1fa",
                       edgecolor="none", zorder=0))
ax.add_patch(Rectangle((LEG - HALF, Y_MIN), LANE_W, LEG + HALF,
                       facecolor="#e8f1fa", edgecolor="none", zorder=0))

# Walls (70-80 cm high partitions, non-yellow/orange).
wall = dict(color="#444444", lw=6, solid_capstyle="butt", zorder=5)
ax.plot([0, X_MAX, X_MAX], [HALF, HALF, Y_MIN], **wall)
ax.plot([0, LEG - HALF, LEG - HALF, X_MAX], [-HALF, -HALF, Y_MIN, Y_MIN], **wall)

# Centerline (analysis reference).
ax.plot([0, LEG, LEG], [0, 0, -LEG], color="#1f77b4", lw=1.6, ls=(0, (5, 4)),
        zorder=2)

# Travel direction arrows.
arrow = dict(arrowstyle="-|>", mutation_scale=18, color="#1f77b4", lw=1.8,
             zorder=3)
ax.add_patch(FancyArrowPatch((0.35, 0), (1.15, 0), **arrow))
ax.add_patch(FancyArrowPatch((1.72, 0.02), (2.02, -0.55),
                             connectionstyle="arc3,rad=-0.35", **arrow))
ax.add_patch(FancyArrowPatch((2, -0.75), (2, -1.55), **arrow))

# Start robot (drawn to approximate scale: 0.354 m square).
robot = Rectangle((0.06, -0.16), 0.24, 0.32, facecolor="white",
                  edgecolor="black", lw=1.4, zorder=8)
ax.add_patch(robot)
ax.annotate("スタート\n（ロボット）\nレーン中心・正対", xy=(0.16, -0.16),
            xytext=(-0.62, -1.15), fontsize=10, ha="left",
            arrowprops=dict(arrowstyle="->", lw=1.0, color="black"))

# Stop line at the end of leg 2 (2.0 m from the corner center).
ax.plot([LEG - HALF, LEG + HALF], [-LEG, -LEG], color="#2ca02c", lw=2.2,
        ls="--", zorder=6)
ax.text(LEG, Y_MIN - 0.13, "停止位置（区画2終端）", fontsize=10,
        va="top", ha="center", color="#1b7a1b")

# Cones: yellow right on leg 1, red left on leg 2.
yellow = (CONE_DIST, -CONE_OFFSET)
red = (LEG + CONE_OFFSET, -CONE_DIST)
ax.plot(*yellow, marker="^", markersize=15, color="#f2c200", markeredgecolor="black",
        zorder=9)
ax.plot(*red, marker="^", markersize=15, color="#d62728", markeredgecolor="black",
        zorder=9)
ax.annotate("黄色コーン（区画1）\n中心から右 0.18 m\nスタートから約 1.5 m",
            xy=(yellow[0] + 0.02, yellow[1] + 0.10), xytext=(1.35, 1.16),
            fontsize=10, ha="center", va="bottom",
            arrowprops=dict(arrowstyle="->", lw=1.0, color="black"))
ax.annotate("赤コーン（区画2）\n中心から左 0.18 m\nコーナーから約 1.5 m",
            xy=(red[0] - 0.02, red[1] + 0.08), xytext=(3.30, -0.55),
            fontsize=10, ha="left", va="center",
            arrowprops=dict(arrowstyle="->", lw=1.0, color="black"))

# Dimensions.
dim = dict(arrowstyle="<->", color="#333333", lw=1.2)
ax.add_patch(FancyArrowPatch((0, 0.80), (LEG, 0.80), **dim))
ax.text(0.05, 0.87, "区画1：直線 2.0 m", fontsize=10, ha="left", va="bottom")
ax.add_patch(FancyArrowPatch((2.95, 0), (2.95, -LEG), **dim))
ax.text(3.03, -LEG / 2, "区画2：直線 2.0 m", fontsize=10, rotation=90,
        ha="left", va="center")
ax.add_patch(FancyArrowPatch((-0.35, -HALF), (-0.35, HALF), **dim))
ax.text(-0.44, 0, "レーン幅\n1.0 m\n（内側〜内側）", fontsize=10, ha="right",
        va="center")

# 90-degree right turn label.
ax.annotate("90°右折", xy=(LEG - 0.20, -0.20), xytext=(1.05, -0.62),
            fontsize=10, ha="center",
            arrowprops=dict(arrowstyle="->", lw=1.0, color="black"))

# Wall label.
ax.annotate("仕切り（壁）\n高さ 70〜80 cm\n黄・橙以外", xy=(2.42, 0.5),
            xytext=(2.72, 0.72), fontsize=10, ha="left", va="bottom",
            arrowprops=dict(arrowstyle="->", lw=1.0, color="black"))

# View limits / styling.
ax.set_xlim(-1.02, 4.35)
ax.set_ylim(-3.05, 1.80)
ax.set_aspect("equal")
ax.axis("off")
ax.set_title("L字コース概要（上面図・寸法は暫定）", fontsize=14, pad=10)
fig.tight_layout()
fig.savefig("course_layout.png", dpi=300, bbox_inches="tight", facecolor="white")
print("wrote course_layout.png")
