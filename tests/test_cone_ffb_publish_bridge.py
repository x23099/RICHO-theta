"""Cone FFB publish bridge tests; no ROS, G923 or camera."""
import argparse
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from cone_ffb_publish_bridge import ConeFfbPublishBridge  # noqa: E402
from driver_cone_ffb_intent_log import (  # noqa: E402
    add_cone_intent_arguments, recorder_from_args)


class FakePublisher:
    def __init__(self, success=True):
        self.calls = []
        self.success = success

    def __call__(self, risk_level, *, direction=0, measurement_valid=None):
        self.calls.append((risk_level, direction, measurement_valid))
        active = risk_level in ('WARNING', 'CRITICAL')
        return dict(
            collision_ffb_risk_level=risk_level,
            collision_ffb_direction=direction if active else 0,
            collision_ffb_active=1 if active else 0,
            collision_ffb_requested_magnitude=0.25 if active else 0.0,
            collision_ffb_publish_success=1 if self.success else 0,
            collision_ffb_reason='synthetic',
            collision_ffb_publish_error='' if self.success else 'boom',
        )


def alert(risk='CRITICAL', direction=-1, confirmed=True):
    return dict(risk_level=risk, direction=direction, confirmed=confirmed,
                left_m=0.2, forward_m=0.9)


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.publisher = FakePublisher()
        self.unit = ConeFfbPublishBridge(self.publisher, hold_sec=0.5,
                                         stale_sec=0.9)

    def test_without_a_motion_result_it_publishes_clear(self):
        record = self.unit.publish(now=0.0)
        self.assertEqual(self.publisher.calls, [('CLEAR', 0, True)])
        self.assertEqual(record['published_risk_level'], 'CLEAR')
        self.assertEqual(record['published_active'], 0)
        self.assertFalse(record['hold_active'])

    def test_confirmed_alert_publishes_direction_and_magnitude(self):
        self.unit.update(alert(), now=1.0)
        record = self.unit.publish(now=1.0)
        self.assertEqual(self.publisher.calls[-1], ('CRITICAL', -1, True))
        self.assertEqual(record['published_direction'], -1)
        self.assertEqual(record['published_magnitude'], 0.25)
        self.assertTrue(record['publish_success'])
        self.assertFalse(record['hold_active'])

    def test_unconfirmed_or_centered_intent_stays_clear(self):
        self.unit.update(alert(confirmed=False), now=1.0)
        self.assertEqual(self.unit.publish(now=1.0)['published_risk_level'], 'CLEAR')
        self.unit.update(alert(direction=0, confirmed=False), now=1.1)
        self.assertEqual(self.unit.publish(now=1.1)['published_risk_level'], 'CLEAR')
        self.unit.update(alert(risk='PATH'), now=1.2)
        self.assertEqual(self.unit.publish(now=1.2)['published_risk_level'], 'CLEAR')

    def test_alert_survives_a_brief_clear_until_the_hold_expires(self):
        self.unit.update(alert(), now=1.0)
        self.unit.publish(now=1.0)
        # A clear intent 0.2 s later must not drop the force immediately.
        self.unit.update(dict(risk_level='CLEAR', direction=0, confirmed=False),
                         now=1.2)
        held = self.unit.publish(now=1.2)
        self.assertEqual(held['published_risk_level'], 'CRITICAL')
        self.assertTrue(held['hold_active'])
        still = self.unit.publish(now=1.45)
        self.assertEqual(still['published_risk_level'], 'CRITICAL')
        released = self.unit.publish(now=1.51)
        self.assertEqual(released['published_risk_level'], 'CLEAR')
        self.assertFalse(released['hold_active'])
        self.assertEqual(self.unit.hold_publishes, 2)

    def test_hold_expires_without_a_new_result(self):
        self.unit.update(alert(), now=1.0)
        for step in range(0, 6):
            self.unit.publish(now=1.0 + step * 0.05)
        self.assertEqual(self.unit.publish(now=1.55)['published_risk_level'], 'CLEAR')

    def test_frozen_motion_results_release_despite_a_live_alert(self):
        self.unit.update(alert(), now=1.0)
        self.assertEqual(self.unit.publish(now=1.0)['published_risk_level'], 'CRITICAL')
        self.assertEqual(self.unit.publish(now=1.95)['published_risk_level'], 'CLEAR')

    def test_publish_errors_are_reported_not_raised(self):
        failing = FakePublisher(success=False)
        unit = ConeFfbPublishBridge(failing)
        unit.update(alert(), now=1.0)
        record = unit.publish(now=1.0)
        self.assertFalse(record['publish_success'])
        self.assertEqual(record['publish_error'], 'boom')

    def test_vibration_mode_publishes_the_same_confirmed_alert_without_direction(self):
        unit = ConeFfbPublishBridge(self.publisher, direction_enabled=False)
        # The side alert still needs the confirmed gate ...
        unit.update(dict(risk_level='WARNING', direction=1, confirmed=False), now=1.0)
        self.assertEqual(unit.publish(now=1.0)['published_risk_level'], 'CLEAR')
        # ... but the published direction is 0 so the adapter picks the periodic effect.
        unit.update(dict(risk_level='WARNING', direction=1, confirmed=True), now=1.1)
        record = unit.publish(now=1.1)
        self.assertEqual(self.publisher.calls[-1], ('WARNING', 0, True))
        self.assertEqual(record['published_risk_level'], 'WARNING')
        self.assertEqual(record['published_direction'], 0)
        self.assertFalse(record['hold_active'])
        unit.update(dict(risk_level='CRITICAL', direction=-1, confirmed=True), now=1.2)
        record = unit.publish(now=1.2)
        self.assertEqual(self.publisher.calls[-1], ('CRITICAL', 0, True))
        self.assertEqual(record['published_direction'], 0)

    def test_vibration_mode_holds_the_alert_then_releases(self):
        unit = ConeFfbPublishBridge(self.publisher, hold_sec=0.5,
                                    stale_sec=0.9, direction_enabled=False)
        unit.update(dict(risk_level='WARNING', direction=-1, confirmed=True), now=1.0)
        unit.update(dict(risk_level='CLEAR', direction=0, confirmed=False), now=1.2)
        held = unit.publish(now=1.2)
        self.assertEqual(held['published_risk_level'], 'WARNING')
        self.assertTrue(held['hold_active'])
        released = unit.publish(now=1.51)
        self.assertEqual(released['published_risk_level'], 'CLEAR')

    def test_vibration_mode_stays_clear_for_inactive_and_invalid(self):
        unit = ConeFfbPublishBridge(self.publisher, direction_enabled=False)
        for risk in ('CLEAR', 'PATH', None):
            unit.update(dict(risk_level=risk, direction=0, confirmed=False), now=1.0)
            self.assertEqual(unit.publish(now=1.0)['published_risk_level'], 'CLEAR')

    def test_rejects_invalid_tuning_and_bad_callable(self):
        with self.assertRaises(ValueError):
            ConeFfbPublishBridge(None)
        with self.assertRaises(ValueError):
            ConeFfbPublishBridge(self.publisher, hold_sec=-0.1)
        with self.assertRaises(ValueError):
            ConeFfbPublishBridge(self.publisher, stale_sec=float('nan'))


class ArgumentTests(unittest.TestCase):
    def parse(self, *argv):
        parser = argparse.ArgumentParser()
        add_cone_intent_arguments(parser)
        return parser.parse_args(argv)

    def test_publish_requires_the_intent_directory(self):
        with self.assertRaises(ValueError):
            recorder_from_args(self.parse('--cone-ffb-publish'))


if __name__ == '__main__':
    unittest.main()
