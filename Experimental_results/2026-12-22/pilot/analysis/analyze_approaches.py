#!/usr/bin/env python3
"""Per-approach metrics for the N/V/R L-course pilot (intent JSONL).

Anchor: geometric TTC 4 s point = first moving frame with range_m / v <= 4.0 s.
Primary metric: dyaw_away at 1.0 s = away_sign * (mean w in [A, A+1.0]
- mean w in [A-0.5, A)), where away_sign = -side (side: -1 cone right,
+1 cone left). Positive = steering away from the cone.

Secondary metrics follow EXPERIMENT_DESIGN.md section 6.2:
- avoidance_onset_s: latency from anchor to the first run of 3 consecutive
  samples with away w > 0.05 rad/s, searched up to anchor + 2.0 s.
- immediate_avoidance: 1 if onset <= 0.5 s, else 0 (0 also when no onset).
- danger_operation: 1 if 3 consecutive samples with toward-cone w > 0.05 rad/s
  occur in [anchor, anchor + 1.0 s] (same window as the primary metric).

Usage:
  python3 analyze_approaches.py \
    --log N=pilot_N_intent/cone_ffb_intent.jsonl \
    --log V=pilot_V_intent/cone_ffb_intent.jsonl \
    --log R=pilot_R_intent/cone_ffb_intent.jsonl \
    --skip-practice 2 --out-csv approaches.csv
"""
import argparse
import csv
import json
import math
import statistics

ANCHOR_TTC_SEC = 4.0
PRE_WINDOW_SEC = 0.5
WINDOWS = (0.5, 1.0, 2.0)
MOVE_THRESHOLD_MPS = 0.1
SIDE_DEADBAND_M = 0.05
DETECTION_GAP_SEC = 3.0
MAX_RANGE_M = 3.0
ONSET_OMEGA = 0.05
ONSET_SAMPLES = 3
ONSET_HORIZON_SEC = 2.0
IMMEDIATE_SEC = 0.5
DANGER_WINDOW_SEC = 1.0

FIELDS = (
    "condition", "approach_index", "used", "anchor_found", "side", "anchor_time_s",
    "anchor_range_m", "anchor_left_m", "anchor_speed_mps", "episode_start_s",
    "episode_end_s", "n_detections", "dyaw_away_0_5", "dyaw_away_1_0",
    "dyaw_away_2_0", "pre_yaw_mean", "post_yaw_1_0", "avoidance_onset_s",
    "immediate_avoidance", "danger_operation", "min_abs_left_m", "min_range_m",
    "max_speed_mps", "any_warning", "any_confirmed", "any_published",
)


def _finite(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value))


def load_records(path):
    rows = []
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if not _finite(r.get("recorded_at_sec")):
                continue
            rows.append(dict(
                t=float(r["recorded_at_sec"]),
                v=r.get("linear_mps"), w=r.get("angular_radps"),
                left=r.get("left_m"), rng=r.get("range_m"),
                risk=r.get("risk_level"), direction=r.get("direction"),
                confirmed=bool(r.get("confirmed")),
                pub=int(r.get("published_active") or 0),
            ))
    rows.sort(key=lambda r: r["t"])
    return rows


def detect_side(left):
    """+1 = cone on the left (left_m > 0), -1 = cone on the right."""
    if not _finite(left):
        return 0
    if left < -SIDE_DEADBAND_M:
        return -1
    if left > SIDE_DEADBAND_M:
        return 1
    return 0


def segment_approaches(rows, gap_sec=DETECTION_GAP_SEC, max_range=MAX_RANGE_M,
                       move=MOVE_THRESHOLD_MPS):
    """Cluster moving valid cone detections into approaches by time gap.

    The side is fixed from the first detection of the episode. A sign change
    of left_m mid-approach (steering toward/past the cone) must not split the
    episode; consecutive hazards are separated by a gap much longer than
    ``gap_sec`` on the L course (about 5 s or more at 0.25-0.3 m/s).
    """
    detections = [r for r in rows
                  if _finite(r["rng"]) and _finite(r["left"]) and _finite(r["v"])
                  and r["v"] > move and 0 < r["rng"] <= max_range]
    episodes, cur = [], None
    for r in detections:
        side = detect_side(r["left"])
        if side == 0:
            continue
        if cur is not None and r["t"] - cur[-1]["t"] > gap_sec:
            episodes.append(cur)
            cur = None
        if cur is None:
            cur = []
        item = dict(r)
        item["_side"] = side  # first side wins
        cur.append(item)
    if cur:
        episodes.append(cur)
    for ep in episodes:
        side = ep[0]["_side"]
        for item in ep:
            item["_side"] = side
    return episodes


def find_anchor(episode, ttc=ANCHOR_TTC_SEC):
    for r in episode:
        if r["v"] > MOVE_THRESHOLD_MPS and r["rng"] / r["v"] <= ttc:
            return r
    return None


def _mean_between(rows, start, end, key="w", inclusive_end=False):
    if inclusive_end:
        vals = [r[key] for r in rows if start <= r["t"] <= end and _finite(r.get(key))]
    else:
        vals = [r[key] for r in rows if start <= r["t"] < end and _finite(r.get(key))]
    return statistics.mean(vals) if vals else None


def first_sustained(rows, anchor, away_sign, *, window_end, direction=1,
                    threshold=ONSET_OMEGA, samples=ONSET_SAMPLES):
    """Latency of first run of ``samples`` samples with w in a direction.

    ``direction=+1`` looks for steering away from the cone, ``-1`` for
    steering toward the cone. All samples in the run must exceed
    ``threshold`` after multiplying by ``direction * away_sign``.
    """
    after = [r for r in rows if anchor <= r["t"] <= window_end]
    for i in range(len(after) - samples + 1):
        run = after[i:i + samples]
        if all(_finite(q.get("w")) and direction * away_sign * q["w"] > threshold
               for q in run):
            return run[0]["t"] - anchor
    return None


def approach_metrics(rows, episode, condition, index, used):
    side = episode[-1]["_side"]
    away_sign = -side  # cone right (-1) -> away = +1 (left)
    anchor = find_anchor(episode)
    ep_start, ep_end = episode[0]["t"], episode[-1]["t"]
    row = dict(
        condition=condition, approach_index=index, used=int(used),
        anchor_found=int(anchor is not None), side=side,
        anchor_time_s=None if anchor is None else round(anchor["t"], 3),
        anchor_range_m=None if anchor is None else round(anchor["rng"], 3),
        anchor_left_m=None if anchor is None else round(anchor["left"], 3),
        anchor_speed_mps=None if anchor is None else round(anchor["v"], 3),
        episode_start_s=round(ep_start, 3), episode_end_s=round(ep_end, 3),
        n_detections=len(episode),
        min_abs_left_m=round(min(abs(r["left"]) for r in episode), 3),
        min_range_m=round(min(r["rng"] for r in episode), 3),
        max_speed_mps=round(max(r["v"] for r in episode), 3),
        any_warning=int(any(r.get("risk") in ("WARNING", "CRITICAL") for r in episode)),
        any_confirmed=int(any(r.get("confirmed") for r in episode)),
        any_published=int(any(r.get("pub") == 1 for r in episode)),
    )
    for win in WINDOWS:
        row[f"dyaw_away_{str(win).replace('.', '_')}"] = None
    row.update(pre_yaw_mean=None, post_yaw_1_0=None, avoidance_onset_s=None,
               immediate_avoidance=0, danger_operation=0)
    if anchor is None:
        return row
    a = anchor["t"]
    pre = _mean_between(rows, a - PRE_WINDOW_SEC, a)
    if pre is not None:
        for win in WINDOWS:
            post = _mean_between(rows, a, a + win, inclusive_end=True)
            if post is not None:
                row[f"dyaw_away_{str(win).replace('.', '_')}"] = round(
                    away_sign * (post - pre), 4)
    post1 = _mean_between(rows, a, a + 1.0, inclusive_end=True)
    row["pre_yaw_mean"] = None if pre is None else round(pre, 4)
    row["post_yaw_1_0"] = None if post1 is None else round(post1, 4)
    onset = first_sustained(rows, a, away_sign,
                            window_end=a + ONSET_HORIZON_SEC, direction=1)
    row["avoidance_onset_s"] = None if onset is None else round(onset, 3)
    row["immediate_avoidance"] = int(onset is not None and onset <= IMMEDIATE_SEC)
    danger = first_sustained(rows, a, away_sign,
                             window_end=a + DANGER_WINDOW_SEC, direction=-1)
    row["danger_operation"] = int(danger is not None)
    return row


def analyze_log(condition, path, skip_practice=2):
    rows = load_records(path)
    episodes = segment_approaches(rows)
    out = []
    for i, ep in enumerate(episodes, start=1):
        used = i > skip_practice
        out.append(approach_metrics(rows, ep, condition, i, used))
    return out


def summarize(rows):
    """Descriptive per-condition summary over used, anchored approaches.

    This is a pilot-level summary (approaches pooled within condition). For
    the main experiment, aggregate per subject first and run paired tests.
    """
    keys = ("dyaw_away_0_5", "dyaw_away_1_0", "dyaw_away_2_0",
            "avoidance_onset_s", "immediate_avoidance", "danger_operation",
            "min_abs_left_m")
    summary = {}
    for cond in sorted({r["condition"] for r in rows}):
        all_used = [r for r in rows if r["used"] and r["condition"] == cond]
        sub = [r for r in all_used if r["anchor_found"]]
        entry = {"n_used": len(all_used), "n_used_anchored": len(sub)}
        for key in keys:
            vals = [r[key] for r in sub if r[key] is not None]
            entry[key] = (round(statistics.mean(vals), 4) if vals else None,
                          round(statistics.median(vals), 4) if vals else None)
        summary[cond] = entry
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", action="append", required=True, help="COND=path")
    parser.add_argument("--skip-practice", type=int, default=2,
                        help="number of leading hazard approaches to mark practice")
    parser.add_argument("--out-csv")
    args = parser.parse_args()
    all_rows = []
    for item in args.log:
        cond, path = item.split("=", 1)
        rows = analyze_log(cond, path, args.skip_practice)
        all_rows.extend(rows)
        print(f"== {cond}: {len(rows)} approaches ==")
        for r in rows:
            print(" ", {k: r[k] for k in (
                "approach_index", "used", "anchor_found", "side",
                "dyaw_away_1_0", "dyaw_away_2_0", "avoidance_onset_s",
                "immediate_avoidance", "danger_operation", "min_abs_left_m")})
    for cond, entry in summarize(all_rows).items():
        print(f"summary {cond}: {entry}")
    if args.out_csv:
        with open(args.out_csv, "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(FIELDS))
            writer.writeheader()
            writer.writerows(all_rows)
        print("wrote", args.out_csv)


if __name__ == "__main__":
    main()
