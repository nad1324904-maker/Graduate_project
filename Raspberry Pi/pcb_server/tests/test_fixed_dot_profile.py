"""Hoi quy profile co dinh + cham trang U2 (27/11/2026): ffi/datasets/2026-11-27_fixed_dot.

Nhan trong bo anh: '6' = bo dung (nguoi dung dat nhan nham), 'u_nguoc_01' = U2 nguoc
(ghi chu 'q'). ref_01 bi toi (camera vua khoi dong lai) nen anh goc la 6_01.
6_02 va ds1_nguoc_02 co bong che phia tren bo -> R4/R5 chua chac (UNKNOWN).
Test tu bo qua neu thieu anh.
"""
from pathlib import Path
import json
import unittest

import cv2

from inspection_pipeline.camera import rotate_capture
from inspection_pipeline.engine import inspect_assembly
from inspection_pipeline.run import AssemblyInspector

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ffi" / "datasets" / "2026-11-27_fixed_dot"
CONFIG = DATA / "config_dot_DRAFT.json"
SHADOWED = {"6_02", "ds1_nguoc_02"}


@unittest.skipUnless(CONFIG.is_file(), "thieu bo du lieu cham trang")
class FixedDotProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        rot = cls.cfg["capture_rotation"]
        cls.ref = rotate_capture(cv2.imread(str(ROOT / cls.cfg["reference"])), rot)
        cls.r = {p.stem: inspect_assembly(rotate_capture(cv2.imread(str(p)), rot), AssemblyInspector(cls.ref, cls.cfg))
                 for p in sorted(DATA.glob("*.jpg"))}

    def orient(self, name):
        return {o["name"]: o["state"] for o in self.r[name]["stages"]["orientation"]["details"]["results"]}

    def test_correct_boards(self):
        for name in [n for n in self.r if n.startswith("6_")]:
            with self.subTest(image=name):
                expected = ("UNKNOWN",) if name in SHADOWED else ("PASS",)
                self.assertIn(self.r[name]["status"], expected, self.r[name]["errors"])

    def test_u2_reversed_detected_by_white_mark(self):
        for name in [n for n in self.r if n.startswith(("u2_nguoc_", "u_nguoc_"))]:
            with self.subTest(image=name):
                self.assertIn("REVERSED_COMPONENT:U2", self.r[name]["errors"])

    def test_u1_and_ds1_reversed(self):
        for prefix, comp in (("u1_nguoc_", "U1"), ("ds1_nguoc_", "DS1")):
            for name in [n for n in self.r if n.startswith(prefix) and n not in SHADOWED]:
                with self.subTest(image=name):
                    self.assertIn(f"REVERSED_COMPONENT:{comp}", self.r[name]["errors"])
                    self.assertEqual(self.orient(name)["U2"], "ok")

    def test_shadowed_or_dark_images_never_pass(self):
        for name in SHADOWED | {"ref_01"}:
            with self.subTest(image=name):
                self.assertNotEqual(self.r[name]["status"], "PASS")

    def test_all_resistors_missing(self):
        self.assertEqual(set(self.r["thieu_r_01"]["errors"]), {f"MISSING_COMPONENT:R{i}" for i in range(1, 10)})


if __name__ == "__main__":
    unittest.main()
