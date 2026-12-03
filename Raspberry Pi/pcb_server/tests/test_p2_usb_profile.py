"""Hoi quy P2 (23/11/2026): profile USB khay den, den LED trang.

Tap phat trien (dung de chon nguong, KHONG phai tap kiem chung doc lap):
  ffi/legacy/usb_trials_2026-11/111.jpg  anh goc, nguoi dung xac nhan dung 100%
  13, 123, 1, done, usb_done, check_align_1, raw  -> bo dung chieu, du linh kien
  2, led_oke                                      -> U1, U2, DS1 lap nguoc
Anh that thao dien tro (setup cu): ffi/legacy/new_background_20261110/missing.
Test tu bo qua neu thieu anh (ffi/legacy/usb_trials_2026-11 chua dua vao git).
"""
from pathlib import Path
import json
import unittest

import cv2

from inspection_pipeline.engine import inspect_assembly
from inspection_pipeline.run import AssemblyInspector
from core.locate_components import find_board_dark_tray

ROOT = Path(__file__).resolve().parents[1]
USB = ROOT / "ffi" / "legacy" / "usb_trials_2026-11"
CONFIG = USB / "config_111_180_P2_DRAFT.json"
CORRECT = ("111", "13", "123", "1", "done", "usb_done", "check_align_1", "raw")
REVERSED = ("2", "led_oke")


def _usb(name):
    image = cv2.imread(str(USB / f"{name}.jpg"))
    return None if image is None else cv2.rotate(image, cv2.ROTATE_180)


@unittest.skipUnless(CONFIG.is_file(), "thieu config nhap P2 / anh profile USB")
class UsbProfileP2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.ref = cv2.rotate(cv2.imread(str(ROOT / cls.cfg["reference"])), cv2.ROTATE_180)
        cls.results = {}
        for name in CORRECT + REVERSED:
            image = _usb(name)
            if image is not None:
                cls.results[name] = inspect_assembly(image, AssemblyInspector(cls.ref, cls.cfg))

    def test_dark_tray_finds_whole_board(self):
        for name in CORRECT + REVERSED:
            with self.subTest(image=name):
                _, hull = find_board_dark_tray(_usb(name))
                (_, (w, h), _) = cv2.minAreaRect(hull)
                self.assertGreater(min(w, h), 780)
                self.assertLess(max(w, h), 920)

    def test_correct_boards_never_fail(self):
        for name in CORRECT:
            with self.subTest(image=name):
                result = self.results[name]
                self.assertIn(result["status"], ("PASS", "UNKNOWN"), result["errors"])
                self.assertFalse([e for e in result["errors"] if e.startswith("MISSING_COMPONENT")])

    def test_correct_boards_mostly_pass(self):
        passed = [n for n in CORRECT if self.results[n]["status"] == "PASS"]
        # 29/11/2026: tach bo thu lai voi nhan lon (anh TCP that) lam done.jpg doi PASS -> UNKNOWN
        # (U2 end_marks sat nguong; huong an toan). Profile nay da thay bang dataset_fixed_dot.
        self.assertGreaterEqual(len(passed), 6, passed)

    def test_reversed_ics_never_read_ok(self):
        for name in REVERSED:
            orientation = self.results[name]["stages"].get("orientation", {})
            for r in orientation.get("details", {}).get("results", []):
                with self.subTest(image=name, component=r["name"]):
                    self.assertNotEqual(r["state"], "ok")
            with self.subTest(image=name):
                self.assertNotEqual(self.results[name]["status"], "PASS")

    def test_reversed_led_detected_when_presence_passes(self):
        orientation = self.results["led_oke"]["stages"]["orientation"]["details"]["results"]
        self.assertEqual({r["name"]: r["state"] for r in orientation}["DS1"], "reversed")


@unittest.skipUnless((ROOT / "ffi" / "legacy" / "new_background_20261110" / "missing").is_dir(), "thieu anh thao tro")
class EdgeDensityRealMissingTests(unittest.TestCase):
    def test_edge_density_flags_exactly_removed_resistors(self):
        cfg = json.loads((ROOT / "inspection_pipeline" / "config_raw.json").read_text(encoding="utf-8"))
        cfg["presence_mode"] = "edge_density"
        ref = cv2.rotate(cv2.imread(str(ROOT / cfg["reference"])), cv2.ROTATE_90_CLOCKWISE)
        folder = ROOT / "ffi" / "legacy" / "new_background_20261110"

        def presence(path):
            image = cv2.rotate(cv2.imread(str(path)), cv2.ROTATE_90_CLOCKWISE)
            return AssemblyInspector(ref, cfg).presence(image)

        for i in range(1, 6):
            with self.subTest(full_board=i):
                self.assertEqual(presence(folder / "raw_matched_orientation" / f"normal_{i}.jpg").state, "pass")
        expected = {f"MISSING_COMPONENT:R{i}" for i in range(1, 10)}
        for i in range(1, 4):
            with self.subTest(missing=i):
                result = presence(folder / "missing" / f"all_resistors_missing_{i}.jpg")
                self.assertEqual(result.state, "fail")
                self.assertEqual(set(result.errors), expected)


if __name__ == "__main__":
    unittest.main()
