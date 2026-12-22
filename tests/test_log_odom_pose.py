"""Pose logger tests (offline; no ROS)."""
import importlib.util
import math
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("log_odom_pose", ROOT / "src/log_odom_pose.py")
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


def odom(x=1.0, y=-0.5, yaw=0.0, vx=0.25, wz=-0.1, sec=12, nanosec=500000000):
    return SimpleNamespace(
        header=SimpleNamespace(stamp=SimpleNamespace(sec=sec, nanosec=nanosec)),
        pose=SimpleNamespace(pose=SimpleNamespace(
            position=SimpleNamespace(x=x, y=y),
            orientation=SimpleNamespace(x=0.0, y=0.0,
                                        z=math.sin(yaw / 2.0), w=math.cos(yaw / 2.0)))),
        twist=SimpleNamespace(twist=SimpleNamespace(
            linear=SimpleNamespace(x=vx), angular=SimpleNamespace(z=wz))),
    )


class OdomRowTests(unittest.TestCase):
    def test_row_fields_and_values(self):
        row = mod.odom_row(odom(yaw=math.pi / 2.0), mono=3.25)
        self.assertEqual(list(row), list(mod.FIELDS))
        self.assertEqual(row["t_mono"], 3.25)
        self.assertAlmostEqual(row["t_ros"], 12.5)
        self.assertAlmostEqual(row["x_m"], 1.0)
        self.assertAlmostEqual(row["y_m"], -0.5)
        self.assertAlmostEqual(row["yaw_rad"], math.pi / 2.0, places=6)
        self.assertAlmostEqual(row["vx_mps"], 0.25)
        self.assertAlmostEqual(row["wz_radps"], -0.1)

    def test_yaw_wraps_across_pi(self):
        self.assertAlmostEqual(mod.odom_row(odom(yaw=-math.pi / 2.0))["yaw_rad"], -math.pi / 2.0, places=6)
        self.assertAlmostEqual(mod.odom_row(odom(yaw=math.pi))["yaw_rad"], math.pi, places=5)


if __name__ == "__main__":
    unittest.main()
