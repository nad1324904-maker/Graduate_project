"""Regression checks on saved real photographs; no synthetic PCB images."""
import json
from pathlib import Path
import unittest

import cv2

from core.align import align_to_reference, align_with_golden
from core.check_orientation import inspect_orientation, check_ic, check_notch_curvature

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'outputs/raw_reference_20261023'


class RawOrientationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = cv2.imread(str(BASE/'raw.png'))
        cls.comps = json.loads((BASE/'config_raw.json').read_text())['components']

    def inspect(self, name):
        im = cv2.imread(str(ROOT/'ffi'/name if name == 'raw.jpg' else ROOT/'ffi'/'legacy'/name))
        self.assertIsNotNone(im)
        im = cv2.rotate(im, cv2.ROTATE_90_CLOCKWISE)
        al, _, info = align_to_reference(self.ref, im, components=self.comps)
        self.assertTrue(info['ok'])
        return {r['name']: r['state'] for r in inspect_orientation(self.ref, al, self.comps, info)}

    def test_confirmed_reference_and_same_direction_photo(self):
        self.assertEqual(self.inspect('raw.jpg'), dict(U1='ok', U2='ok', DS1='ok'))
        # Notch of U1 in 1.jpg points toward the button, as in raw.jpg.
        result = self.inspect('1.jpg')
        self.assertEqual(result['U1'], 'ok')
        # P0 13/11/2026: U2 here has no clear notch at the opposite end, so a
        # reversal must not be concluded; it may only be 'unsure', never 'ok'.
        self.assertIn(result['U2'], ('reversed', 'unsure'))
        self.assertEqual(result['DS1'], 'ok')

    def test_u1_reversed_not_overridden_by_dot(self):
        self.assertEqual(self.inspect('2.jpg'), dict(U1='reversed', U2='ok', DS1='ok'))
        result = self.inspect('3.jpg')
        self.assertEqual(result['U1'], 'reversed')
        self.assertIn(result['U2'], ('reversed', 'unsure'))   # P0: never 'ok'
        self.assertEqual(result['DS1'], 'reversed')

    def test_new_photo7_and_photo13_have_the_same_u1_direction(self):
        for number, expected in ((1, 'ok'), (2, 'ok'), (3, 'ok'), (4, 'ok'),
                                 (7, 'reversed'), (10, 'ok'), (13, 'reversed')):
            path = ROOT/'ffi/legacy/test'/f'my_photo-{number}.jpg'
            if not path.exists():
                self.skipTest('Real test photographs removed from ffi/legacy/test')
            with self.subTest(image=path.name):
                im = cv2.rotate(cv2.imread(str(path)), cv2.ROTATE_90_CLOCKWISE)
                al, _, info = align_to_reference(self.ref, im, components=self.comps)
                self.assertTrue(info['ok'])
                r = check_ic(self.ref, self.ref, al, self.comps[0], False)
                self.assertEqual(r['state'], expected)
                if number == 7:
                    self.assertEqual(r['method'], 'notch_edges')
                    self.assertGreaterEqual(r['edge_coverage'], .7)

    def test_curve_fallback_rejects_reference_with_wrong_notch_end(self):
        # A plain end cannot calibrate a notch detector, even on the same photo.
        c = dict(self.comps[1], notch_side='bottom')
        self.assertEqual(check_notch_curvature(self.ref, self.ref, c)['state'], 'unsure')

    def test_curve_fallback_rejects_empty_board_region(self):
        c = dict(self.comps[1], roi=[650, 1100, 100, 150])
        self.assertEqual(check_notch_curvature(self.ref, self.ref, c)['state'], 'unsure')

    def test_blank_marker_cannot_produce_a_direction(self):
        # Use a real uniform board patch, rather than a generated chip/photo.
        c = dict(self.comps[0], notch_roi=[450, 975, 30, 25])
        result = check_ic(self.ref, self.ref, self.ref, c, False)
        self.assertEqual(result['state'], 'unsure')

    def test_current_usb_normals_keep_both_ics_in_confirmed_direction(self):
        """Five latest USB captures are labelled by the user: U1/U2 correct;
        DS1 intentionally reversed.  This prevents U2's small-notch threshold
        from falling back to a weak curvature-only false reversal."""
        ref = cv2.rotate(cv2.imread(str(ROOT/'ffi'/'raw.jpg')), cv2.ROTATE_90_CLOCKWISE)
        comps = json.loads((ROOT/'inspection_pipeline'/'config_raw.json').read_text())['components']
        base = ROOT/'ffi'/'legacy'/'new_background_20261110'/'raw_matched_orientation'
        for number in range(1, 6):
            with self.subTest(image=number):
                image = cv2.imread(str(base/f'normal_{number}.jpg'))
                self.assertIsNotNone(image)
                aligned, _, info = align_to_reference(ref, cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE),
                                                       components=comps)
                self.assertTrue(info['ok'])
                result = {r['name']: r['state']
                          for r in inspect_orientation(ref, aligned, comps, info)}
                self.assertEqual(result['U1'], 'ok')
                self.assertEqual(result['U2'], 'ok')
                self.assertEqual(result['DS1'], 'reversed')

    def test_current_usb_u2_reversed_photos_are_detected(self):
        """Five latest USB captures, labelled by the user after rotating U2.
        Their DS1 remains intentionally reversed and is irrelevant here."""
        ref = cv2.rotate(cv2.imread(str(ROOT/'ffi'/'raw.jpg')), cv2.ROTATE_90_CLOCKWISE)
        comps = json.loads((ROOT/'inspection_pipeline'/'config_raw.json').read_text())['components']
        base = ROOT/'ffi'/'legacy'/'new_background_20261110'/'raw_matched_orientation'/'u2_reversed'
        for number in range(1, 6):
            with self.subTest(image=number):
                image = cv2.imread(str(base/f'u2_reversed_{number}.jpg'))
                self.assertIsNotNone(image)
                aligned, _, info = align_to_reference(ref, cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE),
                                                       components=comps)
                self.assertTrue(info['ok'])
                result = {r['name']: r['state']
                          for r in inspect_orientation(ref, aligned, comps, info)}
                self.assertEqual(result['U1'], 'ok')
                # P0 13/11/2026: the opposite-end notch scores only 0.39-0.55
                # here, not clearly visible; 'unsure' is required over a guess.
                self.assertIn(result['U2'], ('reversed', 'unsure'))
                self.assertEqual(result['DS1'], 'reversed')


class LegacyUsbRegressionTests(unittest.TestCase):
    def test_previously_confirmed_usb_results_unchanged(self):
        base = ROOT/'outputs/usb_20261021/adapted'
        ref = cv2.imread(str(base/'reference.png'))
        comps = json.loads((base/'config_usb.json').read_text())['components']
        _, gh, gi = align_to_reference(ref, ref, components=comps)
        labels = {'2_1': ('reversed','reversed','ok'), '2_2': ('ok','reversed','ok'),
                  '2_3': ('reversed','ok','ok'), '3': ('reversed','reversed','reversed')}
        for name, states in labels.items():
            with self.subTest(image=name):
                im = cv2.imread(str(base/(name+'_input.png')))
                self.assertIsNotNone(im)
                al, _, info = align_with_golden(ref, im, ref, gh, gi, comps)
                self.assertTrue(info['ok'])
                orient = [c for c in comps if c['type'] in ('ic', 'led7')]
                result = {r['name']: r['state'] for r in inspect_orientation(ref, al, orient, info, ref, gi)}
                self.assertEqual(result, dict(zip(('U1','U2','DS1'), states)))


if __name__ == '__main__':
    unittest.main()
