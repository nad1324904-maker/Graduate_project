"""P1 step 2: offset arithmetic of diagnose_alignment (diagnostic tool, no decisions).

Shifts are applied to the real reference ffi/raw.jpg with exact integer
translations, so the expected offset is known; this checks the measurement,
not PCB recognition.
"""
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from core.check_presence import prep
from inspection_pipeline import diagnose_alignment as diag

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / 'inspection_pipeline/config_raw.json').read_text(encoding='utf-8'))
ROI = {c['name']: c['roi'] for c in CFG['components']}


def shifted(img, dx, dy):
    """Content moves by (+dx, +dy); borders replicated."""
    M = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, M, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REPLICATE)


class OffsetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = cv2.imread(str(ROOT / CFG['reference']))
        if raw is None:
            raise unittest.SkipTest('missing ' + CFG['reference'])
        cls.ref = cv2.rotate(raw, cv2.ROTATE_90_CLOCKWISE)
        cls.rg = prep(cls.ref)

    def test_production_pad_matches_check_presence(self):
        self.assertEqual(diag.production_pad(ROI['R4']), 17)   # 10% of 170
        self.assertEqual(diag.production_pad([0, 0, 40, 30]), 8)

    def test_identity_has_zero_offset(self):
        r = diag.roi_offsets(self.rg, self.rg, ROI['R4'])
        self.assertEqual(r['offset'], [0, 0])
        self.assertGreater(r['ncc_at_roi'], 0.999)
        self.assertFalse(r['outside_prod_window'])

    def test_known_shift_inside_and_outside_production_window(self):
        for dx, dy in ((5, -3), (-12, 20), (0, 25), (30, -9)):
            with self.subTest(shift=(dx, dy)):
                ng = prep(shifted(self.ref, dx, dy))
                r = diag.roi_offsets(self.rg, ng, ROI['R4'])
                self.assertEqual(r['offset'], [dx, dy])
                self.assertGreater(r['wide_ncc'], 0.95)
                outside = max(abs(dx), abs(dy)) > 17
                self.assertEqual(r['outside_prod_window'], outside)
                if outside:
                    # Production window misses the true peak: lower NCC and a wrong offset.
                    # It may sit on the window edge or on a side peak inside it
                    # (shift (30, -9) -> (15, -10) on R4), so the edge flag is not required.
                    self.assertNotEqual(r['prod_offset'], [dx, dy])
                    self.assertLess(r['prod_ncc'], r['wide_ncc'] - 0.1)
                else:
                    self.assertEqual(r['prod_offset'], [dx, dy])

    def test_ncc_at_matches_template_matching(self):
        ng = prep(shifted(self.ref, 0, 25))
        self.assertGreater(diag.ncc_at(self.rg, ng, ROI['R4'], 0, 25), 0.99)
        self.assertIsNone(diag.ncc_at(self.rg, ng, [5, 5, 20, 20], -10, 0))

    def test_neighbour_overlap_flag(self):
        # R4 (y 590-650) matched 55 px lower covers 35/60 of R5's ROI (y 670-730).
        others = [(n, r) for n, r in ROI.items() if n != 'R4']
        r = diag.roi_offsets(self.rg, prep(shifted(self.ref, 0, 55)), ROI['R4'], others=others)
        self.assertEqual(r['offset'], [0, 55])
        self.assertEqual(r['best_overlaps'], 'R5')
        self.assertAlmostEqual(diag.overlap_fraction([0, 0, 10, 10], [5, 0, 10, 10]), 0.5)


class AffineResidualTests(unittest.TestCase):
    def test_affine_field_explains_points_exactly(self):
        pts = {'a': (0, 0), 'b': (100, 0), 'c': (0, 100), 'd': (100, 100), 'e': (50, 30)}
        off = {n: (2 + 0.05 * x, -1 + 0.02 * y) for n, (x, y) in pts.items()}
        off['e'] = (off['e'][0] + 7, off['e'][1])   # local deviation of the excluded ROI
        res = diag.fit_affine_residual(pts, off, exclude=('e',))
        self.assertAlmostEqual(res['a'][2], 0, places=1)
        self.assertAlmostEqual(res['e'][2], 7, places=1)

    def test_too_few_points(self):
        self.assertEqual(diag.fit_affine_residual({'a': (0, 0)}, {'a': (1, 1)}, ()), {})


class CliTests(unittest.TestCase):
    def test_refuses_existing_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileExistsError):
                diag.main(['--images', str(ROOT / CFG['reference']), '--out', tmp, '--no-images'])


if __name__ == '__main__':
    unittest.main()
