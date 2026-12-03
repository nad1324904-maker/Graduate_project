"""Kiem thu khong GUI bang anh that; khong tao anh PCB gia lap."""
import copy
import json
from pathlib import Path
import unittest

import cv2

from core.align import align_to_reference, align_with_golden
from core.check_orientation import check_ic, check_notch, inspect_orientation, locate_body, orientation_summary
from core.check_presence import check_presence


ROOT = Path(__file__).resolve().parents[1]


class OrientationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = cv2.imread(str(ROOT / 'ffi/legacy/board.jpg'))
        cls.all_comps = json.loads((ROOT / 'ffi/legacy/configs/config.json').read_text())['components']
        cls.comps = [c for c in cls.all_comps if c['type'] in ('ic', 'led7')]
        cls.u2 = next(c for c in cls.comps if c['name'] == 'U2')
        cls.samples = {}
        cls.raw = {}
        cls.transforms = {}
        for name in ('board.jpg', 'board_ok.jpg', 'test.jpg', 'thieu_tro.png'):
            img = cv2.imread(str(ROOT / 'ffi' / 'legacy' / name))
            if img is None:
                raise RuntimeError('Khong doc duoc anh that: ' + name)
            aligned, H, info = align_to_reference(cls.ref, img, components=cls.all_comps)
            cls.samples[name] = (aligned, info)
            cls.raw[name] = img
            cls.transforms[name] = H
        golden, ginfo = cls.samples['board_ok.jpg']
        for name in ('IC1.jpg', 'IC2.jpg'):
            img = cv2.imread(str(ROOT / 'ffi' / 'legacy' / name))
            if img is None:
                raise RuntimeError('Khong doc duoc anh that: ' + name)
            aligned, _, info = align_with_golden(cls.ref, img, cls.raw['board_ok.jpg'],
                cls.transforms['board_ok.jpg'], ginfo, cls.all_comps)
            cls.samples[name] = (aligned, info)
            cls.raw[name] = img

    def test_reference_board_all_correct_without_separate_golden(self):
        aligned, info = self.samples['board.jpg']
        self.assertTrue(info['ok'])
        results = inspect_orientation(self.ref, aligned, self.comps, info)
        self.assertEqual({r['name']: r['state'] for r in results},
                         {'U1': 'ok', 'U2': 'ok', 'DS1': 'ok'})

    def test_u2_reference_works_even_when_pins_cannot_locate_body(self):
        self.assertIsNone(locate_body(self.ref, self.u2['roi']))
        result = check_ic(self.ref, self.ref, self.ref, self.u2, False)
        self.assertEqual(result['state'], 'ok')
        self.assertEqual(result['method'], 'notch')

    def test_real_test_boards_preserve_visible_reversals_and_u2_uncertainty(self):
        # U1/cham DP thay nguoc so voi mau; chieu U2 chua duoc gan nhan doc lap.
        for name in ('test.jpg', 'thieu_tro.png'):
            with self.subTest(image=name):
                aligned, info = self.samples[name]
                self.assertTrue(info['ok'])
                results = inspect_orientation(self.ref, aligned, self.comps, info)
                states = {r['name']: r['state'] for r in results}
                self.assertEqual(states, {'U1': 'reversed', 'U2': 'unsure', 'DS1': 'reversed'})

    def test_bad_alignment_never_classifies_orientation(self):
        aligned, _ = self.samples['test.jpg']
        results = inspect_orientation(self.ref, aligned, self.comps, {'ok': False, 'score': .1})
        self.assertTrue(all(r['state'] == 'unsure' for r in results))
        results = inspect_orientation(self.ref, None, self.comps, {'ok': False})
        self.assertTrue(all(r['state'] == 'unsure' for r in results))

    def test_bad_golden_alignment_blocks_ics(self):
        aligned, info = self.samples['board.jpg']
        results = inspect_orientation(self.ref, aligned, self.comps, info, self.ref, {'ok': False})
        states = {r['name']: r['state'] for r in results}
        self.assertEqual(states, {'U1': 'unsure', 'U2': 'unsure', 'DS1': 'ok'})

    def test_invalid_notch_roi_and_wrong_side_are_uncertain(self):
        for updates in ({'notch_roi': [-1, 0, 52, 44]},
                        {'notch_roi': [0, 0, 52, 44]},
                        {'notch_roi': [1034, 1572, 0, 44]},
                        {'notch_side': 'bottom'}):
            with self.subTest(updates=updates):
                component = copy.deepcopy(self.u2)
                component.update(updates)
                self.assertEqual(check_notch(self.ref, self.ref, component)['state'], 'unsure')

    def test_presence_regression_on_all_real_boards(self):
        expected_missing = {'board.jpg': [], 'board_ok.jpg': [], 'test.jpg': [],
                            'thieu_tro.png': ['R3', 'R4', 'R5'], 'IC1.jpg': [], 'IC2.jpg': []}
        for name, expected in expected_missing.items():
            with self.subTest(image=name):
                aligned, _ = self.samples[name]
                results = check_presence(self.ref, aligned, self.all_comps)
                self.assertEqual(len(results), 16)
                self.assertEqual([r['name'] for r in results if not r['present']], expected)

    def test_golden_board_all_correct(self):
        golden, ginfo = self.samples['board_ok.jpg']
        self.assertTrue(ginfo['ok'])
        results = inspect_orientation(self.ref, golden, self.comps, ginfo, golden, ginfo)
        self.assertEqual({r['name']: r['state'] for r in results},
                         {'U1': 'ok', 'U2': 'ok', 'DS1': 'ok'})

    def test_real_u2_opposite_print_structure_matches_rotated_golden(self):
        # So voi golden da xac nhan: chi tiet chu tren U2 trong hai anh nay xoay 180.
        # Day la hoi quy tren bo anh nho, khong phai danh gia do chinh xac tren bo anh lon.
        golden, ginfo = self.samples['board_ok.jpg']
        for name in ('test.jpg', 'thieu_tro.png'):
            with self.subTest(image=name):
                aligned, info = self.samples[name]
                results = inspect_orientation(self.ref, aligned, self.comps, info, golden, ginfo)
                self.assertEqual({r['name']: r['state'] for r in results},
                                 {'U1': 'reversed', 'U2': 'reversed', 'DS1': 'reversed'})

    def test_alignment_anchors_exclude_components_whose_orientation_changes(self):
        _, info = self.samples['board_ok.jpg']
        self.assertIn('rois', info['method'])
        self.assertGreaterEqual(info['roi_inliers'], 6)
        self.assertTrue(set(info['roi_anchors']).isdisjoint({'U1', 'U2', 'DS1'}))

    def test_blank_reference_u2_cannot_be_classified_from_printed_golden(self):
        golden, ginfo = self.samples['board_ok.jpg']
        results = inspect_orientation(self.ref, self.ref, self.comps, {'ok': True}, golden, ginfo)
        u2 = next(r for r in results if r['name'] == 'U2')
        self.assertEqual(u2['state'], 'unsure')

    def test_new_photos_match_user_confirmed_labels(self):
        # Nhan doc lap do nguoi dung xac nhan: IC1 chi U1 nguoc, IC2 chi U2 nguoc.
        golden, ginfo = self.samples['board_ok.jpg']
        expected = {'IC1.jpg': {'U1': 'reversed', 'U2': 'ok', 'DS1': 'ok'},
                    'IC2.jpg': {'U1': 'ok', 'U2': 'reversed', 'DS1': 'ok'}}
        for name, states in expected.items():
            with self.subTest(image=name):
                aligned, info = self.samples[name]
                self.assertTrue(info['ok'])
                self.assertLess(info['direct_score'], .4)
                self.assertGreater(info['score'], .4)
                results = inspect_orientation(self.ref, aligned, self.comps, info, golden, ginfo)
                self.assertEqual({r['name']: r['state'] for r in results}, states)
                self.assertIsNotNone(locate_body(aligned, self.u2['roi']))

    def test_invalid_golden_cannot_rescue_failed_alignment(self):
        _, _, info = align_with_golden(self.ref, self.raw['IC2.jpg'], self.raw['board_ok.jpg'],
            self.transforms['board_ok.jpg'], {'ok': False}, self.all_comps)
        self.assertFalse(info['ok'])
        self.assertNotIn('golden_bridge_attempt', info)

    def test_summary_does_not_pass_board_with_unknown_orientation(self):
        for states in (('unsure', 'unsure'), ('ok', 'unsure'), ('reversed', 'unsure')):
            with self.subTest(states=states):
                results = [{'name': f'U{i+1}', 'state': state} for i, state in enumerate(states)]
                summary = orientation_summary(results)
                self.assertIn('CHUA KET LUAN', summary)
                self.assertNotIn('DAT:', summary)
                self.assertNotIn('Khong phat hien', summary)
        self.assertIn('DAT:', orientation_summary([{'name': 'U1', 'state': 'ok'}]))


if __name__ == '__main__':
    unittest.main()
