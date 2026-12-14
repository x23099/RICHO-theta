#!/usr/bin/env python3
"""Optional ROS 2 publisher for device-independent collision FFB commands."""

from __future__ import annotations

import math
import threading
import time

from ros_executor_thread import RosExecutorThread
from virtual_ffb import VirtualFfbCommand, VirtualFfbPolicy


FFB_RECORDING_FIELDS = (
    "collision_ffb_sequence",
    "collision_ffb_publish_enabled",
    "collision_ffb_publish_success",
    "collision_ffb_risk_level",
    "collision_ffb_active",
    "collision_ffb_requested_magnitude",
    "collision_ffb_pattern",
    "collision_ffb_direction",
    "collision_ffb_gradient_raw",
    "collision_ffb_gradient_normalized",
    "collision_ffb_gradient_filtered",
    "collision_ffb_gradient_reason",
    "collision_ffb_reason",
    "collision_ffb_publish_error",
    "collision_ffb_challenge_received_count",
    "collision_ffb_challenge_age_sec",
    "collision_ffb_challenge_recovery_reason",
    "collision_ffb_challenge_recovery_trigger_sec",
    "collision_ffb_challenge_session_id",
    "collision_ffb_challenge_token",
)

RISK_LEVEL_VALUES = {
    "CLEAR": 0,
    "PATH": 1,
    "WARNING": 2,
    "WARNING_HOLD": 3,
    "CRITICAL": 4,
    "UNKNOWN": 5,
}
PATTERN_VALUES = {
    "off": 0,
    "steady": 1,
    "steady_hold": 2,
    "pulse": 3,
}
UINT64_MAX = (1 << 64) - 1
CADENCE_NAMES = ("continuous", "double", "triple")
CADENCE_MAX_DURATION_SEC = 0.5
CADENCE_MIN_RATE_HZ = 10.0
CADENCE_MAX_RATE_HZ = 60.0
UNKNOWN_PULSE_MAX_DURATION_SEC = 0.1
UNKNOWN_REARM_MAX_VALID_SEC = 5.0
CHALLENGE_MAX_AGE_SEC = 0.1

try:
    import rclpy
    from oit_interfaces.msg import CollisionFfbChallenge, CollisionFfbCommand
    from rclpy.executors import SingleThreadedExecutor
    from rclpy.qos import (
        DurabilityPolicy,
        HistoryPolicy,
        QoSProfile,
        ReliabilityPolicy,
    )
    ROS_IMPORT_ERROR = None
except ImportError as error:  # Preserve offline analysis without ROS setup.
    rclpy = None
    CollisionFfbCommand = None
    CollisionFfbChallenge = None
    DurabilityPolicy = None
    HistoryPolicy = None
    QoSProfile = None
    ReliabilityPolicy = None
    SingleThreadedExecutor = None
    ROS_IMPORT_ERROR = error


def empty_publish_record(*, enabled=False, risk_level=""):
    """Return a complete recording row for an absent publisher result."""
    return {
        "collision_ffb_sequence": "",
        "collision_ffb_publish_enabled": 1 if enabled else 0,
        "collision_ffb_publish_success": 0,
        "collision_ffb_risk_level": str(risk_level),
        "collision_ffb_active": 0,
        "collision_ffb_requested_magnitude": 0.0,
        "collision_ffb_pattern": "off",
        "collision_ffb_direction": 0,
        "collision_ffb_gradient_raw": 0.0,
        "collision_ffb_gradient_normalized": 0.0,
        "collision_ffb_gradient_filtered": 0.0,
        "collision_ffb_gradient_reason": "",
        "collision_ffb_reason": "publisher_not_run",
        "collision_ffb_publish_error": "",
        "collision_ffb_challenge_received_count": "",
        "collision_ffb_challenge_age_sec": "",
        "collision_ffb_challenge_recovery_reason": "",
        "collision_ffb_challenge_recovery_trigger_sec": "",
        "collision_ffb_challenge_session_id": "",
        "collision_ffb_challenge_token": "",
    }


def virtual_command_payload(command):
    """Convert one VirtualFfbCommand into the shared numeric schema."""
    risk_level = str(command.risk_level).strip().upper()
    pattern = str(command.pattern).strip().lower()
    if risk_level not in RISK_LEVEL_VALUES:
        raise ValueError(f"unsupported virtual FFB risk level: {risk_level!r}")
    if pattern not in PATTERN_VALUES:
        raise ValueError(f"unsupported virtual FFB pattern: {pattern!r}")
    magnitude = float(command.normalized_magnitude)
    if not math.isfinite(magnitude) or not 0.0 <= magnitude <= 1.0:
        raise ValueError(
            "virtual FFB magnitude must be finite and within 0..1"
        )
    return {
        "risk_level_name": risk_level,
        "risk_level": RISK_LEVEL_VALUES[risk_level],
        "pattern_name": pattern,
        "pattern": PATTERN_VALUES[pattern],
        "active": bool(command.active),
        "normalized_magnitude": magnitude,
        "reason": str(command.reason),
    }


def collision_command_qos():
    """Return the shared low-latency, non-persistent command QoS profile."""
    if QoSProfile is None:
        raise RuntimeError("ROS 2 QoS support is unavailable")
    return QoSProfile(
        history=HistoryPolicy.KEEP_LAST,
        depth=1,
        reliability=ReliabilityPolicy.BEST_EFFORT,
        durability=DurabilityPolicy.VOLATILE,
    )


def build_cadence_schedule(cadence, duration_sec, rate_hz):
    """Return the finite active schedule used by the verified probe."""
    cadence = str(cadence).strip().lower()
    if cadence not in CADENCE_NAMES:
        raise ValueError(f"unsupported collision FFB cadence: {cadence!r}")
    duration_sec = float(duration_sec)
    rate_hz = float(rate_hz)
    if (
        not math.isfinite(duration_sec)
        or duration_sec <= 0.0
        or duration_sec > CADENCE_MAX_DURATION_SEC
    ):
        raise ValueError(
            "collision FFB cadence duration must be within "
            f"(0, {CADENCE_MAX_DURATION_SEC:.1f}] seconds"
        )
    if (
        not math.isfinite(rate_hz)
        or rate_hz < CADENCE_MIN_RATE_HZ
        or rate_hz > CADENCE_MAX_RATE_HZ
    ):
        raise ValueError(
            "collision FFB cadence rate must be within "
            f"{CADENCE_MIN_RATE_HZ:.0f}..{CADENCE_MAX_RATE_HZ:.0f} Hz"
        )
    sample_count = max(1, int(round(duration_sec * rate_hz)))
    if cadence == "continuous":
        return [True] * sample_count
    pulse_count = 2 if cadence == "double" else 3
    return [
        ((index * pulse_count * 2) // sample_count) % 2 == 0
        for index in range(sample_count)
    ]


class CollisionFfbCadenceController:
    """Gate one collision alert into a finite, non-retriggering cadence."""

    def __init__(
        self,
        cadence="continuous",
        duration_sec=0.5,
        rate_hz=30.0,
        unknown_pulse_duration_sec=0.1,
        unknown_rearm_valid_sec=0.5,
        *,
        monotonic_clock=time.monotonic,
    ):
        """Validate timing and initialize the alert latch."""
        self.cadence = str(cadence).strip().lower()
        self.duration_sec = float(duration_sec)
        self.rate_hz = float(rate_hz)
        self.unknown_pulse_duration_sec = float(unknown_pulse_duration_sec)
        self.unknown_rearm_valid_sec = float(unknown_rearm_valid_sec)
        if (
            not math.isfinite(self.unknown_pulse_duration_sec)
            or self.unknown_pulse_duration_sec <= 0.0
            or self.unknown_pulse_duration_sec
            > UNKNOWN_PULSE_MAX_DURATION_SEC
        ):
            raise ValueError(
                "collision FFB UNKNOWN pulse duration must be within "
                f"(0, {UNKNOWN_PULSE_MAX_DURATION_SEC:.1f}] seconds"
            )
        if (
            not math.isfinite(self.unknown_rearm_valid_sec)
            or self.unknown_rearm_valid_sec <= 0.0
            or self.unknown_rearm_valid_sec > UNKNOWN_REARM_MAX_VALID_SEC
        ):
            raise ValueError(
                "collision FFB UNKNOWN rearm valid duration must be within "
                f"(0, {UNKNOWN_REARM_MAX_VALID_SEC:.1f}] seconds"
            )
        self.schedule = build_cadence_schedule(
            self.cadence,
            self.duration_sec,
            self.rate_hz,
        )
        self.monotonic_clock = monotonic_clock
        self.unknown_armed = True
        self.unknown_valid_since_sec = None
        self.reset()

    def reset(self):
        """Re-arm the next alert entry and cancel an active cadence."""
        self.unknown_armed = True
        self.unknown_valid_since_sec = None
        self._clear_latch()

    def _clear_latch(self):
        """Cancel the current cadence without re-arming UNKNOWN."""
        self.started_sec = None
        self.latched = False
        self.latched_family = None
        self.highest_alert_rank = 0

    def describe(self):
        """Return serializable cadence provenance."""
        return {
            "name": self.cadence,
            "duration_sec": self.duration_sec,
            "rate_hz": self.rate_hz,
            "sample_count": len(self.schedule),
            "active_sample_count": sum(self.schedule),
            "retrigger": "clear_or_critical_escalation",
            "unknown": {
                "name": "single",
                "duration_sec": self.unknown_pulse_duration_sec,
                "rearm_valid_sec": self.unknown_rearm_valid_sec,
                "retrigger": "continuous_valid_measurement_then_unknown",
            },
        }

    @staticmethod
    def _inactive(reason):
        """Return an adapter-valid CLEAR command for a cadence gap."""
        return VirtualFfbCommand("CLEAR", False, 0.0, "off", reason)

    def command(self, risk_level, policy, measurement_valid=None):
        """Return the current cadence command for one perception state."""
        base_command = policy.command(risk_level)
        level = base_command.risk_level
        now_sec = float(self.monotonic_clock())
        if not math.isfinite(now_sec):
            raise ValueError("collision FFB cadence clock must be finite")
        valid = (
            level in {"CLEAR", "PATH"}
            if measurement_valid is None
            else bool(measurement_valid)
        )
        if valid:
            if self.unknown_valid_since_sec is None:
                self.unknown_valid_since_sec = now_sec
            if (
                not self.unknown_armed
                and now_sec - self.unknown_valid_since_sec
                >= self.unknown_rearm_valid_sec
            ):
                self.unknown_armed = True
        else:
            self.unknown_valid_since_sec = None

        if level in {"CLEAR", "PATH"}:
            was_latched = self.latched
            self._clear_latch()
            if was_latched:
                return self._inactive("cadence_cancelled_by_clear")
            return base_command

        if level == "UNKNOWN":
            if not self.unknown_armed and self.latched_family != "unknown":
                return self._inactive("unknown_waiting_for_valid_rearm")
            if not self.latched or self.latched_family != "unknown":
                self.started_sec = now_sec
                self.latched = True
                self.latched_family = "unknown"
                self.highest_alert_rank = 0
                self.unknown_armed = False
            elapsed_sec = max(0.0, now_sec - self.started_sec)
            if elapsed_sec >= self.unknown_pulse_duration_sec:
                return self._inactive("unknown_pulse_complete")
            return VirtualFfbCommand(
                base_command.risk_level,
                base_command.active,
                base_command.normalized_magnitude,
                base_command.pattern,
                f"{base_command.reason}:cadence_single",
            )

        if self.cadence == "continuous":
            self._clear_latch()
            return base_command

        alert_rank = 2 if level == "CRITICAL" else 1
        if (
            not self.latched
            or self.latched_family != "hazard"
            or alert_rank > self.highest_alert_rank
        ):
            self.started_sec = now_sec
            self.latched = True
            self.latched_family = "hazard"
            self.highest_alert_rank = alert_rank

        elapsed_sec = max(0.0, now_sec - self.started_sec)
        sample_index = int(elapsed_sec * self.rate_hz)
        if sample_index >= len(self.schedule):
            return self._inactive("cadence_complete")
        if not self.schedule[sample_index]:
            return self._inactive(f"cadence_gap:{self.cadence}")
        return VirtualFfbCommand(
            base_command.risk_level,
            base_command.active,
            base_command.normalized_magnitude,
            base_command.pattern,
            f"{base_command.reason}:cadence_{self.cadence}",
        )


class CollisionFfbPublisherBridge:
    """Publish risk states while keeping ROS optional for offline tools."""

    def __init__(
        self,
        topic="/collision/ffb_command",
        source="bird_eye",
        warning_magnitude=0.25,
        critical_magnitude=0.40,
        unknown_magnitude=0.15,
        cadence="continuous",
        cadence_duration_sec=0.5,
        cadence_rate_hz=30.0,
        unknown_pulse_duration_sec=0.1,
        unknown_rearm_valid_sec=0.5,
        freshness_mode="clock",
        challenge_topic="/collision/ffb_challenge",
        challenge_max_age_sec=0.1,
        challenge_recovery_sec=0.1,
        *,
        node_name="bird_eye_collision_ffb",
        monotonic_clock=time.monotonic,
        ros_api=None,
        message_type=None,
        qos_profile=None,
        challenge_message_type=None,
        executor_factory=None,
        start_executor=True,
    ):
        """Initialize one ROS publisher without accessing any FFB device."""
        self.topic = str(topic).strip()
        self.source = str(source).strip()
        if not self.topic:
            raise ValueError("collision FFB command topic must not be empty")
        if not self.source:
            raise ValueError("collision FFB source must not be empty")
        self.freshness_mode = str(freshness_mode).strip().lower()
        if self.freshness_mode not in {"clock", "challenge"}:
            raise ValueError("freshness_mode must be clock or challenge")
        self.challenge_topic = str(challenge_topic).strip()
        self.challenge_max_age_sec = float(challenge_max_age_sec)
        self.challenge_recovery_sec = float(challenge_recovery_sec)
        if self.freshness_mode == "challenge" and (
            not self.challenge_topic
            or not math.isfinite(self.challenge_max_age_sec)
            or not 0.0 < self.challenge_max_age_sec <= CHALLENGE_MAX_AGE_SEC
            or not math.isfinite(self.challenge_recovery_sec)
            or not (
                0.0
                < self.challenge_recovery_sec
                <= CHALLENGE_MAX_AGE_SEC
            )
        ):
            raise ValueError(
                "challenge topic, max age within (0, 0.1], and recovery within "
                "(0, 0.1] seconds are required"
            )
        self.policy = VirtualFfbPolicy(
            warning_magnitude=warning_magnitude,
            critical_magnitude=critical_magnitude,
            unknown_magnitude=unknown_magnitude,
        )
        self.cadence = CollisionFfbCadenceController(
            cadence=cadence,
            duration_sec=cadence_duration_sec,
            rate_hz=cadence_rate_hz,
            unknown_pulse_duration_sec=unknown_pulse_duration_sec,
            unknown_rearm_valid_sec=unknown_rearm_valid_sec,
            monotonic_clock=monotonic_clock,
        )
        self.sequence = 0
        self.last_record = empty_publish_record(enabled=True)
        self._closed = False
        self._last_error = ""
        self._ros = ros_api if ros_api is not None else rclpy
        self._message_type = (
            message_type if message_type is not None else CollisionFfbCommand
        )
        self._challenge_type = (
            challenge_message_type
            if challenge_message_type is not None else CollisionFfbChallenge
        )
        if self._ros is None or self._message_type is None:
            raise RuntimeError(
                "ROS 2 rclpy/oit_interfaces is unavailable; build and source "
                "the FFB workspace before enabling collision FFB publishing: "
                f"{ROS_IMPORT_ERROR}"
            )
        if self.freshness_mode == "challenge" and (
            self._challenge_type is None
            or not hasattr(self._message_type(), "receiver_token")
        ):
            raise RuntimeError(
                "challenge mode requires the rebuilt oit_interfaces on both PCs"
            )

        self._latest_challenge = None
        self._challenge_received_count = 0
        self._last_used_challenge = None
        self._challenge_recovery_until_sec = None
        self._challenge_recovery_reason = ""
        self._challenge_recovery_trigger_sec = ""
        self._last_challenge_received_monotonic = None
        self._challenge_lock = threading.Lock()

        self._owns_rclpy = not self._ros.ok()
        self.node = None
        try:
            if self._owns_rclpy:
                self._ros.init(args=None)
            self.node = self._ros.create_node(node_name)
            publisher_qos = (
                qos_profile
                if qos_profile is not None
                else collision_command_qos()
            )
            self.publisher = self.node.create_publisher(
                self._message_type,
                self.topic,
                publisher_qos,
            )
            self.challenge_subscription = None
            self.executor_thread = None
            if self.freshness_mode == "challenge":
                self.challenge_subscription = self.node.create_subscription(
                    self._challenge_type,
                    self.challenge_topic,
                    self._on_challenge,
                    publisher_qos,
                )
                if start_executor:
                    factory = executor_factory or SingleThreadedExecutor
                    if factory is None:
                        raise RuntimeError(
                            "ROS 2 SingleThreadedExecutor is unavailable"
                        )
                    self.executor_thread = RosExecutorThread(
                        factory(),
                        self.node,
                        name="bird-eye-ffb-challenge-executor",
                    )
        except Exception:
            if getattr(self, "executor_thread", None) is not None:
                self.executor_thread.close()
                self.executor_thread = None
            if self.node is not None:
                self.node.destroy_node()
                self.node = None
            if self._owns_rclpy and self._ros.ok():
                self._ros.shutdown()
            raise

    def describe(self):
        """Return serializable publisher provenance for recording metadata."""
        return {
            "enabled": True,
            "topic": self.topic,
            "source": self.source,
            "freshness_mode": self.freshness_mode,
            "challenge_topic": (
                self.challenge_topic if self.freshness_mode == "challenge" else ""
            ),
            "challenge_max_age_sec": (
                self.challenge_max_age_sec
                if self.freshness_mode == "challenge"
                else None
            ),
            "challenge_recovery_sec": (
                self.challenge_recovery_sec
                if self.freshness_mode == "challenge"
                else None
            ),
            "challenge_token_use": (
                "single_use" if self.freshness_mode == "challenge" else ""
            ),
            "warning_magnitude": self.policy.warning_magnitude,
            "critical_magnitude": self.policy.critical_magnitude,
            "unknown_magnitude": self.policy.unknown_magnitude,
            "cadence": self.cadence.describe(),
            "qos": {
                "history": "keep_last",
                "depth": 1,
                "reliability": "best_effort",
                "durability": "volatile",
            },
        }

    def _on_challenge(self, message):
        session_id = int(message.session_id)
        token = int(message.token)
        if session_id > 0 and token > 0:
            received_monotonic = float(self.cadence.monotonic_clock())
            with self._challenge_lock:
                self._challenge_received_count += 1
                previous_received = self._last_challenge_received_monotonic
                self._last_challenge_received_monotonic = received_monotonic
                if (
                    previous_received is not None
                    and received_monotonic - previous_received
                    > self.challenge_max_age_sec
                ):
                    # A long callback gap means this process may be draining a
                    # DDS/executor backlog.  Wait for the newest depth-1 sample
                    # instead of returning the first delayed token immediately.
                    self._challenge_recovery_until_sec = max(
                        self._challenge_recovery_until_sec
                        or received_monotonic,
                        received_monotonic + self.challenge_recovery_sec,
                    )
                    self._challenge_recovery_reason = "callback_gap"
                    self._challenge_recovery_trigger_sec = (
                        received_monotonic - previous_received
                    )
                latest = self._latest_challenge
                if (
                    latest is not None
                    and latest[0] == session_id
                    and token <= latest[1]
                ):
                    return
                self._latest_challenge = (
                    session_id, token, received_monotonic
                )

    def _challenge_diagnostics(self, now):
        with self._challenge_lock:
            challenge = self._latest_challenge
            received_count = self._challenge_received_count
            recovery_reason = self._challenge_recovery_reason
            recovery_trigger_sec = self._challenge_recovery_trigger_sec
        age_sec = ""
        session_id = ""
        token = ""
        if challenge is not None:
            session_id, token, received_monotonic = challenge
            age_sec = float(now) - received_monotonic
        return challenge, {
            "collision_ffb_challenge_received_count": received_count,
            "collision_ffb_challenge_age_sec": age_sec,
            "collision_ffb_challenge_recovery_reason": recovery_reason,
            "collision_ffb_challenge_recovery_trigger_sec": (
                recovery_trigger_sec
            ),
            "collision_ffb_challenge_session_id": session_id,
            "collision_ffb_challenge_token": token,
        }

    def publish_risk(
        self,
        risk_level,
        *,
        measurement_valid=None,
        direction=0,
    ):
        """Map and publish one risk state, returning its recording fields."""
        if self._closed:
            raise RuntimeError("collision FFB publisher is closed")
        if self.sequence > UINT64_MAX:
            raise RuntimeError("collision FFB sequence exhausted uint64 range")
        raw_direction = direction
        if isinstance(raw_direction, bool):
            raise ValueError(
                "collision FFB direction must be -1, 0, or +1"
            )
        try:
            direction = int(raw_direction)
        except (TypeError, ValueError) as error:
            raise ValueError(
                "collision FFB direction must be -1, 0, or +1"
            ) from error
        if direction != raw_direction or direction not in (-1, 0, 1):
            raise ValueError(
                "collision FFB direction must be -1, 0, or +1"
            )

        challenge = None
        challenge_error = ""
        challenge_diagnostics = {}
        challenge_available = True
        if self.freshness_mode == "challenge":
            if self.executor_thread is not None:
                try:
                    self.executor_thread.raise_if_failed()
                except Exception as error:
                    with self._challenge_lock:
                        self._latest_challenge = None
                    error_text = (
                        f"challenge_receive_error:{type(error).__name__}:{error}"
                    )
                    if error_text != self._last_error:
                        print(f"[WARN] {error_text}")
                    self._last_error = error_text
                    challenge_error = error_text
            now = float(self.cadence.monotonic_clock())
            challenge, challenge_diagnostics = self._challenge_diagnostics(now)
            age_sec = challenge_diagnostics[
                "collision_ffb_challenge_age_sec"
            ]
            recent = (
                challenge is not None
                and age_sec != ""
                and 0.0 <= age_sec <= self.challenge_max_age_sec
            )
            if not recent:
                if challenge is not None and age_sec != "":
                    with self._challenge_lock:
                        self._challenge_recovery_until_sec = max(
                            self._challenge_recovery_until_sec or now,
                            now + self.challenge_recovery_sec,
                        )
                        if self._challenge_recovery_reason != "callback_gap":
                            self._challenge_recovery_reason = "sender_age"
                            self._challenge_recovery_trigger_sec = age_sec
                        challenge_diagnostics[
                            "collision_ffb_challenge_recovery_reason"
                        ] = self._challenge_recovery_reason
                        challenge_diagnostics[
                            "collision_ffb_challenge_recovery_trigger_sec"
                        ] = self._challenge_recovery_trigger_sec
                challenge_available = False
                if not challenge_error:
                    challenge_error = "no_recent_receiver_challenge"
            with self._challenge_lock:
                recovery_until = self._challenge_recovery_until_sec
            if recent and recovery_until is not None and now < recovery_until:
                challenge_available = False
                challenge_error = "receiver_challenge_recovery_cooldown"
            elif recent and challenge[:2] == self._last_used_challenge:
                challenge_available = False
                challenge_error = "receiver_challenge_already_used"
            elif recent:
                with self._challenge_lock:
                    self._challenge_recovery_until_sec = None
                    self._challenge_recovery_reason = ""
                    self._challenge_recovery_trigger_sec = ""

        risk_name = str(risk_level or "CLEAR").strip().upper()
        if (
            self.freshness_mode == "challenge"
            and not challenge_available
            and not self.cadence.latched
            and risk_name not in {"CLEAR", "PATH"}
        ):
            # Do not start a finite alert while delivery is unavailable.  Once
            # any part has started, however, elapsed time continues so a link
            # interruption cannot restart or lengthen the pattern.
            virtual_command = self.policy.command(risk_name)
        else:
            virtual_command = self.cadence.command(
                risk_name,
                self.policy,
                measurement_valid=measurement_valid,
            )
        payload = virtual_command_payload(virtual_command)
        directional_pattern = payload["pattern_name"] in {
            "steady",
            "steady_hold",
        }
        effective_direction = (
            direction if payload["active"] and directional_pattern else 0
        )
        sequence = self.sequence
        self.sequence += 1
        record = {
            "collision_ffb_sequence": sequence,
            "collision_ffb_publish_enabled": 1,
            "collision_ffb_publish_success": 0,
            "collision_ffb_risk_level": payload["risk_level_name"],
            "collision_ffb_active": 1 if payload["active"] else 0,
            "collision_ffb_requested_magnitude": payload[
                "normalized_magnitude"
            ],
            "collision_ffb_pattern": payload["pattern_name"],
            "collision_ffb_direction": effective_direction,
            "collision_ffb_gradient_raw": 0.0,
            "collision_ffb_gradient_normalized": 0.0,
            "collision_ffb_gradient_filtered": 0.0,
            "collision_ffb_gradient_reason": "",
            "collision_ffb_reason": payload["reason"],
            "collision_ffb_publish_error": "",
            "collision_ffb_challenge_received_count": "",
            "collision_ffb_challenge_age_sec": "",
            "collision_ffb_challenge_recovery_reason": "",
            "collision_ffb_challenge_recovery_trigger_sec": "",
            "collision_ffb_challenge_session_id": "",
            "collision_ffb_challenge_token": "",
        }
        if self.freshness_mode == "challenge":
            record.update(challenge_diagnostics)
            if not challenge_available:
                record.update(
                    collision_ffb_active=0,
                    collision_ffb_requested_magnitude=0.0,
                    collision_ffb_direction=0,
                    collision_ffb_reason="challenge_unavailable",
                    collision_ffb_publish_error=challenge_error,
                )
                self.last_record = record
                return dict(record)
        try:
            message = self._message_type()
            message.header.stamp = self.node.get_clock().now().to_msg()
            message.sequence = sequence
            message.source = self.source
            message.risk_level = payload["risk_level"]
            message.pattern = payload["pattern"]
            message.active = payload["active"]
            message.normalized_magnitude = payload["normalized_magnitude"]
            message.direction = effective_direction
            message.reason = payload["reason"]
            if self.freshness_mode == "challenge":
                message.receiver_session_id = challenge[0]
                message.receiver_token = challenge[1]
                # Treat every receiver challenge as a nonce.  Mark it consumed
                # before publish because a local publish exception cannot prove
                # that no bytes reached DDS or the receiver.
                self._last_used_challenge = challenge[:2]
            self.publisher.publish(message)
            record["collision_ffb_publish_success"] = 1
            self._last_error = ""
        except Exception as error:
            error_text = f"{type(error).__name__}: {error}"
            record["collision_ffb_publish_error"] = error_text
            if error_text != self._last_error:
                print(f"[WARN] Collision FFB publish failed: {error_text}")
            self._last_error = error_text
        self.last_record = record
        return dict(record)

    def close(self):
        """Publish CLEAR once, then release only resources owned here."""
        if self._closed:
            return
        try:
            if self.node is not None:
                self.publish_risk("CLEAR")
        finally:
            self._closed = True
            if self.executor_thread is not None:
                self.executor_thread.close()
                self.executor_thread = None
            if self.node is not None:
                self.node.destroy_node()
                self.node = None
            if self._owns_rclpy and self._ros.ok():
                self._ros.shutdown()
