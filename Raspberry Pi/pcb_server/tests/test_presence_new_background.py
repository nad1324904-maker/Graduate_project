"""Regression cho anh webcam voi nen tam thoi, khong tao file ket qua."""
from pathlib import Path
import json
import unittest

import cv2

from core.align import align_to_reference, board_mask
from core.check_presence import board_color_stats, nonboard_map
from inspection_pipeline.run import AssemblyInspector


ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "ffi" / "legacy" / "new_background_20261110"
RAW_MATCHED = FOLDER / "raw_matched_orientation"


class NewBackgroundPresenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reference = cv2.imread(str(FOLDER / "reference_full.jpg"))
        if cls.reference is None:
            raise RuntimeError("Khong doc duoc anh mau nen moi.")
        cls.mask = board_mask(cls.reference, dilate=1)
        if cls.mask is None:
            raise RuntimeError("Khong tim duoc vung PCB tren anh mau nen moi.")

    def test_adaptive_board_color_is_stable_on_five_correct_boards(self):
        ref_fraction = float(nonboard_map(self.reference, self.mask)[self.mask > 0].mean())
        ref_stats = board_color_stats(self.reference, self.mask)
        self.assertGreater(ref_stats["background_samples"], 100)
        self.assertLess(ref_fraction, .30)

        for index in range(1, 6):
            with self.subTest(image=index):
                image = cv2.imread(str(FOLDER / f"normal_{index}.jpg"))
                aligned, _, info = align_to_reference(self.reference, image)
                self.assertTrue(info["ok"])
                stats = board_color_stats(aligned, self.mask)
                fraction = float(nonboard_map(aligned, self.mask)[self.mask > 0].mean())
                self.assertGreater(stats["background_samples"], 100)
                self.assertLess(fraction, .30)
                self.assertLess(abs(fraction - ref_fraction), .02)

    def test_resistor_ncc_separates_full_board_from_all_resistors_missing(self):
        cfg = json.loads((ROOT / "inspection_pipeline" / "config_raw.json").read_text(encoding="utf-8"))
        raw = cv2.imread(str(ROOT / cfg["reference"]))
        reference = cv2.rotate(raw, cv2.ROTATE_90_CLOCKWISE)

        def presence(path):
            image = cv2.imread(str(path))
            image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
            return AssemblyInspector(reference, cfg).presence(image)

        for index in range(1, 6):
            with self.subTest(full_board=index):
                result = presence(RAW_MATCHED / f"normal_{index}.jpg")
                self.assertEqual(result.state, "pass")

        expected = {f"MISSING_COMPONENT:R{index}" for index in range(1, 10)}
        for index in range(1, 4):
            with self.subTest(all_resistors_missing=index):
                result = presence(RAW_MATCHED / "missing" / f"all_resistors_missing_{index}.jpg")
                self.assertEqual(result.state, "fail")
                self.assertEqual(set(result.errors), expected)


if __name__ == "__main__":
    unittest.main()
