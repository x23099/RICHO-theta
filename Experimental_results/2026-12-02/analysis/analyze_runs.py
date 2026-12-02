#!/usr/bin/env python3
"""Summarize the 2026-12-02 G923 bench runs (r05-r08).

Reads the raw ffb_status logs and the runner archives in ~/Downloads, then
writes summary.csv and two figures. The raw logs/archives are not committed;
this script is the reproducible entry point.
"""
import argparse
import collections
import csv
import json
import re
import statistics
import tarfile
import tempfile
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

RUNS = [
    dict(run="r05", magnitude=0.15, autocenter=0,
         status="ffb_status_20261202_r05.log",
         archive="ffb_B_constdir_r05_20261202_182345_887.tar.xz"),
    dict(run="r06", magnitude=0.20, autocenter=0,
         status="ffb_status_20261202_r06.log",
         archive="ffb_B_constdir_r06_20261202_183657_494.tar.xz"),
    dict(run="r07", magnitude=0.25, autocenter=0,
         status="ffb_status_20261202_r07.log",
         archive="ffb_B_constdir_r07_20261202_183848_941.tar.xz"),
    dict(run="r08", magnitude=0.25, autocenter=15,
         status="ffb_status_20261202_r08.log",
         archive="ffb_B_constdir_r08_20261202_185430_920.tar.xz"),
]


def parse_status(path):
    text = Path(path).read_text(errors="replace")
    rows = []
    for block in re.split(r"\n---\n", text):
        def get(key):
            match = re.search(rf"^\s*{key}:\s*(.*)$", block, re.M)
            return match.group(1).strip() if match else None

        sec, nsec = get("sec"), get("nanosec")
        if sec is None or not sec.lstrip("-").isdigit():
            continue
        try:
            stamp = int(sec) + int(nsec or 0) / 1e9
        except ValueError:
            continue

        def number(key):
            value = get(key)
            try:
                return float(value)
            except (TypeError, ValueError):
                return None

        rows.append(dict(
            stamp=stamp,
            active=get("output_active") == "true",
            requested=number("requested_magnitude"),
            applied=number("applied_magnitude"),
            pattern=get("pattern"),
            direction=get("direction"),
            reason=get("reason") or "",
            fault=get("fault") == "true",
        ))
    return rows


def read_detections(archive_path):
    with tempfile.TemporaryDirectory() as tmp:
        with tarfile.open(archive_path) as bundle:
            member = next(
                (m for m in bundle.getmembers()
                 if m.name.endswith("/detections.csv")),
                None,
            )
            if member is None:
                raise SystemExit(f"detections.csv not found in {archive_path}")
            bundle.extract(member, tmp)
            path = Path(tmp) / member.name
            with path.open(newline="") as handle:
                return list(csv.DictReader(handle))


def median(rows, key):
    values = []
    for row in rows:
        try:
            value = float(row.get(key, ""))
        except (TypeError, ValueError):
            continue
        if value == value:
            values.append(value)
    return round(statistics.median(values), 4) if values else None


def segments(rows):
    result, current = [], None
    for row in rows:
        if row["active"] and current is None:
            current = [row, row]
        elif row["active"]:
            current[1] = row
        elif current is not None:
            result.append(current)
            current = None
    if current is not None:
        result.append(current)
    return result


def summarize(run, downloads):
    status = parse_status(downloads / run["status"])
    detections = read_detections(downloads / run["archive"])
    active = [row for row in status if row["active"]]
    risk = collections.Counter(row["collision_risk_level"] for row in detections)
    corridor = collections.Counter(row.get("path_in_collision_corridor") for row in detections)
    segs = segments(status)
    return dict(
        run=run["run"],
        magnitude=run["magnitude"],
        autocenter=run["autocenter"],
        applied=sorted({round(row["applied"], 4) for row in active if row["applied"] is not None}),
        pattern=sorted({row["pattern"] for row in active}),
        direction=sorted({row["direction"] for row in active}),
        active_status=len(active),
        active_detections=sum(1 for row in detections if row.get("collision_ffb_active") == "1"),
        fault=sum(1 for row in status if row["fault"]),
        risk_clear=risk.get("CLEAR", 0),
        risk_warning=risk.get("WARNING", 0),
        risk_critical=risk.get("CRITICAL", 0),
        risk_warning_hold=risk.get("WARNING_HOLD", 0),
        corridor_in=corridor.get("1", 0),
        corridor_out=corridor.get("0", 0),
        box_x_median=median(detections, "x_m"),
        box_z_median=median(detections, "z_m"),
        distance_median=median(detections, "distance_m"),
        speed_median=median(detections, "odom_linear_mps"),
        segment_count=len(segs),
        segment_max_s=round(max((end["stamp"] - start["stamp"] for start, end in segs), default=0.0), 2),
    ), status


def plot_timeline(status, out_path):
    if not status:
        return
    origin = status[0]["stamp"]
    times = [row["stamp"] - origin for row in status]
    applied = [row["applied"] or 0.0 for row in status]
    fig, ax = plt.subplots(figsize=(11, 3.6))
    ax.step(times, applied, where="post", color="#1f4e79", linewidth=1.2)
    for row, time in zip(status, times):
        if "critical" in row["reason"]:
            ax.axvspan(time, time + 0.02, color="#f4b6b6", alpha=0.35, linewidth=0)
        elif "warning" in row["reason"]:
            ax.axvspan(time, time + 0.02, color="#ffe2a8", alpha=0.35, linewidth=0)
    ax.set_ylim(0, 0.3)
    ax.set_xlabel("time from log start [s]")
    ax.set_ylabel("applied magnitude")
    ax.set_title("r08: applied constant force (0.25, autocenter 15); red=critical, orange=warning")
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_active_by_risk(summaries, out_path):
    labels = [row["run"] for row in summaries]
    warning = [row["risk_warning"] for row in summaries]
    critical = [row["risk_critical"] for row in summaries]
    hold = [row["risk_warning_hold"] for row in summaries]
    x = range(len(labels))
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.bar(x, warning, label="WARNING", color="#f0b44c")
    ax.bar(x, critical, bottom=warning, label="CRITICAL", color="#d9534f")
    ax.bar(x, hold, bottom=[w + c for w, c in zip(warning, critical)],
           label="WARNING_HOLD", color="#9b8ad1")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.set_ylabel("frames")
    ax.set_title("Detection frames by risk level")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--downloads", type=Path, default=Path.home() / "Downloads")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    summaries, statuses = [], {}
    for run in RUNS:
        summary, status = summarize(run, args.downloads)
        summaries.append(summary)
        statuses[run["run"]] = status

    fields = list(summaries[0].keys())
    with (args.output / "summary.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in summaries:
            writer.writerow(row)

    plot_timeline(statuses["r08"], args.output / "timeline_r08.png")
    plot_active_by_risk(summaries, args.output / "active_by_risk.png")
    (args.output / "summary.json").write_text(
        json.dumps(summaries, indent=2, ensure_ascii=False) + "\n"
    )
    print(json.dumps(summaries, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
