#!/usr/bin/env python3
"""Log one ROS 2 topic to JSONL for camera-only FFB dry-runs.

Example:
  python3 log_ffb_topic.py \
    --topic /collision/ffb_intent \
    --type oit_interfaces/msg/CollisionFfbCommand \
    --output intent.jsonl
"""
import argparse
import importlib
import json
import time
from pathlib import Path

import rclpy
from rclpy.node import Node


def load_message_type(name):
    module_name, class_name = name.rsplit("/", 1)
    module = importlib.import_module(module_name)
    return getattr(module, class_name)


class TopicLogger(Node):
    def __init__(self, topic, type_name, output):
        super().__init__("ffb_topic_logger")
        self.output_path = Path(output)
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.output_path.open("w")
        message_type = load_message_type(type_name)
        self.create_subscription(message_type, topic, self.callback, 20)
        self.get_logger().info(
            f"logging {topic} ({type_name}) -> {self.output_path}"
        )

    def callback(self, message):
        row = {"time": time.time()}
        for field in message.get_fields_and_field_types():
            row[field] = getattr(message, field)
        self.handle.write(
            json.dumps(row, ensure_ascii=False, default=str) + "\n"
        )
        self.handle.flush()

    def close(self):
        self.handle.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--type", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    rclpy.init()
    node = TopicLogger(args.topic, args.type, args.output)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.close()
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
