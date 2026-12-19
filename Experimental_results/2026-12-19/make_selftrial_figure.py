#!/usr/bin/env python3
"""Figure: self-pilot 2026-12-19 per-trial dYaw and steer-away latency.

Reads ``selftrial_trials_20261219.csv`` (output of summarize_selftrial.py)
and writes ``report_assets/selftrial_dyaw_20261219.png``.  Only the
same-geometry runs with a replayed confirmation are plotted (N r04, B r05,
B r06; cone 0.15-0.18 m right of the line).
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import csv  # noqa: E402

ROOT = Path(__file__).resolve().parent
CSV = ROOT / "selftrial_trials_20261219.csv"
OUT = ROOT / "report_assets" / "selftrial_dyaw_20261219.png"
KEEP = {"r04", "r05", "r06"}


def main():
    rows = []
    with open(CSV) as fh:
        for r in csv.DictReader(fh):
            if r["run"] in KEEP and int(r["confirmed_replay"]) > 0:
                rows.append(r)
    labels = [f"{'N' if r['run']=='r04' else 'B'} {r['run']} t{r['trial']}" for r in rows]
    colors = ["#7f7f7f" if r["run"] == "r04" else "#1f77b4" for r in rows]
    d1 = [float(r["dyaw_1_0"]) for r in rows]
    d2 = [float(r["dyaw_2_0"]) for r in rows]
    lat = [float(r["steer_latency_s"]) if r["steer_latency_s"] else 0.0 for r in rows]
    x = range(len(rows))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5), sharey=True)
    ax1.bar([i - 0.2 for i in x], d1, width=0.4, color=colors, alpha=0.65,
            label="dYaw 1.0 s")
    ax1.bar([i + 0.2 for i in x], d2, width=0.4, color=colors, alpha=1.0,
            label="dYaw 2.0 s")
    ax1.axhline(0, color="black", linewidth=0.8)
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(labels, rotation=70, ha="right", fontsize=8)
    ax1.set_ylabel("yaw-rate change after first confirmed warning (rad/s)")
    ax1.set_title("dYaw (positive = steer away from right cone)")
    ax1.legend(fontsize=8)

    ax2.bar(list(x), lat, color=colors, alpha=0.9)
    ax2.set_xticks(list(x))
    ax2.set_xticklabels(labels, rotation=70, ha="right", fontsize=8)
    ax2.set_title("steer-away latency (s)")
    ax2.set_ylabel("seconds after first confirmed warning")

    from matplotlib.patches import Patch
    fig.legend(handles=[Patch(facecolor="#7f7f7f", label="N (no FFB, r04)"),
                        Patch(facecolor="#1f77b4", label="B (FFB, r05 old gate / r06 new gate)")],
               loc="lower center", ncol=2, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, dpi=140)
    print("wrote", OUT, len(rows), "trials")


if __name__ == "__main__":
    main()
