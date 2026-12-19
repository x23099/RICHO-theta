"""Publish cone FFB intents through the collision FFB pipeline.

The cone path has no risk hysteresis like the blue box
(``CollisionRiskHysteresis``); cone detections drop out for short intervals and
the three-same-side gate (``driver_cone_ffb_intent.SideGate``) withholds the
direction during disagreement.  This bridge therefore

* starts the force only for a confirmed WARNING/CRITICAL direction alert; in
  vibration mode (``direction_enabled=False``) the same confirmed alert is
  published with direction 0, so the adapter plays the periodic vibration
  for the whole alert instead of the constant directional force,
* keeps the last alert for ``hold_sec`` after the intent clears (the same
  0.5 s idea as ``blue_collision_warning_clear_frames=15``),
* releases after ``stale_sec`` without a new motion result (frozen video), and
* republishes at UI cadence, because the adapter watchdog needs a command
  within 0.1 s.

No ROS import: ``publish`` is ``CollisionFfbPublisherBridge.publish_risk``.
"""
import math
import time

ALERT_LEVELS = ("WARNING", "CRITICAL")


def _level(value):
    return str(value or "").strip().upper()


class ConeFfbPublishBridge:
    def __init__(self, publish, *, hold_sec=0.5, stale_sec=0.5,
                 direction_enabled=True, clock=time.monotonic):
        if not callable(publish):
            raise ValueError("publish callable required")
        for name, value in (("hold_sec", hold_sec), ("stale_sec", stale_sec)):
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be a finite non-negative number")
        self._publish = publish
        self.hold_sec = float(hold_sec)
        self.stale_sec = float(stale_sec)
        self.direction_enabled = bool(direction_enabled)
        self.clock = clock
        self.alert = None            # (risk_level, direction) kept through the hold
        self.live = False            # last distinct intent was a confirmed alert
        self.hold_until_sec = None
        self.last_result_sec = None
        self.last_publish = None
        self.hold_publishes = 0

    def reset(self):
        self.alert = None
        self.live = False
        self.hold_until_sec = None
        self.last_result_sec = None

    def update(self, record, now=None):
        """Feed one *distinct* motion result (intent log record)."""
        now = float(self.clock() if now is None else now)
        if not math.isfinite(now):
            return
        self.last_result_sec = now
        risk = _level(record.get("risk_level"))
        direction = record.get("direction")
        confirmed = bool(record.get("confirmed"))
        # Same confirmed side alert in both modes; vibration mode forces the
        # published direction to 0 so the adapter chooses the periodic effect.
        alert = (confirmed and direction in (-1, 1)
                 and risk in ALERT_LEVELS)
        alert_direction = int(direction) if (alert and self.direction_enabled) else 0
        if alert:
            self.alert = (risk, alert_direction)
            self.live = True
            self.hold_until_sec = now + self.hold_sec
        else:
            self.live = False
            if self.hold_until_sec is None or now > self.hold_until_sec:
                self.alert = None

    def publish(self, now=None):
        """Publish the current state; safe to call at UI cadence."""
        now = float(self.clock() if now is None else now)
        stale = (self.last_result_sec is None
                 or now - self.last_result_sec > self.stale_sec)
        holding = (not stale and self.alert is not None
                   and not self.live
                   and self.hold_until_sec is not None
                   and now <= self.hold_until_sec)
        active = (not stale and self.alert is not None
                  and self.hold_until_sec is not None
                  and now <= self.hold_until_sec)

        if active:
            risk, direction = self.alert
            value = self._publish(risk, direction=direction, measurement_valid=True)
        else:
            self.alert = None
            self.live = False
            value = self._publish("CLEAR", direction=0, measurement_valid=True)

        record = dict(
            published_to_ros=True,
            published_risk_level=str(value.get("collision_ffb_risk_level", "CLEAR")),
            published_direction=int(value.get("collision_ffb_direction", 0) or 0),
            published_active=int(value.get("collision_ffb_active", 0) or 0),
            published_magnitude=value.get("collision_ffb_requested_magnitude", 0.0),
            publish_success=bool(value.get("collision_ffb_publish_success", 0)),
            publish_reason=str(value.get("collision_ffb_reason", "")),
            publish_error=str(value.get("collision_ffb_publish_error", "")),
            hold_active=bool(holding),
        )
        if holding:
            self.hold_publishes += 1
        self.last_publish = record
        return record
