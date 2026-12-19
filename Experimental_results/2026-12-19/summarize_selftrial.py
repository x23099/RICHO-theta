#!/usr/bin/env python3
"""Summarize the 2026-12-19 cone self-pilot (N/B pass-through task).

Inputs are the extracted cone_intent_live_r0N directories (the intent JSONL
and summary written by the receiver UI).  The recorded intent rows are
replayed through the *current* ConeFfbIntent (three-same-side gate with
inactive/invalid tolerance) so that N (dry-run, older code) and B are
anchored on the same confirmation rule.

Usage:
  python3 summarize_selftrial.py \
    --log r01=/path/cone_intent_live_r01 \
    --log r02=/path/cone_intent_live_r02 \
    ... \
    --trials-csv selftrial_trials_20261219.csv \
    --intent-summary-csv cone_intent_summary_20261219.csv
"""
import argparse
import csv
import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from driver_cone_ffb_intent import ConeFfbIntent, _interpolate  # noqa: E402

CALIBRATION = (ROOT / "Experimental_results" / "2026-11-23"
               / "cone_intent_eval_r01" / "live_calibration_r01.json")


def _finite(v):
    return isinstance(v, (int, float)) and math.isfinite(v)


def box_center_from_left(cal, range_m, left_m):
    """Invert estimate_left() using the recorded calibration to replay."""
    d = min(max(float(range_m), cal["distances"][0]), cal["distances"][-1])
    centre = _interpolate(d, cal["distances"], cal["cx_ref"])
    key = "k_left_m_per_px" if left_m >= 0 else "k_right_m_per_px"
    k = _interpolate(d, cal["distances"], cal[key])
    return centre - float(left_m) / k


def load_rows(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]


def moving_trials(rows, gap=1.0, merge=3.0, threshold=0.05):
    runs, cur, last = [], None, None
    for r in rows:
        v = r.get("linear_mps")
        if v is not None and v > threshold:
            t = r["recorded_at_sec"]
            if cur is not None and t - last > gap:
                runs.append(cur)
                cur = None
            if cur is None:
                cur = [t, t]
            cur[1] = t
            last = t
    if cur:
        runs.append(cur)
    trials = []
    for s, e in runs:
        if trials and s - trials[-1][1] < merge:
            trials[-1][1] = e
        else:
            trials.append([s, e])
    return trials


def replay(rows, cal):
    """Return the current-gate result per recorded row."""
    intent = ConeFfbIntent(cal)
    out = []
    for r in rows:
        rng = r.get("range_m")
        left = r.get("left_m")
        lin = r.get("linear_mps")
        ang = r.get("angular_radps")
        t = r["recorded_at_sec"]
        valid = all(_finite(v) for v in (rng, left, lin, ang))
        if valid:
            bx = box_center_from_left(cal, rng, left)
            res = intent.offer(rng, bx, lin, ang, valid=True, at_sec=t)
        else:
            res = intent.offer(None, None,
                               lin if _finite(lin) else 0.0,
                               ang if _finite(ang) else 0.0,
                               valid=False, at_sec=t)
        out.append((r, res))
    return out


def mean_yaw(rows, start, end):
    vals = [r["angular_radps"] for r in rows
            if start <= r["recorded_at_sec"] <= end
            and _finite(r.get("angular_radps"))]
    return statistics.mean(vals) if vals else None


def steer_away_latency(rows, anchor, threshold=0.05, sustain=0.02):
    after = [r for r in rows if r["recorded_at_sec"] >= anchor]
    for j, r in enumerate(after):
        w = r.get("angular_radps")
        if _finite(w) and w > threshold:
            nxt = after[j:j + 3]
            if len(nxt) == 3 and all(_finite(q.get("angular_radps"))
                                     and q["angular_radps"] > sustain for q in nxt):
                return round(r["recorded_at_sec"] - anchor, 2)
    return None


def fmt(value, digits=3):
    return "" if value is None else f"{value:.{digits}f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="append", required=True, help="NAME=dir")
    ap.add_argument("--calibration", default=str(CALIBRATION))
    ap.add_argument("--trials-csv")
    ap.add_argument("--intent-summary-csv")
    ap.add_argument("--figure-csv")
    args = ap.parse_args()

    cal = json.loads(Path(args.calibration).read_bytes())
    trial_rows, summary_rows, figure_rows = [], [], []
    for item in args.log:
        name, directory = item.split("=", 1)
        directory = Path(directory)
        rows = load_rows(directory / "cone_ffb_intent.jsonl")
        summary = json.loads((directory / "cone_ffb_intent_summary.json").read_bytes())
        pairs = replay(rows, cal)
        t0 = rows[0]["recorded_at_sec"]
        confirmed_replay = [(r, res) for r, res in pairs if res["confirmed"]]
        old_confirmed = sum(1 for r in rows if r.get("confirmed"))
        old_active = sum(1 for r in rows if r.get("published_active") == 1)
        trials = moving_trials(rows)
        for i, (s, e) in enumerate(trials):
            sub = [(r, res) for r, res in pairs
                   if s <= r["recorded_at_sec"] <= e]
            warn = [r for r, _ in sub if r.get("risk_level") in ("WARNING", "CRITICAL")]
            conf = [(r, res) for r, res in sub if res["confirmed"]]
            lefts = [r["left_m"] for r, _ in sub if _finite(r.get("left_m"))]
            speeds = [r["linear_mps"] for r, _ in sub if _finite(r.get("linear_mps"))]
            row = dict(
                run=name, trial=i,
                start_s=round(s - t0, 2), end_s=round(e - t0, 2),
                duration_s=round(e - s, 2),
                speed_median_mps=round(statistics.median(speeds), 3) if speeds else None,
                min_abs_left_m=round(min((abs(v) for v in lefts)), 3) if lefts else None,
                warnings=len(warn),
                confirmed_original=sum(1 for r, _ in sub if r.get("confirmed")),
                published_original=sum(1 for r, _ in sub if r.get("published_active") == 1),
                confirmed_replay=len(conf),
            )
            if conf:
                A = conf[0][0]["recorded_at_sec"]
                B = conf[-1][0]["recorded_at_sec"]
                row.update(
                    first_confirmed_s=round(A - t0, 2),
                    confirmed_span_s=round(B - A, 2),
                    dyaw_0_5=fmt((mean_yaw(rows, A, A + 0.5) or 0)
                                 - (mean_yaw(rows, A - 0.5, A) or 0)),
                    dyaw_1_0=fmt((mean_yaw(rows, A, A + 1.0) or 0)
                                 - (mean_yaw(rows, A - 0.5, A) or 0)),
                    dyaw_2_0=fmt((mean_yaw(rows, A, A + 2.0) or 0)
                                 - (mean_yaw(rows, A - 0.5, A) or 0)),
                    steer_latency_s=steer_away_latency(rows, A),
                )
                figure_rows.append(dict(
                    run=name, trial=i,
                    condition=("B" if summary.get("published_to_ros") else "N"),
                    dyaw_0_5=row["dyaw_0_5"], dyaw_1_0=row["dyaw_1_0"],
                    dyaw_2_0=row["dyaw_2_0"],
                    steer_latency_s=row["steer_latency_s"],
                    confirmed_replay=row["confirmed_replay"],
                ))
            trial_rows.append(row)
            print(f"{name} trial{i}: {row}")

        summary_rows.append(dict(
            run=name,
            log=directory.name,
            records=summary.get("records_written"),
            span_s=round(rows[-1]["recorded_at_sec"] - t0, 1),
            dry_run=summary.get("dry_run"),
            published_to_ros=summary.get("published_to_ros"),
            confirmed_original=summary.get("confirmed_records"),
            direction_minus1=summary.get("directions", {}).get("-1"),
            direction_0=summary.get("directions", {}).get("0"),
            direction_plus1=summary.get("directions", {}).get("1"),
            publish_calls=summary.get("publish_calls"),
            publish_failures=summary.get("publish_failures"),
            hold_publishes=summary.get("hold_publishes"),
            queue_drops=summary.get("queue_drops"),
            error=summary.get("error"),
            replayed_confirmed=len(confirmed_replay),
            replayed_confirmed_rows=sum(1 for r, _ in pairs if _["confirmed"]),
            original_active_rows=old_active,
            moving_trials=len(trials),
        ))

    def write(path, rows):
        if not path or not rows:
            return
        keys = []
        for row in rows:
            for key in row:
                if key not in keys:
                    keys.append(key)
        with open(path, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(rows)
        print("wrote", path)

    write(args.trials_csv, trial_rows)
    write(args.intent_summary_csv, summary_rows)
    if args.figure_csv and figure_rows:
        write(args.figure_csv, figure_rows)


if __name__ == "__main__":
    main()
