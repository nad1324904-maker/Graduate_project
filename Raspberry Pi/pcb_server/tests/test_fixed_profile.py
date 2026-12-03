"""Hoi quy profile co dinh (27/11/2026): ffi/datasets/2026-11-27_fixed, den + camera + phoi sang da chot.

Tap phat trien: ref_01, ok_01-05, u1/u2/ds1_nguoc_01-02, thieu_*_01 (anh thieu duy nhat).
Tap kiem tra cuoi (khong dung de chinh nguong): ok_06-09, u1/u2/ds1_nguoc_03.
Test tu bo qua neu thieu anh (ffi/datasets/2026-11-27_fixed chua dua vao git).
"""
from pathlib import Path
import json
import unittest

import cv2

from inspection_pipeline.camera import rotate_capture
from inspection_pipeline.engine import inspect_assembly
from inspection_pipeline.run import AssemblyInspector

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ffi" / "datasets" / "2026-11-27_fixed"
CONFIG = DATA / "config_fixed_DRAFT.json"
MISSING = "thieu_r1_r2_r3_r4_r5_r6_r7_r8_r9_01"


@unittest.skipUnless(CONFIG.is_file(), "thieu bo du lieu co dinh")
class FixedProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        rot = cls.cfg["capture_rotation"]
        cls.ref = rotate_capture(cv2.imread(str(ROOT / cls.cfg["reference"])), rot)
        cls.r = {}
        for path in sorted(DATA.glob("*.jpg")):
            image = rotate_capture(cv2.imread(str(path)), rot)
            cls.r[path.stem] = inspect_assembly(image, AssemblyInspector(cls.ref, cls.cfg))

    def names(self, prefix):
        return [n for n in self.r if n.startswith(prefix)]

    def test_correct_boards_pass(self):
        for name in self.names("ok_") + ["ref_01"]:
            with self.subTest(image=name):
                self.assertEqual(self.r[name]["status"], "PASS", self.r[name]["errors"])

    def test_u1_reversed_detected(self):
        for name in self.names("u1_nguoc_"):
            with self.subTest(image=name):
                self.assertEqual(self.r[name]["status"], "FAIL")
                self.assertIn("REVERSED_COMPONENT:U1", self.r[name]["errors"])

    def test_ds1_reversed_detected(self):
        for name in self.names("ds1_nguoc_"):
            with self.subTest(image=name):
                self.assertIn("REVERSED_COMPONENT:DS1", self.r[name]["errors"])

    def test_u2_reversed_never_pass(self):
        # U2 nguoc hien chi ra UNKNOWN (chua chung minh duoc 'reversed').
        for name in self.names("u2_nguoc_"):
            with self.subTest(image=name):
                self.assertNotEqual(self.r[name]["status"], "PASS")
                orient = self.r[name]["stages"]["orientation"]["details"]["results"]
                self.assertNotEqual({o["name"]: o["state"] for o in orient}["U2"], "ok")

    def test_all_resistors_missing(self):
        result = self.r[MISSING]
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(set(result["errors"]), {f"MISSING_COMPONENT:R{i}" for i in range(1, 10)})


if __name__ == "__main__":
    unittest.main()
