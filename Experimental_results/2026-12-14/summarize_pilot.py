#!/usr/bin/env python3
"""Summarize the 2026-12-14 N/M/B pilot records.

Each record directory is a run_field_experiment output (the *-pilot01 dir
inside the tar).  Per-approach metrics come from detections.csv.  The
applied force is taken from the FFB status log when one is given; the CSV
only holds the publisher *intent*, so the two are reported separately.

Usage:
  python3 summarize_pilot.py \
    --run N=DIR --run M=DIR --run B=DIR \
    --status M=ffb_status_m.log --status B=ffb_status_b.log \
    --csv pilot_r01_trials.csv
"""
import argparse
import csv
import collections
import os
import re
import statistics

HOT = ("WARNING", "CRITICAL")


def _f(row, key):
    try:
        return float(row[key])
    except (KeyError, TypeError, ValueError):
        return None


def load_rows(directory):
    path = os.path.join(directory, "detections.csv")
    if not os.path.exists(path):
        raise SystemExit(f"missing {path}")
    out = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            out.append(dict(
                t=_f(r, "time_sec"), x=_f(r, "x_m"), z=_f(r, "z_m"),
                v=_f(r, "odom_linear_mps"), w=_f(r, "odom_angular_radps"),
                risk=r["collision_risk_level"],
                clr=_f(r, "path_clearance_m"), ttc=_f(r, "ttc_sec"),
                corridor=r["path_in_collision_corridor"],
                ffb=r["collision_ffb_active"],
                mag=_f(r, "collision_ffb_requested_magnitude"),
                pat=r["collision_ffb_pattern"],
                dr=r["collision_ffb_direction"],
            ))
    return out


def approaches(rows, split_gap=1.0):
    """Contiguous WARNING/CRITICAL runs, split on a gap over split_gap."""
    segs, cur, last = [], None, None
    for r in rows:
        if r["risk"] in HOT:
            if cur is None or r["t"] - last["t"] > split_gap:
                if cur:
                    segs.append(cur)
                cur = dict(t0=r["t"], t1=r["t"])
            cur["t1"] = r["t"]
            last = r
    if cur:
        segs.append(cur)
    return segs


def mean(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def trial_metrics(rows, seg, order):
    t0 = seg["t0"]
    hot = [r for r in rows if t0 <= r["t"] <= seg["t1"]]
    crit = next((r["t"] for r in hot if r["risk"] == "CRITICAL"), None)
    stop = next((r["t"] for r in rows
                 if r["t"] >= t0 and r["v"] is not None and abs(r["v"]) < 0.02), None)
    z0 = next((r["z"] for r in hot if r["z"] is not None), None)
    zs = next((r["z"] for r in rows
               if stop and abs(r["t"] - stop) < 0.05 and r["z"] is not None), None)
    x0 = next((r["x"] for r in hot if r["x"] is not None), None)
    ttc = min([r["ttc"] for r in hot if r["ttc"] is not None], default=None)

    pre = [r["w"] for r in rows if t0 - 0.5 <= r["t"] < t0]
    win = [r["w"] for r in rows if t0 <= r["t"] <= t0 + 0.5]
    w_pre, w_win = mean(pre), mean(win)
    # box right (x>0) -> turning right (w<0) is toward the box
    toward = -1.0 if (x0 or 0) > 0 else 1.0
    delta = None if (w_pre is None or w_win is None) else w_win - w_pre
    if delta is None:
        yaw = "n/a"
    elif delta * toward > 0.02:
        yaw = "toward"
    elif delta * toward < -0.02:
        yaw = "away"
    else:
        yaw = "neutral"

    dirs = sorted({r["dr"] for r in hot if r["ffb"] == "1"})
    return dict(
        trial=order,
        side="R" if (x0 or 0) > 0 else "L",
        t_warn=round(t0, 2),
        t_crit=None if crit is None else round(crit, 2),
        t_stop=None if stop is None else round(stop, 2),
        warn_to_stop_s=None if stop is None else round(stop - t0, 2),
        z_warn_m=None if z0 is None else round(z0, 2),
        z_stop_m=None if zs is None else round(zs, 2),
        x_warn_m=None if x0 is None else round(x0, 3),
        ttc_min_s=None if ttc is None else round(ttc, 2),
        alert_dur_s=round(seg["t1"] - t0, 2),
        yaw_pre_radps=None if w_pre is None else round(w_pre, 3),
        yaw_win_radps=None if w_win is None else round(w_win, 3),
        yaw_change_radps=None if delta is None else round(delta, 3),
        yaw_effect=yaw,
        ffb_intent_dir="/".join(dirs) if dirs else "0",
    )


def parse_status(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    rows = []
    for block in re.split(r"\n---\n", text):
        def g(key):
            m = re.search(rf"^\s*{key}:\s*(.*)$", block, re.M)
            return m.group(1).strip() if m else None
        sec, nsec = g("sec"), g("nanosec")
        if sec is None or not sec.lstrip("-").isdigit():
            continue
        try:
            t = int(sec) + int(nsec or 0) / 1e9
        except ValueError:
            continue
        def f(key):
            try:
                return float(g(key))
            except (TypeError, ValueError):
                return None
        rows.append(dict(t=t, active=g("output_active"), app=f("applied_magnitude"),
                         req=f("requested_magnitude"), pat=g("pattern"),
                         dr=g("direction"), reason=g("reason"),
                         fault=g("fault"), action=g("action")))
    return rows


def status_summary(rows):
    act = [r for r in rows if r["active"] == "true"]
    segs, cur = [], None
    for r in rows:
        if r["active"] == "true":
            if cur is None:
                cur = [r, r]
            else:
                cur[1] = r
        elif cur is not None:
            segs.append(cur)
            cur = None
    if cur:
        segs.append(cur)
    return dict(
        duration_s=round(rows[-1]["t"] - rows[0]["t"], 1) if rows else None,
        active_frames=len(act),
        applied=sorted({r["app"] for r in act if r["app"] is not None}),
        patterns=sorted({r["pat"] for r in act if r["pat"] is not None}),
        directions=sorted({r["dr"] for r in act if r["dr"] is not None}),
        reasons=dict(collections.Counter(r["reason"] for r in act).most_common(6)),
        faults=sum(1 for r in rows if r["fault"] == "true"),
        fault_reasons=dict(collections.Counter(
            r["reason"] for r in rows if r["fault"] == "true").most_common(4)),
        segments=[round(e["t"] - s["t"], 2) for s, e in segs],
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="append", default=[],
                    help="COND=record directory (repeatable)")
    ap.add_argument("--status", action="append", default=[],
                    help="COND=ffb status log (repeatable)")
    ap.add_argument("--csv", default=None)
    args = ap.parse_args()

    runs = dict(item.split("=", 1) for item in args.run)
    statuses = dict(item.split("=", 1) for item in args.status)

    all_rows = []
    for cond in ("N", "M", "B"):
        if cond not in runs:
            continue
        rows = load_rows(runs[cond])
        segs = approaches(rows)
        summary = dict(condition=cond, rows=len(rows),
                       duration_s=round(rows[-1]["t"] - rows[0]["t"], 1),
                       risk=dict(collections.Counter(r["risk"] for r in rows).most_common()),
                       ffb_intent_frames=sum(1 for r in rows if r["ffb"] == "1"),
                       out_of_corridor_while_on=sum(
                           1 for r in rows if r["ffb"] == "1" and r["corridor"] == "0"),
                       approaches=len(segs))
        if cond in statuses:
            srows = parse_status(statuses[cond])
            summary["status"] = status_summary(srows)
        print(f"\n=== {cond} ===")
        for key, value in summary.items():
            print(f"  {key}: {value}")
        for order, seg in enumerate(segs, 1):
            m = trial_metrics(rows, seg, order)
            m["condition"] = cond
            all_rows.append(m)
            print("   ", m)

    if args.csv and all_rows:
        fields = ["condition", "trial", "side", "t_warn", "t_crit", "t_stop",
                  "warn_to_stop_s", "z_warn_m", "z_stop_m", "x_warn_m",
                  "ttc_min_s", "alert_dur_s", "yaw_pre_radps", "yaw_win_radps",
                  "yaw_change_radps", "yaw_effect", "ffb_intent_dir"]
        with open(args.csv, "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=fields)
            writer.writeheader()
            for m in all_rows:
                writer.writerow(m)
        print(f"\nwrote {args.csv}")


if __name__ == "__main__":
    main()
