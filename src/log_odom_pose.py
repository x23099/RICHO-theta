#!/usr/bin/env python3
"""Log /odom pose to CSV for offline lane-deviation measurement.

Measurement only: no control, no FFB. Run on the hand PC so the monotonic
clock (``t_mono``) matches the receiver UI's ``recorded_at_sec``; the CSV can
then be joined with the cone intent JSONL by time.

Columns: t_mono,t_ros,x_m,y_m,yaw_rad,vx_mps,wz_radps
"""
from __future__ import annotations

import argparse
import csv
import math
import time
from pathlib import Path

FIELDS = ("t_mono", "t_ros", "x_m", "y_m", "yaw_rad", "vx_mps", "wz_radps")


def quaternion_to_yaw(x, y, z, w):
    return math.atan2(2.0 * (w * z + x * y), 1.0 - 2.0 * (y * y + z * z))


def odom_row(message, *, mono=None):
    """Convert one nav_msgs/Odometry-like message to a CSV row dict."""
    pose = message.pose.pose
    twist = message.twist.twist
    stamp = message.header.stamp
    t_ros = float(stamp.sec) + float(stamp.nanosec) * 1e-9
    return {
        "t_mono": round(time.monotonic() if mono is None else float(mono), 6),
        "t_ros": round(t_ros, 6),
        "x_m": round(float(pose.position.x), 5),
        "y_m": round(float(pose.position.y), 5),
        "yaw_rad": round(quaternion_to_yaw(
            float(pose.orientation.x), float(pose.orientation.y),
            float(pose.orientation.z), float(pose.orientation.w)), 6),
        "vx_mps": round(float(twist.linear.x), 4),
        "wz_radps": round(float(twist.angular.z), 4),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", default="/odom")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    import rclpy
    from nav_msgs.msg import Odometry
    from rclpy.node import Node

    args.out.parent.mkdir(parents=True, exist_ok=True)
    stream = args.out.open("w", newline="")
    writer = csv.DictWriter(stream, fieldnames=list(FIELDS))
    writer.writeheader()
    stream.flush()
    rclpy.init()
    node = Node("odom_pose_logger")

    def callback(message):
        writer.writerow(odom_row(message))
        stream.flush()

    node.create_subscription(Odometry, args.topic, callback, 10)
    print(f"[odom_pose] logging {args.topic} -> {args.out} (Ctrl-C to stop)", flush=True)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        stream.close()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == "__main__":
    main()
