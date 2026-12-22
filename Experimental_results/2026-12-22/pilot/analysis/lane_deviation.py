#!/usr/bin/env python3
"""Lane deviation from /odom pose (log_odom_pose.py CSV) for the L course.

Each motion bout is treated as one lap and aligned to the lane frame using the
last pose before the bout (the stationary pose at the start; if unavailable,
the first pose) as the lane origin (start position, heading along leg 1). The lane
centerline is the L polyline (0,0) -> (leg1,0) -> (leg1, +/-leg2) where +y is
a left turn and -y is a right turn. Deviation is the distance from the robot
center to the centerline; departure is deviation > lane_width/2 - robot_width/2.

Laps are segmented automatically: a bout starts only with forward motion
(vx > 0.03 m/s) so returning the robot by hand in reverse is not counted, and
continues while the robot moves (any direction or yaw) with gaps <= 1.0 s.
Verify the reported number of laps; if hand-return or pauses confuse the
automatic segmentation, pass explicit --lap-times "start:end,start:end"
(t_mono seconds, same clock as the pose CSV).

Usage:
  python3 lane_deviation.py --pose odom_S01_R.csv --turn right \
      --lane-width 1.0 --leg1 2.0 --leg2 2.0 --skip-laps 1 --out-csv lane_R.csv
"""
import argparse
import csv
import math
import statistics

FIELDS = (
    "lap", "t_start", "t_end", "duration_s", "path_length_m",
    "max_deviation_m", "mean_deviation_m", "departure_threshold_m",
    "outside_distance_m", "outside_time_s", "departed",
)


def load_pose(path):
    rows = []
    with open(path) as fh:
        for r in csv.DictReader(fh):
            try:
                rows.append(dict(
                    t=float(r["t_mono"]), x=float(r["x_m"]), y=float(r["y_m"]),
                    yaw=float(r["yaw_rad"]), vx=float(r["vx_mps"]),
                    wz=float(r["wz_radps"])))
            except (KeyError, TypeError, ValueError):
                continue
    rows.sort(key=lambda r: r["t"])
    return rows


def motion_bouts(rows, move_v=0.03, move_w=0.05, merge_gap=1.0, min_duration=1.5,
                 forward_start=True):
    """Segment driven laps; a bout starts only on forward motion by default."""
    bouts, cur = [], None
    for i, r in enumerate(rows):
        active = abs(r["vx"]) > move_v or abs(r["wz"]) > move_w
        if not active:
            continue
        if cur is not None and r["t"] - rows[cur[1]]["t"] <= merge_gap:
            cur[1] = i
            continue
        if cur is not None:
            bouts.append(cur)
            cur = None
        if forward_start and not (r["vx"] > move_v):
            continue
        cur = [i, i]
    if cur:
        bouts.append(cur)
    return [(s, e) for s, e in bouts
            if rows[e]["t"] - rows[s]["t"] >= min_duration]


def parse_lap_times(text):
    """Parse "start:end,start:end" (t_mono seconds) into a list of pairs."""
    out = []
    for chunk in text.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        start, end = (float(v) for v in chunk.split(":", 1))
        if end <= start:
            raise ValueError(f"lap window end <= start: {chunk}")
        out.append((start, end))
    if not out:
        raise ValueError("no lap windows given")
    return out


def ranged_bouts(rows, lap_times, min_duration=1.5):
    """Index ranges (start, end) of rows inside explicit t_mono windows."""
    bouts = []
    for start, end in lap_times:
        idx = [i for i, r in enumerate(rows) if start <= r["t"] <= end]
        if not idx:
            continue
        s, e = idx[0], idx[-1]
        if rows[e]["t"] - rows[s]["t"] >= min_duration:
            bouts.append((s, e))
    return bouts


def to_lane(sample, x0, y0, yaw0):
    dx = sample["x"] - x0
    dy = sample["y"] - y0
    c, s = math.cos(yaw0), math.sin(yaw0)
    return c * dx + s * dy, -s * dx + c * dy


def polyline_points(leg1, leg2, turn):
    if turn not in ("left", "right"):
        raise ValueError("turn must be left or right")
    sy = 1.0 if turn == "left" else -1.0
    return [(0.0, 0.0), (float(leg1), 0.0), (float(leg1), sy * float(leg2))]


def _point_segment_distance(px, py, a, b):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    denom = dx * dx + dy * dy
    t = 0.0 if denom == 0 else max(
        0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / denom))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def distance_to_polyline(px, py, points):
    return min(_point_segment_distance(px, py, points[i], points[i + 1])
               for i in range(len(points) - 1))


def analyze_bout(rows, start, end, *, lane_width, leg1, leg2, turn,
                 robot_width, lap):
    points = polyline_points(leg1, leg2, turn)
    origin_idx = start
    if start > 0 and rows[start]["t"] - rows[start - 1]["t"] <= 1.0:
        origin_idx = start - 1
    first = rows[origin_idx]
    threshold = float(lane_width) / 2.0 - float(robot_width) / 2.0
    deviations, times = [], []
    path = outside = outside_t = 0.0
    prev = None
    for r in rows[start:end + 1]:
        x, y = to_lane(r, first["x"], first["y"], first["yaw"])
        dev = distance_to_polyline(x, y, points)
        deviations.append(dev)
        times.append(r["t"])
        if prev is not None:
            ds = math.hypot(r["x"] - prev["x"], r["y"] - prev["y"])
            dt = max(0.0, r["t"] - prev["t"])
            path += ds
            if dev > threshold:
                outside += ds
                outside_t += dt
        prev = r
    return dict(
        lap=lap, t_start=round(times[0], 3), t_end=round(times[-1], 3),
        duration_s=round(times[-1] - times[0], 2),
        path_length_m=round(path, 3),
        max_deviation_m=round(max(deviations), 3),
        mean_deviation_m=round(statistics.mean(deviations), 3),
        departure_threshold_m=round(threshold, 3),
        outside_distance_m=round(outside, 3),
        outside_time_s=round(outside_t, 2),
        departed=int(max(deviations) > threshold),
    )


def analyze(rows, *, lane_width=1.0, leg1=2.0, leg2=2.0, turn="right",
            robot_width=0.354, min_duration=1.5, skip_laps=0, lap_times=None):
    if lap_times is None:
        bouts = motion_bouts(rows, min_duration=min_duration)
    else:
        bouts = ranged_bouts(rows, lap_times, min_duration=min_duration)
    bouts = bouts[max(0, int(skip_laps)):]
    out = []
    for lap, (s, e) in enumerate(bouts, start=1):
        out.append(analyze_bout(rows, s, e, lane_width=lane_width, leg1=leg1,
                                leg2=leg2, turn=turn, robot_width=robot_width,
                                lap=lap))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pose", required=True)
    parser.add_argument("--turn", choices=("left", "right"), required=True)
    parser.add_argument("--lane-width", type=float, default=1.0)
    parser.add_argument("--leg1", type=float, default=2.0)
    parser.add_argument("--leg2", type=float, default=2.0)
    parser.add_argument("--robot-width", type=float, default=0.354)
    parser.add_argument("--min-duration", type=float, default=1.5)
    parser.add_argument("--skip-laps", type=int, default=0,
                        help="number of leading laps to drop (e.g. 1 practice lap)")
    parser.add_argument("--lap-times", default=None,
                        help="explicit windows \"t0:t1,t2:t3\" in t_mono seconds")
    parser.add_argument("--out-csv")
    args = parser.parse_args()
    rows = load_pose(args.pose)
    lap_times = parse_lap_times(args.lap_times) if args.lap_times else None
    laps = analyze(rows, lane_width=args.lane_width, leg1=args.leg1,
                   leg2=args.leg2, turn=args.turn,
                   robot_width=args.robot_width, min_duration=args.min_duration,
                   skip_laps=args.skip_laps, lap_times=lap_times)
    print(f"detected laps: {len(laps)} (skipped {args.skip_laps} leading)")
    for lap in laps:
        print(lap)
    if args.out_csv:
        with open(args.out_csv, "w", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(FIELDS))
            writer.writeheader()
            writer.writerows(laps)
        print("wrote", args.out_csv)


if __name__ == "__main__":
    main()
