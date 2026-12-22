"""Tests for the N/V/R pilot analysis scripts (offline; no ROS)."""
import contextlib
import csv
import importlib.util
import io
import json
import math
import statistics
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "Experimental_results/2026-12-22/pilot/analysis"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, BASE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


aa = _load("analyze_approaches")
ld = _load("lane_deviation")
sr = _load("summarize_ratings")


def irec(t, rng, left, v=0.25, w=0.0, risk="CLEAR", confirmed=False, pub=0):
    return dict(t=t, v=v, w=w, left=left, rng=rng, risk=risk, direction=0,
                confirmed=confirmed, pub=int(pub))


def jsonl_row(r):
    return dict(recorded_at_sec=r["t"], range_m=r["rng"], left_m=r["left"],
                linear_mps=r["v"], angular_radps=r["w"], risk_level=r["risk"],
                direction=r["direction"], confirmed=r["confirmed"],
                published_active=r["pub"])


def approach_rows(t0, side, n=100, dt=0.05, rng0=1.5, v=0.25,
                  w_before=0.0, w_after=0.2, w_from_t=2.0, left_mag=0.18):
    rows = []
    for i in range(n):
        t = t0 + i * dt
        rng = rng0 - v * dt * i
        w = w_after if (w_from_t is not None and t >= w_from_t) else w_before
        rows.append(irec(t, rng, side * left_mag, v=v, w=w,
                         risk="WARNING" if rng / v <= 4.0 else "CLEAR",
                         confirmed=rng / v <= 4.0))
    return rows


class AnalyzeApproachesTests(unittest.TestCase):
    def test_anchor_and_dyaw_cone_right(self):
        rows = approach_rows(0.0, side=-1)
        episodes = aa.segment_approaches(rows)
        self.assertEqual(len(episodes), 1)
        row = aa.approach_metrics(rows, episodes[0], "R", 1, True)
        self.assertEqual(set(row), set(aa.FIELDS))
        self.assertEqual(row["side"], -1)
        self.assertEqual(row["anchor_found"], 1)
        self.assertAlmostEqual(row["anchor_time_s"], 2.0, places=3)
        self.assertAlmostEqual(row["anchor_range_m"], 1.0, places=3)
        self.assertAlmostEqual(row["anchor_speed_mps"], 0.25, places=3)
        self.assertAlmostEqual(row["dyaw_away_1_0"], 0.2, places=4)
        self.assertAlmostEqual(row["dyaw_away_0_5"], 0.2, places=4)
        self.assertAlmostEqual(row["dyaw_away_2_0"], 0.2, places=4)
        self.assertEqual(row["avoidance_onset_s"], 0.0)
        self.assertEqual(row["immediate_avoidance"], 1)
        self.assertEqual(row["danger_operation"], 0)
        self.assertAlmostEqual(row["min_abs_left_m"], 0.18)
        self.assertEqual(row["any_warning"], 1)
        self.assertEqual(row["any_confirmed"], 1)
        self.assertEqual(row["any_published"], 0)

    def test_cone_left_uses_negative_omega_as_away(self):
        rows = approach_rows(0.0, side=+1, w_after=-0.2)
        ep = aa.segment_approaches(rows)[0]
        row = aa.approach_metrics(rows, ep, "R", 1, True)
        self.assertEqual(row["side"], 1)
        self.assertAlmostEqual(row["dyaw_away_1_0"], 0.2, places=4)
        self.assertEqual(row["avoidance_onset_s"], 0.0)
        self.assertEqual(row["immediate_avoidance"], 1)
        self.assertEqual(row["danger_operation"], 0)

    def test_steering_toward_cone_is_negative_and_danger(self):
        rows = approach_rows(0.0, side=-1, w_after=-0.1)
        ep = aa.segment_approaches(rows)[0]
        row = aa.approach_metrics(rows, ep, "N", 1, True)
        self.assertAlmostEqual(row["dyaw_away_1_0"], -0.1, places=4)
        self.assertEqual(row["danger_operation"], 1)
        self.assertIsNone(row["avoidance_onset_s"])
        self.assertEqual(row["immediate_avoidance"], 0)

    def test_delayed_avoidance_not_immediate(self):
        rows = approach_rows(0.0, side=-1, w_from_t=2.7)
        ep = aa.segment_approaches(rows)[0]
        row = aa.approach_metrics(rows, ep, "N", 1, True)
        self.assertAlmostEqual(row["avoidance_onset_s"], 0.7, places=3)
        self.assertEqual(row["immediate_avoidance"], 0)
        self.assertLess(row["dyaw_away_1_0"], 0.1)

    def test_pre_window_missing_gives_none(self):
        rows = approach_rows(0.0, side=-1)
        rows = [r for r in rows if r["t"] >= 2.0]
        ep = aa.segment_approaches(rows)[0]
        row = aa.approach_metrics(rows, ep, "N", 1, True)
        self.assertEqual(row["anchor_found"], 1)
        self.assertIsNone(row["dyaw_away_1_0"])
        self.assertIsNone(row["pre_yaw_mean"])

    def test_no_anchor_when_ttc_never_below_four(self):
        rows = approach_rows(0.0, side=-1, n=10)
        ep = aa.segment_approaches(rows)[0]
        row = aa.approach_metrics(rows, ep, "N", 1, True)
        self.assertEqual(row["anchor_found"], 0)
        self.assertIsNone(row["anchor_time_s"])
        self.assertIsNone(row["dyaw_away_1_0"])
        self.assertEqual(row["immediate_avoidance"], 0)
        self.assertEqual(row["danger_operation"], 0)
        self.assertEqual(set(row), set(aa.FIELDS))

    def test_first_sustained_needs_three_consecutive_samples(self):
        ws = [0.1, 0.06, 0.0, 0.1, 0.1, 0.1]
        rows = [irec(i * 0.1, 1.5, -0.18, w=w) for i, w in enumerate(ws)]
        onset = aa.first_sustained(rows, 0.0, +1, window_end=1.0)
        self.assertAlmostEqual(onset, 0.3, places=6)
        self.assertIsNone(aa.first_sustained(rows, 0.0, +1, window_end=0.2))
        rows_exact = [irec(i * 0.1, 1.5, -0.18, w=0.05) for i in range(5)]
        self.assertIsNone(aa.first_sustained(rows_exact, 0.0, +1, window_end=1.0))

    def test_segmentation_by_gap_keeps_side_and_ignores_deadband(self):
        rows = approach_rows(0.0, side=-1, n=20, rng0=1.2)
        rows += [irec(5.0 + i * 0.05, 1.2 - 0.0125 * i, 0.0) for i in range(5)]
        rows += approach_rows(10.0, side=+1, n=20, rng0=1.2)
        eps = aa.segment_approaches(rows)
        self.assertEqual([e[0]["_side"] for e in eps], [-1, 1])
        self.assertEqual([len(e) for e in eps], [20, 20])

    def test_sign_flip_mid_approach_does_not_split(self):
        rows = approach_rows(0.0, side=-1, n=20, rng0=1.2)
        rows += [irec(1.0 + i * 0.05, 1.0, 0.18) for i in range(20)]
        eps = aa.segment_approaches(rows)
        self.assertEqual(len(eps), 1)
        self.assertTrue(all(r["_side"] == -1 for r in eps[0]))

    def test_analyze_log_jsonl_skip_practice_and_csv_fields(self):
        rows = approach_rows(0.0, side=-1, n=40, rng0=1.2)
        rows += approach_rows(10.0, side=+1, n=40, rng0=1.2)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "intent.jsonl"
            with path.open("w") as fh:
                fh.write(json.dumps({"recorded_at_sec": None}) + "\n")
                for r in rows:
                    fh.write(json.dumps(jsonl_row(r)) + "\n")
                fh.write("\n")
            out = aa.analyze_log("V", str(path), skip_practice=1)
            self.assertEqual(len(out), 2)
            self.assertEqual([r["used"] for r in out], [0, 1])
            self.assertEqual([r["side"] for r in out], [-1, 1])
            self.assertEqual([r["anchor_found"] for r in out], [1, 1])
            out_csv = Path(tmp) / "approaches.csv"
            with out_csv.open("w", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(aa.FIELDS))
                writer.writeheader()
                writer.writerows(out)
            with out_csv.open(newline="") as fh:
                loaded = list(csv.DictReader(fh))
            self.assertEqual(len(loaded), 2)
            self.assertEqual(list(loaded[0]), list(aa.FIELDS))

    def test_summarize_uses_only_used_and_anchored(self):
        rows = [
            dict(condition="N", used=1, anchor_found=1, dyaw_away_0_5=0.1,
                 dyaw_away_1_0=0.2, dyaw_away_2_0=0.3, avoidance_onset_s=0.1,
                 immediate_avoidance=1, danger_operation=0, min_abs_left_m=0.18),
            dict(condition="N", used=1, anchor_found=1, dyaw_away_0_5=0.3,
                 dyaw_away_1_0=0.4, dyaw_away_2_0=0.5, avoidance_onset_s=0.3,
                 immediate_avoidance=1, danger_operation=1, min_abs_left_m=0.20),
            dict(condition="N", used=0, anchor_found=1, dyaw_away_0_5=9.0,
                 dyaw_away_1_0=9.0, dyaw_away_2_0=9.0, avoidance_onset_s=9.0,
                 immediate_avoidance=1, danger_operation=1, min_abs_left_m=9.0),
            dict(condition="N", used=1, anchor_found=0, dyaw_away_0_5=None,
                 dyaw_away_1_0=None, dyaw_away_2_0=None, avoidance_onset_s=None,
                 immediate_avoidance=0, danger_operation=0, min_abs_left_m=0.18),
        ]
        summary = aa.summarize(rows)
        entry = summary["N"]
        self.assertEqual(entry["n_used"], 3)
        self.assertEqual(entry["n_used_anchored"], 2)
        self.assertEqual(entry["dyaw_away_1_0"], (0.3000, 0.3000))
        self.assertEqual(entry["immediate_avoidance"], (1.0, 1.0))
        self.assertEqual(entry["danger_operation"], (0.5, 0.5))
        self.assertEqual(entry["min_abs_left_m"], (0.19, 0.19))


def pose_row(t, x, y, yaw, vx, wz):
    return dict(t=t, x=x, y=y, yaw=yaw, vx=vx, wz=wz)


def transform(px, py, yaw, x0, y0, yaw0):
    c, s = math.cos(yaw0), math.sin(yaw0)
    return (x0 + c * px - s * py, y0 + s * px + c * py, yaw + yaw0)


def make_lap(t0, *, y_offset=0.0, x0=5.0, y0=3.0, yaw0=0.5, dt=0.1):
    """Forward L lap (right turn) in world frame: 2 m + pivot 90 deg + 2 m."""
    samples = []
    t = t0
    for _ in range(5):
        samples.append((t, 0.0, y_offset, 0.0, 0.0, 0.0))
        t += dt
    for i in range(1, 81):
        samples.append((t, 0.025 * i, y_offset, 0.0, 0.25, 0.0))
        t += dt
    pivot_yaw = 0.0
    for _ in range(20):
        pivot_yaw -= (math.pi / 2.0) / 20.0
        samples.append((t, 2.0, y_offset, pivot_yaw, 0.0, -(math.pi / 2.0) / 2.0))
        t += dt
    for i in range(1, 81):
        samples.append((t, 2.0, y_offset - 0.025 * i, -math.pi / 2.0, 0.25, 0.0))
        t += dt
    for _ in range(10):
        samples.append((t, 2.0, y_offset - 2.0, -math.pi / 2.0, 0.0, 0.0))
        t += dt
    rows = []
    for t, px, py, pyaw, vx, wz in samples:
        wx, wy, wyaw = transform(px, py, pyaw, x0, y0, yaw0)
        rows.append(pose_row(round(t, 4), wx, wy, wyaw, vx, wz))
    return rows, t


def add_push_back(rows, t0, *, x0=5.0, y0=3.0, yaw0=0.5, dt=0.1):
    """Simulate returning the robot by hand: reverse motion (vx < 0)."""
    t = t0
    for i in range(1, 81):
        wx, wy, wyaw = transform(0.0, 0.0, 0.0, x0, y0, yaw0)
        # move backward along leg 1 (local -x) from the start pose region
        wx, wy, wyaw = transform(-0.025 * i / 10.0, 0.0, 0.0, x0, y0, yaw0)
        rows.append(pose_row(round(t, 4), wx, wy, wyaw, -0.25, 0.0))
        t += dt
    return t


class LaneDeviationTests(unittest.TestCase):
    def test_polyline_points_and_validation(self):
        right = ld.polyline_points(2.0, 2.0, "right")
        left = ld.polyline_points(2.0, 2.0, "left")
        self.assertEqual(right, [(0.0, 0.0), (2.0, 0.0), (2.0, -2.0)])
        self.assertEqual(left, [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0)])
        with self.assertRaises(ValueError):
            ld.polyline_points(2.0, 2.0, "straight")

    def test_distance_to_polyline(self):
        pts = ld.polyline_points(2.0, 2.0, "right")
        self.assertAlmostEqual(ld.distance_to_polyline(1.0, 0.0, pts), 0.0)
        self.assertAlmostEqual(ld.distance_to_polyline(2.0, -1.0, pts), 0.0)
        self.assertAlmostEqual(ld.distance_to_polyline(1.0, 0.2, pts), 0.2)
        self.assertAlmostEqual(ld.distance_to_polyline(2.2, -1.0, pts), 0.2)
        self.assertAlmostEqual(ld.distance_to_polyline(1.0, -0.5, pts), 0.5)

    def test_to_lane_rotates_heading(self):
        x, y = ld.to_lane(dict(x=1.0, y=0.0), 0.0, 0.0, math.pi / 2.0)
        self.assertAlmostEqual(x, 0.0)
        self.assertAlmostEqual(y, -1.0)

    def test_parse_lap_times(self):
        self.assertEqual(ld.parse_lap_times("1:2, 3.5:4.5"), [(1.0, 2.0), (3.5, 4.5)])
        with self.assertRaises(ValueError):
            ld.parse_lap_times("2:1")
        with self.assertRaises(ValueError):
            ld.parse_lap_times(" , ")

    def test_load_pose_skips_bad_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pose.csv"
            with path.open("w", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["t_mono", "t_ros", "x_m", "y_m", "yaw_rad", "vx_mps", "wz_radps"])
                writer.writerow(["1.0", "10.0", "0.5", "0.1", "0.0", "0.25", "0.0"])
                writer.writerow(["2.0", "11.0", "", "", "", "", ""])
                writer.writerow(["0.5", "9.5", "0.2", "0.0", "0.0", "0.0", "0.0"])
            rows = ld.load_pose(str(path))
            self.assertEqual([r["t"] for r in rows], [0.5, 1.0])
            self.assertAlmostEqual(rows[1]["x"], 0.5)

    def test_clean_right_turn_lap(self):
        rows, _ = make_lap(0.0)
        laps = ld.analyze(rows, turn="right")
        self.assertEqual(len(laps), 1)
        lap = laps[0]
        self.assertEqual(set(lap), set(ld.FIELDS))
        self.assertEqual(lap["departed"], 0)
        self.assertLess(lap["max_deviation_m"], 0.01)
        self.assertAlmostEqual(lap["path_length_m"], 4.0, places=1)
        self.assertAlmostEqual(lap["duration_s"], 17.9, delta=0.15)
        self.assertAlmostEqual(lap["departure_threshold_m"], 0.323, places=3)

    def test_lane_departure_detected(self):
        samples = []
        t = 0.0
        for _ in range(5):
            samples.append((t, 0.0, 0.0, 0.0, 0.0, 0.0))
            t += 0.1
        for i in range(1, 81):
            x = 0.025 * i
            y = 0.0 if x <= 0.2 else 0.40 * min(1.0, (x - 0.2) / 0.3)
            samples.append((t, x, y, 0.0, 0.25, 0.0))
            t += 0.1
        for _ in range(10):
            samples.append((t, 2.0, 0.40, 0.0, 0.0, 0.0))
            t += 0.1
        rows = [pose_row(round(tt, 4), *transform(px, py, pyaw, 5.0, 3.0, 0.5)[:2],
                         transform(px, py, pyaw, 5.0, 3.0, 0.5)[2], vx, wz)
                for tt, px, py, pyaw, vx, wz in samples]
        laps = ld.analyze(rows, turn="right")
        self.assertEqual(len(laps), 1)
        lap = laps[0]
        self.assertEqual(lap["departed"], 1)
        self.assertAlmostEqual(lap["max_deviation_m"], 0.40, places=3)
        self.assertGreater(lap["outside_distance_m"], 1.0)
        self.assertGreater(lap["outside_time_s"], 3.0)

    def test_reverse_hand_return_not_counted_and_skip_laps(self):
        rows, t_end = make_lap(0.0)
        t = add_push_back(rows, t_end + 3.0)
        rows.append(pose_row(round(t + 10.0, 4), 5.0, 3.0, 0.5, 0.0, 0.0))
        lap2, _ = make_lap(t + 11.0)
        rows.extend(lap2)
        laps = ld.analyze(rows, turn="right")
        self.assertEqual(len(laps), 2)
        self.assertTrue(all(lap["departed"] == 0 for lap in laps))
        self.assertAlmostEqual(laps[0]["path_length_m"], 4.0, places=1)
        self.assertAlmostEqual(laps[1]["path_length_m"], 4.0, places=1)
        skipped = ld.analyze(rows, turn="right", skip_laps=1)
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["lap"], 1)
        self.assertAlmostEqual(skipped[0]["t_start"], laps[1]["t_start"])

    def test_explicit_lap_times(self):
        rows, t_end = make_lap(0.0)
        lap2, _ = make_lap(t_end + 5.0)
        rows.extend(lap2)
        windows = [(rows[0]["t"], t_end - 1.0)]
        laps = ld.analyze(rows, turn="right", lap_times=windows)
        self.assertEqual(len(laps), 1)
        self.assertAlmostEqual(laps[0]["t_start"], rows[0]["t"])
        self.assertGreaterEqual(laps[0]["duration_s"], 17.5)
        self.assertLessEqual(laps[0]["duration_s"], 18.5)

    def test_motion_bouts_ignores_reverse_only_motion(self):
        rows = [pose_row(i * 0.1, -0.025 * i, 0.0, 0.0, -0.25, 0.0) for i in range(40)]
        self.assertEqual(ld.motion_bouts(rows), [])


RATING_HEADER = ["subject_id", "date", "condition", "condition_order", "block_number",
                 "tlx_mental", "tlx_physical", "tlx_temporal", "tlx_performance",
                 "tlx_effort", "tlx_frustration", "tlx_mean",
                 "awareness_1to5", "distance_perception_1to5",
                 "unpleasantness_1to5", "comment"]


def write_ratings(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(RATING_HEADER)
        writer.writerows(rows)


def rating_row(subject, cond, base, awareness=3, distance=3, unpleasant=2,
               mean=None, date="2026-12-22", order=1, block=1):
    tlx = [base, base, base, base, base, base]
    return [subject, date, cond, order, block] + tlx + [
        "" if mean is None else mean, awareness, distance, unpleasant, ""]


PRE_HEADER = ["subject_id", "date", "rank1_condition", "rank2_condition",
              "rank3_condition", "reason_rank1", "reason_rank3", "liked_wanted_note"]


def write_preferences(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(PRE_HEADER)
        writer.writerows(rows)


class SummarizeRatingsTests(unittest.TestCase):
    def test_summary_stats(self):
        stats = sr.summary_stats([4, 1, 3, 2])
        self.assertEqual(stats["n"], 4)
        self.assertAlmostEqual(stats["mean"], 2.5)
        self.assertAlmostEqual(stats["median"], 2.5)
        self.assertAlmostEqual(stats["sd"], 1.2910, places=4)
        self.assertAlmostEqual(stats["q1"], 1.75)
        self.assertAlmostEqual(stats["q3"], 3.25)
        self.assertEqual((stats["min"], stats["max"]), (1.0, 4.0))
        single = sr.summary_stats([5])
        self.assertEqual(single["n"], 1)
        self.assertIsNone(single["sd"])
        self.assertEqual(single["median"], 5.0)
        empty = sr.summary_stats([None, float("nan")])
        self.assertEqual(empty["n"], 0)
        self.assertIsNone(empty["mean"])

    def test_holm_adjust(self):
        adjusted = sr.holm_adjust([0.01, 0.04, 0.03])
        self.assertAlmostEqual(adjusted[0], 0.03)
        self.assertAlmostEqual(adjusted[1], 0.06)
        self.assertAlmostEqual(adjusted[2], 0.06)
        self.assertEqual(sr.holm_adjust([None, None]), [None, None])
        self.assertAlmostEqual(sr.holm_adjust([0.5, 0.6])[1], 1.0)

    def test_rank_biserial(self):
        self.assertAlmostEqual(sr._rank_biserial([1, 2, 3], [0, 0, 0]), 1.0)
        self.assertAlmostEqual(sr._rank_biserial([1, 2], [0, 3]), 0.0)
        self.assertIsNone(sr._rank_biserial([1, 1], [1, 1]))

    def test_load_ratings_computes_mean_and_keeps_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "r1.csv"
            write_ratings(path, [
                rating_row("S01", "N", 30, mean=99),
                ["S02", "2026-12-22", "V", 1, 2, 10, 20, 30, 40, 50, "", 50,
                 "", 3, 2, ""],
                rating_row("S01", "R", 40, awareness=4, distance=4, unpleasant=3),
            ])
            rows = sr.load_ratings([str(path)])
            self.assertEqual(len(rows), 3)
            self.assertAlmostEqual(rows[0]["tlx_mean"], 30.0)
            self.assertEqual(rows[1]["tlx_mean"], 50.0)
            self.assertIsNone(rows[1]["tlx_frustration"])
            self.assertAlmostEqual(rows[2]["awareness_1to5"], 4.0)

    def test_load_ratings_validation(self):
        cases = [
            rating_row("S01", "X", 30),
            rating_row("S01", "N", 120),
            rating_row("S01", "N", 30, awareness=6),
            rating_row("S01", "N", 30, awareness=2.5),
            rating_row("", "N", 30),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            for i, row in enumerate(cases):
                path = Path(tmp) / f"bad{i}.csv"
                write_ratings(path, [row])
                with self.subTest(case=i):
                    with self.assertRaises(ValueError):
                        sr.load_ratings([str(path)])
            dup = Path(tmp) / "dup.csv"
            write_ratings(dup, [rating_row("S01", "N", 30), rating_row("S01", "N", 40)])
            with self.assertRaises(ValueError):
                sr.load_ratings([str(dup)])

    def test_paired_comparisons_and_summary(self):
        rows = []
        n_tlx = [80, 75, 70, 85, 78, 82]
        v_tlx = [70, 65, 60, 75, 68, 72]
        r_tlx = [60, 55, 50, 65, 58, 62]
        for i in range(6):
            subject = f"S{i + 1:02d}"
            rows.append(dict(subject_id=subject, condition="N", tlx_mean=n_tlx[i],
                             tlx_mental=n_tlx[i], tlx_physical=50.0,
                             tlx_temporal=50.0, tlx_performance=20.0,
                             tlx_effort=40.0, tlx_frustration=30.0,
                             awareness_1to5=2.0, distance_perception_1to5=3.0,
                             unpleasantness_1to5=1.0))
            rows.append(dict(subject_id=subject, condition="V", tlx_mean=v_tlx[i],
                             tlx_mental=v_tlx[i], tlx_physical=50.0,
                             tlx_temporal=50.0, tlx_performance=20.0,
                             tlx_effort=40.0, tlx_frustration=30.0,
                             awareness_1to5=4.0, distance_perception_1to5=3.0,
                             unpleasantness_1to5=2.0))
            rows.append(dict(subject_id=subject, condition="R", tlx_mean=r_tlx[i],
                             tlx_mental=r_tlx[i], tlx_physical=50.0,
                             tlx_temporal=50.0, tlx_performance=20.0,
                             tlx_effort=40.0, tlx_frustration=30.0,
                             awareness_1to5=4.0, distance_perception_1to5=3.0,
                             unpleasantness_1to5=3.0))
        tests = sr.paired_comparisons(rows)
        by_key = {(t["metric"], t["comparison"]): t for t in tests}
        nr = by_key[("tlx_mean", "N-R")]
        self.assertEqual(nr["n_pairs"], 6)
        self.assertAlmostEqual(nr["median_diff"], 20.0)
        self.assertAlmostEqual(nr["mean_diff"], 20.0)
        self.assertAlmostEqual(nr["effect_size_rb"], 1.0)
        self.assertIsNotNone(nr["p_value"])
        self.assertLess(nr["p_value"], 0.05)
        self.assertGreaterEqual(nr["p_holm"], nr["p_value"])
        zero = by_key[("distance_perception_1to5", "N-R")]
        self.assertEqual(zero["n_pairs"], 6)
        self.assertIsNone(zero["p_value"])
        self.assertIsNone(zero["effect_size_rb"])
        neg = by_key[("awareness_1to5", "N-R")]
        self.assertAlmostEqual(neg["median_diff"], -2.0)
        self.assertAlmostEqual(neg["effect_size_rb"], -1.0)
        summary = sr.summarize_ratings(rows)
        n_mean = [r for r in summary if r["condition"] == "N" and r["metric"] == "tlx_mean"][0]
        self.assertEqual(n_mean["n"], 6)
        self.assertAlmostEqual(n_mean["median"], 79.0)

    def test_preferences_load_and_summarize(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "pref.csv"
            write_preferences(path, [
                ["S01", "2026-12-22", "R", "V", "N", "good", "bad", ""],
                ["S02", "2026-12-22", "R", "N", "V", "", "", ""],
                ["S03", "2026-12-22", "V", "R", "N", "", "", ""],
            ])
            prefs = sr.summarize_preferences(sr.load_preferences([str(path)]))
            by_cond = {p["condition"]: p for p in prefs}
            self.assertEqual(by_cond["R"]["rank1"], 2)
            self.assertEqual(by_cond["V"]["rank1"], 1)
            self.assertEqual(by_cond["N"]["rank1"], 0)
            self.assertAlmostEqual(by_cond["R"]["mean_rank"], 1.333, places=3)
            self.assertAlmostEqual(by_cond["V"]["mean_rank"], 2.0, places=3)
            self.assertAlmostEqual(by_cond["N"]["mean_rank"], 2.667, places=3)
            bad = Path(tmp) / "bad_pref.csv"
            write_preferences(bad, [["S01", "2026-12-22", "N", "N", "V", "", "", ""]])
            with self.assertRaises(ValueError):
                sr.load_preferences([str(bad)])
            dup = Path(tmp) / "dup_pref.csv"
            write_preferences(dup, [["S01", "2026-12-22", "R", "V", "N", "", "", ""],
                                    ["S01", "2026-12-22", "N", "V", "R", "", "", ""]])
            with self.assertRaises(ValueError):
                sr.load_preferences([str(dup)])

    def test_main_writes_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            ratings = tmp / "ratings.csv"
            prefs = tmp / "prefs.csv"
            write_ratings(ratings, [
                rating_row("S01", "N", 80, awareness=2, distance=3, unpleasant=1),
                rating_row("S01", "V", 70, awareness=4, distance=3, unpleasant=2),
                rating_row("S01", "R", 60, awareness=4, distance=3, unpleasant=3),
            ])
            write_preferences(prefs, [["S01", "2026-12-22", "R", "V", "N", "", "", ""]])
            out_dir = tmp / "out"
            with contextlib.redirect_stdout(io.StringIO()):
                sr.main(["--ratings", str(ratings), "--preferences", str(prefs),
                         "--out-dir", str(out_dir)])
            for name in ("ratings_summary.csv", "rating_tests.csv",
                         "preference_summary.csv"):
                self.assertTrue((out_dir / name).exists(), name)
            with (out_dir / "ratings_summary.csv").open(newline="") as fh:
                header = next(csv.reader(fh))
            self.assertEqual(header, list(sr.SUMMARY_FIELDS))
            with (out_dir / "rating_tests.csv").open(newline="") as fh:
                rows = list(csv.DictReader(fh))
            self.assertEqual(list(rows[0]), list(sr.TEST_FIELDS))
            with (out_dir / "preference_summary.csv").open(newline="") as fh:
                header = next(csv.reader(fh))
            self.assertEqual(header, list(sr.PREFERENCE_FIELDS))


if __name__ == "__main__":
    unittest.main()
