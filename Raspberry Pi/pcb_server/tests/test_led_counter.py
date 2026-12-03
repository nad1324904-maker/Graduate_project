"""Symbolic temporal tests plus real-photo negative calibration checks.

These tests do not simulate PCB photos or claim validation of a powered LED.
"""
import hashlib
from pathlib import Path
import unittest

import cv2
import numpy as np

from led_counter.check_led_counter import (
    PATTERNS, SequenceTracker, calibration, decode_levels, rotate,
    segment_levels, validate_config,
)


ROOT = Path(__file__).resolve().parents[1]


class SequenceTests(unittest.TestCase):
    def feed(self, tracker, digits, frames_per_digit=15):
        for index, digit in enumerate(d for d in digits for _ in range(frames_per_digit)):
            tracker.update(index/30, digit)
            if tracker.status in ("PASS", "FAIL", "UNKNOWN"):
                break
        return tracker

    def test_complete_loop_passes(self):
        tracker = self.feed(SequenceTracker(), list(range(10))+[0])
        self.assertEqual(tracker.status, "PASS")
        self.assertEqual([e["digit"] for e in tracker.events], list(range(10))+[0])

    def test_missing_digit_fails(self):
        tracker = self.feed(SequenceTracker(), [0, 1, 3])
        self.assertEqual(tracker.status, "FAIL")
        self.assertIn("expected_2_got_3", tracker.reason)

    def test_wrong_order_fails(self):
        tracker = self.feed(SequenceTracker(), [0, 1, 2, 1])
        self.assertEqual(tracker.status, "FAIL")

    def test_stuck_digit_fails(self):
        tracker = self.feed(SequenceTracker(), [0]*3)
        self.assertEqual(tracker.status, "FAIL")
        self.assertIn("held_too_long", tracker.reason)

    def test_fast_clock_fails(self):
        tracker = self.feed(SequenceTracker(), [0, 1], frames_per_digit=5)
        self.assertEqual(tracker.status, "FAIL")
        self.assertIn("wrong_duration", tracker.reason)

    def test_only_zero_to_nine_is_incomplete(self):
        tracker = self.feed(SequenceTracker(), list(range(10)))
        tracker.finish("UNKNOWN", "eof")
        self.assertEqual(tracker.status, "UNKNOWN")

    def test_no_zero_is_not_circuit_failure(self):
        tracker = self.feed(SequenceTracker(), [1]*8)
        self.assertEqual(tracker.status, "UNKNOWN")
        self.assertIn("zero_not_observed", tracker.reason)

    # any_start (30/11/2026): kiem tra chuc nang bat dau tu so bat ky.
    def test_any_start_full_cycle_passes(self):
        cycle = [3, 4, 5, 6, 7, 8, 9, 0, 1, 2, 3]
        tracker = self.feed(SequenceTracker(any_start=True), cycle)
        self.assertEqual(tracker.status, "PASS")
        self.assertEqual(tracker.reason, "observed_full_cycle_from_3")
        self.assertEqual([e["digit"] for e in tracker.events], cycle)

    def test_any_start_first_digit_seen_midway_is_not_too_short(self):
        # So dau chi thay 4 khung (0,13 s) vi camera bat dau xem giua chung -> khong FAIL.
        digits = [7]*4 + [d for d in [8, 9, 0, 1, 2, 3, 4, 5, 6, 7] for _ in range(15)]
        tracker = SequenceTracker(any_start=True)
        for index, digit in enumerate(digits):
            tracker.update(index/30, digit)
            if tracker.status in ("PASS", "FAIL", "UNKNOWN"):
                break
        self.assertEqual(tracker.status, "PASS")

    def test_any_start_still_checks_order_and_later_durations(self):
        skipped = self.feed(SequenceTracker(any_start=True), [5, 7])
        self.assertEqual(skipped.status, "FAIL")
        self.assertIn("expected_6_got_7", skipped.reason)
        fast = self.feed(SequenceTracker(any_start=True), [4, 5, 6], frames_per_digit=5)
        self.assertEqual(fast.status, "FAIL")
        self.assertIn("wrong_duration_digit_5", fast.reason)
        stuck = self.feed(SequenceTracker(any_start=True), [6]*3)
        self.assertIn("held_too_long", stuck.reason)

    def test_any_start_blank_display_is_unknown(self):
        tracker = SequenceTracker(any_start=True)
        for index in range(150):
            tracker.update(index/30, None)
        self.assertEqual((tracker.status, tracker.reason), ("UNKNOWN", "no_stable_digit_in_start_window"))

    def test_power_on_after_one_second_of_blank_is_allowed(self):
        tracker = self.feed(SequenceTracker(), [None, None]+list(range(10))+[0])
        self.assertEqual(tracker.status, "PASS")

    def test_never_powered_on_ends_unknown(self):
        tracker = self.feed(SequenceTracker(), [None]*8)
        self.assertEqual(tracker.status, "UNKNOWN")
        self.assertEqual(tracker.reason, "zero_not_observed_in_start_window")

    def test_capture_gap_is_unknown(self):
        tracker = self.feed(SequenceTracker(), [0])
        tracker.update(1.0, 2)
        self.assertEqual(tracker.status, "UNKNOWN")
        self.assertEqual(tracker.reason, "capture_gap_too_long")

    def test_blurry_or_invalid_observations_are_unknown(self):
        tracker = self.feed(SequenceTracker(), [0, None])
        self.assertEqual(tracker.status, "UNKNOWN")
        self.assertIn("unreadable", tracker.reason)

    def test_one_bad_frame_does_not_create_transition(self):
        tracker = SequenceTracker()
        observations = [d for d in list(range(10))+[0] for _ in range(15)]
        observations[20] = 8
        for i, digit in enumerate(observations):
            tracker.update(i/30, digit)
        self.assertEqual(tracker.status, "PASS")

    def test_duplicate_timestamp_rejected(self):
        tracker = SequenceTracker()
        tracker.update(0, 0)
        tracker.update(0, 0)
        self.assertEqual(tracker.status, "UNKNOWN")

    def test_pass_is_terminal(self):
        tracker = self.feed(SequenceTracker(), list(range(10))+[0])
        tracker.update(100, None)
        self.assertEqual(tracker.status, "PASS")


class ReaderTests(unittest.TestCase):
    def setUp(self):
        # Numeric sensor-level vectors test decoding logic, not fabricated photos.
        self.cfg = dict(version=1, rotation_cw=0, frame_size=[1920, 1080],
                        roi=[0, 0, 100, 160], min_gap=15, segment_order="abcdefg",
                        off_levels=[20]*7, on_levels=[120]*7)

    def test_all_ten_patterns(self):
        validate_config(self.cfg)
        for bits, expected in PATTERNS.items():
            levels = [20+100*b for b in bits]
            digit, reason, _ = decode_levels(levels, self.cfg)
            self.assertEqual((digit, reason), (expected, "digit"))

    def test_reflected_off_segments_are_blank(self):
        digit, reason, _ = decode_levels([20]*7, self.cfg)
        self.assertIsNone(digit)
        self.assertEqual(reason, "blank")

    def test_ambiguous_and_glare_are_not_digits(self):
        self.assertEqual(decode_levels([70]*7, self.cfg)[1], "ambiguous_segments")
        self.assertEqual(decode_levels([255]*7, self.cfg)[1], "brightness_out_of_calibration")

    def test_corrupt_calibration_rejected(self):
        self.cfg["on_levels"] = [20]*7
        with self.assertRaises(ValueError):
            validate_config(self.cfg)

    def test_real_unpowered_photo_cannot_calibrate_itself_as_eight(self):
        path = ROOT / "ffi" / "legacy" / "board_usb_ok.jpg"
        if not path.exists():
            self.skipTest("Real USB reference photo unavailable")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        image = cv2.imread(str(path))
        # The whole digit location after 90-degree CCW rotation.
        levels = segment_levels(rotate(image, 270), [447, 395, 158, 225])
        self.assertTrue(np.isfinite(levels).all())
        with self.assertRaises(ValueError):
            calibration(image, image, [447, 395, 158, 225], 270)
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), digest)

    def test_real_photo_roi_bounds_rejected(self):
        path = ROOT / "ffi" / "legacy" / "board_usb_ok.jpg"
        if not path.exists():
            self.skipTest("Real USB reference photo unavailable")
        with self.assertRaises(ValueError):
            segment_levels(cv2.imread(str(path)), [9999, 9999, 100, 160])


if __name__ == "__main__":
    unittest.main()
