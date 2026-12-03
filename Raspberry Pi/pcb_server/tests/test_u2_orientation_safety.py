"""U2 safety rule (13/11/2026, P0): only a clearly visible notch decides.

U2 may be 'ok' only when the notch template (check_notch) clearly finds the
notch at the expected end, and 'reversed' only when it clearly finds it at
the opposite end.  Otherwise the result must be 'unsure'.  The curvature
fallback is diagnostic only and can never give 'ok' or 'reversed'.

Decision tests replace the two evidence functions with fixed values, so no
PCB image is generated.  Photo tests use saved real photographs through the
production alignment path (AssemblyInspector, shared by
inspection_pipeline/run.py and inspection_pipeline/tcp_server.py).
"""
import json
from pathlib import Path
import unittest
from unittest import mock

import cv2
import numpy as np

from core.check_orientation import check_ic, inspect_orientation
from inspection_pipeline.run import AssemblyInspector

ROOT = Path(__file__).resolve().parents[1]
NEW_BACKGROUND = ROOT / 'ffi' / 'legacy' / 'new_background_20261110' / 'raw_matched_orientation'


def load_profile():
    cfg = json.loads((ROOT / 'inspection_pipeline' / 'config_raw.json').read_text(encoding='utf-8'))
    ref = cv2.rotate(cv2.imread(str(ROOT / cfg['reference'])), cv2.ROTATE_90_CLOCKWISE)
    return cfg, ref


class U2DecisionRuleTests(unittest.TestCase):
    """Decision table of check_ic for U2 with the production configuration."""

    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.ref = load_profile()
        cls.u2 = next(c for c in cls.cfg['components'] if c['name'] == 'U2')

    def decide(self, gradient, curve):
        with mock.patch('core.check_orientation.check_notch', return_value=dict(gradient)), \
                mock.patch('core.check_orientation.check_notch_curvature', return_value=dict(curve)) as fallback:
            result = check_ic(self.ref, self.ref, self.ref, self.u2, False)
        return result, fallback

    def test_missing_expected_notch_is_not_a_reversal(self):
        # Expected notch not found (0.50 is below notch_reversed_max_score), no
        # clear notch at the other end either, the curve merely leans to it.
        gradient = dict(state='unsure', method='notch_gradient', s0=.50, s180=.52, detail='gradient')
        curve = dict(state='unsure', method='notch_curve', winner='bottom', detail='curve')
        result, _ = self.decide(gradient, curve)
        self.assertEqual(result['state'], 'unsure')

    def test_curvature_alone_cannot_conclude_reversal(self):
        # The notch template found nothing clear at the opposite end (0.40).
        gradient = dict(state='unsure', method='notch_gradient', s0=.74, s180=.40, detail='gradient')
        curve = dict(state='reversed', method='notch_curve', winner='bottom', detail='curve',
                     pos=(500, 1250))
        result, _ = self.decide(gradient, curve)
        self.assertEqual(result['state'], 'unsure')
        self.assertNotIn('pos', result)      # nothing may be drawn as a located notch

    def test_missing_expected_notch_plus_curved_opposite_end_is_still_unsure(self):
        gradient = dict(state='unsure', method='notch_gradient', s0=.55, s180=.47, detail='gradient')
        curve = dict(state='reversed', method='notch_curve', winner='bottom', detail='curve',
                     pos=(500, 1250))
        result, _ = self.decide(gradient, curve)
        self.assertEqual(result['state'], 'unsure')

    def test_curvature_alone_cannot_conclude_ok(self):
        gradient = dict(state='unsure', method='notch_gradient', s0=.70, s180=.45, detail='gradient')
        curve = dict(state='ok', method='notch_curve', winner='top', detail='curve', pos=(500, 1130))
        result, _ = self.decide(gradient, curve)
        self.assertEqual(result['state'], 'unsure')
        self.assertEqual(result['curve_state'], 'ok')    # kept for diagnosis only
        self.assertNotIn('pos', result)

    def test_clear_notch_decides_without_the_fallback(self):
        # Clear notch at the opposite end -> reversed; at the expected end -> ok.
        for state, s0, s180 in (('reversed', .45, .86), ('ok', .86, .45)):
            with self.subTest(state=state):
                gradient = dict(state=state, method='notch_gradient', s0=s0, s180=s180,
                                detail='gradient', pos=(500, 1250))
                result, fallback = self.decide(gradient, dict(state='unsure', detail='curve'))
                self.assertEqual(result['state'], state)
                fallback.assert_not_called()


class U2ProductionPathPhotoTests(unittest.TestCase):
    """Photographs labelled by the user, aligned exactly as in production."""

    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.ref = load_profile()

    def states(self, path):
        image = cv2.imread(str(path))
        self.assertIsNotNone(image, str(path))
        image = cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
        inspector = AssemblyInspector(self.ref, self.cfg)
        inspector.presence(image)            # production alignment: IC/LED anchors only
        self.assertTrue(inspector.align_info and inspector.align_info.get('ok'))
        inspector.orientation(image)
        return {r['name']: r['state'] for r in inspector.orientation_results}

    def test_correct_u2_is_never_reported_reversed(self):
        """normal_1..5: U1/U2 correct, DS1 intentionally reversed."""
        for number in range(1, 6):
            with self.subTest(image=number):
                result = self.states(NEW_BACKGROUND / f'normal_{number}.jpg')
                self.assertNotEqual(result['U2'], 'reversed')
                self.assertEqual(result['U1'], 'ok')
                self.assertEqual(result['DS1'], 'reversed')

    def test_reversed_u2_is_never_reported_correct(self):
        """u2_reversed_1..5: only U2 was rotated; DS1 is still reversed."""
        for number in range(1, 6):
            with self.subTest(image=number):
                result = self.states(NEW_BACKGROUND / 'u2_reversed' / f'u2_reversed_{number}.jpg')
                self.assertNotEqual(result['U2'], 'ok')
                self.assertEqual(result['U1'], 'ok')
                self.assertEqual(result['DS1'], 'reversed')


class U2ErasedNotchPhotoTests(unittest.TestCase):
    """Real labelled photos with the U2 half-moon erased or blurred IN MEMORY.

    Both possible notch positions (expected end and the 180-degree mirrored
    end inside the U2 ROI) are removed, so no direction evidence is left.
    The result must be 'unsure' - neither 'ok' nor 'reversed'.  Nothing is
    written to disk.
    """

    @classmethod
    def setUpClass(cls):
        cls.cfg, cls.ref = load_profile()
        cls.u2 = next(c for c in cls.cfg['components'] if c['name'] == 'U2')
        rx, ry, rw, rh = cls.u2['roi']
        nx, ny, nw, nh = cls.u2['notch_roi']
        mirrored = [rx + rw - (nx - rx) - nw, ry + rh - (ny - ry) - nh, nw, nh]
        cls.notch_boxes = [cls.u2['notch_roi'], mirrored]

    def aligned(self, path):
        image = cv2.imread(str(path))
        self.assertIsNotNone(image, str(path))
        inspector = AssemblyInspector(self.ref, self.cfg)
        inspector.presence(cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE))
        self.assertTrue(inspector.align_info and inspector.align_info.get('ok'))
        return inspector.aligned, inspector.align_info

    def erased(self, image, mode, pad=8):
        mask = np.zeros(image.shape[:2], np.uint8)
        for x, y, w, h in self.notch_boxes:
            mask[y - pad:y + h + pad, x - pad:x + w + pad] = 255
        if mode == 'inpaint':
            return cv2.inpaint(image, mask, 5, cv2.INPAINT_TELEA)
        blurred = cv2.GaussianBlur(image, (0, 0), 9)
        return np.where(mask[..., None] > 0, blurred, image)

    def test_erased_or_blurred_notch_is_always_unknown(self):
        photos = [NEW_BACKGROUND / f'normal_{n}.jpg' for n in range(1, 6)]
        photos += [NEW_BACKGROUND / 'u2_reversed' / f'u2_reversed_{n}.jpg' for n in range(1, 6)]
        for path in photos:
            aligned, info = self.aligned(path)
            for mode in ('inpaint', 'blur'):
                with self.subTest(image=path.name, mode=mode):
                    hidden = self.erased(aligned, mode)
                    result = inspect_orientation(self.ref, hidden, [self.u2], info)[0]
                    self.assertEqual(result['state'], 'unsure', result.get('detail'))


if __name__ == '__main__':
    unittest.main()
