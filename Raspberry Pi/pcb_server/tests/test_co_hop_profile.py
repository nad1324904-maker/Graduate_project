"""Hoi quy profile co hop che chan (29/11/2026): ffi/datasets/2026-11-29_co_hop.

Setup chot: camera dat lai + hop che chan, phoi sang tay 70000, xoay 180.
ref_01 = bo dung 100% (U2 cham trang). ROI chuyen tu 6_01 (bo 2026-11-27_fixed_dot).
Day la tap phat trien (dung de chuyen ROI, chua co tap kiem chung doc lap).
Them anh co_hop_01 (bo 2026-11-29_hop_che, chup truoc ref_01 cung setup) va 2 anh TCP
that cua mot bo mach DUNG KHAC (2026-11-29_tcp_live/co_hop, dung de sua ROI RV1/R9).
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
DATA = ROOT / "ffi" / "datasets" / "2026-11-29_co_hop"
CONFIG = DATA / "config_co_hop_DRAFT.json"
EXTRA = [ROOT / "ffi" / "datasets" / "2026-11-29_hop_che" / "co_hop_01.jpg",
         *sorted((ROOT / "ffi" / "datasets" / "2026-11-29_tcp_live" / "co_hop").glob("ok_*.jpg"))]
REVERSED = {"u1_nguoc_": "U1", "u2_nguoc_": "U2", "ds1_nguoc_": "DS1"}


@unittest.skipUnless(CONFIG.is_file(), "thieu bo du lieu co hop che")
class CoHopProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        rot = cls.cfg["capture_rotation"]
        cls.ref = rotate_capture(cv2.imread(str(ROOT / cls.cfg["reference"])), rot)
        paths = sorted(DATA.glob("*.jpg")) + [p for p in EXTRA if p.is_file()]
        cls.r = {p.stem: inspect_assembly(rotate_capture(cv2.imread(str(p)), rot), AssemblyInspector(cls.ref, cls.cfg))
                 for p in paths}

    def test_correct_boards_pass(self):
        for name in [n for n in self.r if n.startswith(("ok_", "ref_", "co_hop_"))]:
            with self.subTest(image=name):
                self.assertEqual(self.r[name]["status"], "PASS", self.r[name]["errors"])

    def test_each_reversed_part_detected_alone(self):
        for prefix, comp in REVERSED.items():
            names = [n for n in self.r if n.startswith(prefix)]
            self.assertTrue(names, prefix)
            for name in names:
                with self.subTest(image=name):
                    self.assertEqual(self.r[name]["errors"], [f"REVERSED_COMPONENT:{comp}"])

    def test_all_resistors_missing(self):
        name = "thieu_r1_r2_r3_r4_r5_r6_r7_r8_r9_01"
        self.assertEqual(set(self.r[name]["errors"]), {f"MISSING_COMPONENT:R{i}" for i in range(1, 10)})


FIVE = ROOT / "ffi" / "datasets" / "2026-11-29_5_bo"
FIVE_EXPECTED = {  # loi co dinh tren tung bo (nhan khi chup); b5 thieu ca 9 tro (anh xac nhan)
    "b1_dung": [], "b4_dung": [],
    "b2_nguoc_u1_u2": ["REVERSED_COMPONENT:U1", "REVERSED_COMPONENT:U2"],
    "b3_nguoc_ds1": ["REVERSED_COMPONENT:DS1"],
    "b5_thieu_r": [f"MISSING_COMPONENT:R{i}" for i in range(1, 10)],
}


@unittest.skipUnless(CONFIG.is_file() and FIVE.is_dir(), "thieu bo 5 bo mach")
class FiveBoardTests(unittest.TestCase):
    """Tap kiem chung: 5 bo that, chup SAU khi chot config (khong dung de chinh ROI/nguong)."""

    def test_each_board_reports_its_fixed_defects(self):
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        rot = cfg["capture_rotation"]
        ref = rotate_capture(cv2.imread(str(ROOT / cfg["reference"])), rot)
        paths = sorted(FIVE.glob("b*.jpg"))
        self.assertEqual(len(paths), 16)
        for p in paths:
            expected = FIVE_EXPECTED[p.stem.rsplit("_", 1)[0]]
            with self.subTest(image=p.name):
                r = inspect_assembly(rotate_capture(cv2.imread(str(p)), rot), AssemblyInspector(ref, cfg))
                self.assertEqual(r["status"], "FAIL" if expected else "PASS", r["errors"])
                self.assertEqual(sorted(r["errors"]), sorted(expected))


LIVE = ROOT / "ffi" / "datasets" / "2026-11-30_live_visual"


@unittest.skipUnless(CONFIG.is_file() and LIVE.is_dir(), "thieu anh live 30/11")
class LiveVisualTests(unittest.TestCase):
    """30/11 toi: bo 1 (dung) qua TCP, R4/R9 0.59-0.71 -> UNKNOWN voi nguong cu 0.70.
    Day la anh da dung de chon nguong 0.50 (TAP PHAT TRIEN), khong phai tap kiem chung doc lap."""

    def test_board1_live_captures_pass(self):
        cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        rot = cfg["capture_rotation"]
        ref = rotate_capture(cv2.imread(str(ROOT / cfg["reference"])), rot)
        # 30/11 toi: U1 notch_min_gap 0.20 -> 0.10 (khe U1 ban/anh sang doi: chenh 0.17-0.22).
        expected_by_board = {"b1": [], "b5": [], "b3": ["REVERSED_COMPONENT:DS1"],
                             "b2": ["REVERSED_COMPONENT:U1", "REVERSED_COMPONENT:U2"],
                             "b4": [f"MISSING_COMPONENT:R{i}" for i in range(1, 10)]}
        paths = sorted(LIVE.glob("b*.jpg"))
        self.assertEqual(len(paths), 8)
        for p in paths:
            with self.subTest(image=p.name):
                r = inspect_assembly(rotate_capture(cv2.imread(str(p)), rot), AssemblyInspector(ref, cfg))
                # b4: 30/11 tach bo that bai (vien khay sang) -> SIFT du phong ti le 1,40 bo sot R4 -> sua tach bo.
                expected = expected_by_board[p.name[:2]]
                self.assertEqual(r["errors"], expected)
                self.assertEqual(r["status"], "FAIL" if expected else "PASS")


if __name__ == "__main__":
    unittest.main()
