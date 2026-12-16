#!/usr/bin/env python3
"""Summarize cone-FFB /collision/ffb_status logs (bench and field).

The adapter logs one YAML block per command.  This script extracts the
applied state, contiguous active segments and faults, and writes two CSVs.

Usage:
  python3 summarize_cone_status.py \
    --log bench=ffb_status_20261216_cone.log \
    --log field=ffb_status_20261216_cone_field.log \
    --summary-csv cone_ffb_status_summary_20261216.csv \
    --segments-csv cone_ffb_segments_20261216.csv
"""
import argparse
import collections
import csv
import datetime
import re


def parse(path):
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
        rows.append(dict(t=t, active=g("output_active") == "true",
                         app=f("applied_magnitude"), req=f("requested_magnitude"),
                         pat=g("pattern"), dr=g("direction"),
                         reason=g("reason"), fault=g("fault") == "true"))
    return rows


def segments(rows):
    segs, cur = [], None
    for r in rows:
        if r["active"]:
            cur = [r, r] if cur is None else [cur[0], r]
        elif cur is not None:
            segs.append(cur)
            cur = None
    if cur:
        segs.append(cur)
    return segs


def hms(t):
    return datetime.datetime.fromtimestamp(t).strftime("%H:%M:%S.%f")[:-3]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="append", default=[],
                    help="NAME=path to a status log (repeatable)")
    ap.add_argument("--summary-csv")
    ap.add_argument("--segments-csv")
    args = ap.parse_args()

    logs = [item.split("=", 1) for item in args.log]
    summary_rows, segment_rows = [], []
    for name, path in logs:
        rows = parse(path)
        if not rows:
            print(f"{name}: no blocks in {path}")
            continue
        active = [r for r in rows if r["active"]]
        segs = segments(rows)
        longest = max((e["t"] - s["t"] for s, e in segs), default=0.0)
        summary_rows.append(dict(
            run=name, status_log=path.split("/")[-1], blocks=len(rows),
            start=hms(rows[0]["t"]), end=hms(rows[-1]["t"]),
            active_frames=len(active),
            applied_magnitudes=";".join(f"{v:.2f}" for v in sorted(
                {r["app"] for r in active if r["app"] is not None})),
            requested_magnitudes=";".join(f"{v:.2f}" for v in sorted(
                {r["req"] for r in active if r["req"] is not None})),
            directions=";".join(sorted({r["dr"] for r in active if r["dr"]})),
            reasons=";".join(f"{k}:{v}" for k, v in collections.Counter(
                r["reason"] for r in active).most_common()),
            fault_blocks=sum(1 for r in rows if r["fault"]),
            segment_count=len(segs),
            longest_segment_s=f"{longest:.2f}",
        ))
        for i, (s, e) in enumerate(segs):
            act = [r for r in rows if s["t"] <= r["t"] <= e["t"] and r["active"]]
            segment_rows.append(dict(
                run=name, segment=i, start=hms(s["t"]), end=hms(e["t"]),
                duration_s=f"{e['t'] - s['t']:.2f}",
                directions=";".join(sorted({r["dr"] for r in act if r["dr"]})),
                applied_magnitudes=";".join(f"{v:.2f}" for v in sorted(
                    {r["app"] for r in act if r["app"] is not None})),
                requested_magnitudes=";".join(f"{v:.2f}" for v in sorted(
                    {r["req"] for r in act if r["req"] is not None})),
                reasons=";".join(sorted({r["reason"] for r in act if r["reason"]})),
            ))
        print(f"=== {name} ({path}) ===")
        print(" ", summary_rows[-1])
        for row in segment_rows[-len(segs):] if segs else []:
            print("   ", row)

    if args.summary_csv and summary_rows:
        with open(args.summary_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(summary_rows[0]))
            w.writeheader()
            w.writerows(summary_rows)
        print("wrote", args.summary_csv)
    if args.segments_csv and segment_rows:
        with open(args.segments_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(segment_rows[0]))
            w.writeheader()
            w.writerows(segment_rows)
        print("wrote", args.segments_csv)


if __name__ == "__main__":
    main()
