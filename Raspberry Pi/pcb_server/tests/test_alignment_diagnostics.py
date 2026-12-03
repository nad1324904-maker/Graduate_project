"""P1 step 1: alignment info is recorded in every presence branch (diagnostic only).

The fake-driver tests only check bookkeeping; the real-image test uses ffi/raw.jpg.
"""
import json
import unittest
from pathlib import Path
from unittest import mock

import cv2
import numpy as np

import inspection_pipeline.run as run
from inspection_pipeline.engine import inspect_assembly

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = ('ok', 'score', 'method', 'reason', 'features', 'fallback')

GOOD_INFO = {'ok': True, 'score': 0.68, 'method': 'board_quad+features+ecc', 'rotation_deg': 0,
             'coarse_score': 0.6, 'feature_inliers': 812, 'ecc_corr': 0.9}
BAD_INFO = {'ok': False, 'score': 0.31, 'method': 'board_quad', 'coarse_score': 0.31,
            'reason': 'can chinh kem (score=0.31)',
            'fallback_attempt': {'ok': False, 'score': None, 'reason': 'it cap khop tot (3)'}}


class FakeInspectorTests(unittest.TestCase):
    """Drive AssemblyInspector.presence through each branch with patched helpers."""

    def presence(self, info=GOOD_INFO, aligned=True, mask=True, background=500, results=()):
        ref = np.zeros((40, 40, 3), np.uint8)
        inspector = run.AssemblyInspector(ref, {'components': []})
        stats = {'board_pixels': 1000, 'background_samples': background, 'median_ab': [0, 0]}
        with mock.patch.object(run, 'align_to_reference',
                               return_value=(ref.copy() if aligned else None, None, dict(info))), \
             mock.patch.object(run, 'board_mask', return_value=np.ones((40, 40), np.uint8) if mask else None), \
             mock.patch.object(run, 'board_color_stats', return_value=stats), \
             mock.patch.object(run, 'nonboard_map', return_value=np.zeros((40, 40), np.float32)), \
             mock.patch.object(run, 'check_presence', return_value=list(results)):
            return inspector.presence(ref)

    def assert_alignment(self, stage, ok):
        self.assertIn('align', stage.details)
        summary = stage.details['alignment']
        for key in REQUIRED:
            self.assertIn(key, summary)
        self.assertEqual(summary['ok'], ok)
        json.dumps(stage.details)  # result.json must stay serialisable

    def test_pass_keeps_alignment(self):
        stage = self.presence(results=[{'name': 'R1', 'present': True}])
        self.assertEqual(stage.state, 'pass')
        self.assert_alignment(stage, True)
        self.assertEqual(stage.details['alignment']['features'], {'feature_inliers': 812})

    def test_missing_component_keeps_alignment(self):
        stage = self.presence(results=[{'name': 'R1', 'present': False}])
        self.assertEqual(stage.state, 'fail')
        self.assertEqual(stage.errors, ['MISSING_COMPONENT:R1'])
        self.assert_alignment(stage, True)

    def test_presence_uncertain_keeps_alignment(self):
        stage = self.presence(results=[{'name': 'SW1', 'present': True, 'uncertain': True}])
        self.assertEqual(stage.errors, ['PRESENCE_UNCERTAIN:SW1'])
        self.assert_alignment(stage, True)

    def test_background_unreliable_keeps_alignment(self):
        stage = self.presence(background=10)
        self.assertEqual(stage.errors, ['PRESENCE_BACKGROUND_UNRELIABLE'])
        self.assert_alignment(stage, True)

    def test_board_mask_uncertain_keeps_alignment(self):
        stage = self.presence(mask=False)
        self.assertEqual(stage.errors, ['BOARD_MASK_UNCERTAIN'])
        self.assert_alignment(stage, True)

    def test_alignment_uncertain_reports_reason_and_fallback(self):
        stage = self.presence(info=BAD_INFO)
        self.assertEqual((stage.state, stage.errors), ('unknown', ['ALIGNMENT_UNCERTAIN']))
        self.assert_alignment(stage, False)
        summary = stage.details['alignment']
        self.assertEqual(summary['reason'], 'can chinh kem (score=0.31)')
        self.assertFalse(summary['fallback']['used'])
        self.assertEqual(summary['fallback']['detail']['reason'], 'it cap khop tot (3)')

    def test_missing_aligned_image_is_never_ok(self):
        stage = self.presence(info=dict(GOOD_INFO), aligned=False)
        self.assertEqual(stage.errors, ['ALIGNMENT_UNCERTAIN'])
        self.assertFalse(stage.details['alignment']['ok'])


class SummaryTests(unittest.TestCase):
    def test_features_only_fallback_reason(self):
        info = {'ok': True, 'score': 0.5, 'method': 'features_only', 'keypoints_ref': 900,
                'keypoints_new': 800, 'matches': 120, 'inliers': 90, 'inlier_ratio': 0.75,
                'fallback_from': {'coarse_method': 'board_quad', 'coarse_score': 0.2,
                                  'coarse_error': None, 'min_coarse_score': 0.35}}
        summary = run.alignment_summary(info, object())
        self.assertTrue(summary['fallback']['used'])
        self.assertIn('0.2 < 0.35', summary['fallback']['reason'])
        self.assertEqual(summary['features']['inliers'], 90)

    def test_both_methods_failed(self):
        info = {'ok': False, 'keypoints_ref': 10, 'keypoints_new': 3, 'reason': 'it dac trung',
                'fallback_from': {'coarse_method': None, 'coarse_score': None,
                                  'coarse_error': 'no quad', 'min_coarse_score': 0.35}}
        summary = run.alignment_summary(info, None)
        self.assertFalse(summary['ok'])
        self.assertTrue(summary['fallback']['used'])
        self.assertEqual(summary['reason'], 'it dac trung')


class RealImageTests(unittest.TestCase):
    """raw.jpg against itself: alignment must pass and be recorded; decisions unchanged."""

    def test_raw_reference_records_alignment(self):
        cfg = json.loads((ROOT / 'inspection_pipeline/config_raw.json').read_text(encoding='utf-8'))
        raw = cv2.imread(str(ROOT / cfg['reference']))
        if raw is None:
            self.skipTest('missing ' + cfg['reference'])
        ref = cv2.rotate(raw, cv2.ROTATE_90_CLOCKWISE)
        result = inspect_assembly(ref.copy(), run.AssemblyInspector(ref, cfg))
        presence = result['stages']['presence']
        summary = presence['details']['alignment']
        self.assertTrue(summary['ok'])
        self.assertEqual(summary['score'], presence['details']['align']['score'])
        self.assertIsNotNone(summary['method'])
        json.dumps(result)


if __name__ == '__main__':
    unittest.main()
