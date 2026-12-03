"""Headless stability tests using real PCB pixels; never open a camera/window."""
from pathlib import Path
import unittest
import cv2

from inspection_pipeline.stability import StabilityGate, board_in_guide, frame_quality, live_board_box

ROOT=Path(__file__).resolve().parents[1]


class StabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=cv2.imread(str(ROOT/'ffi/raw.jpg'))
        if cls.raw is None:
            raise RuntimeError('Real reference photo missing')
        cls.guide,_=live_board_box(cls.raw)
        x,y,w,h=cls.guide
        cls.crop=cls.raw[y:y+h,x:x+w]

    def test_fixed_real_photo_requires_four_continuous_seconds(self):
        gate=StabilityGate(4)
        for i in range(80):
            r=gate.update(self.crop,i*.05,True)
            self.assertFalse(r['ready'])
        self.assertTrue(gate.update(self.crop,4.05,True)['ready'])

    def test_outside_guide_and_bad_quality_reset_timer(self):
        for kwargs in (dict(position_ok=False),dict(position_ok=True,quality_ok=False)):
            gate=StabilityGate(3)
            for i in range(50):
                gate.update(self.crop,i*.05,True)
            self.assertFalse(gate.update(self.crop,2.5,**kwargs)['ready'])
            self.assertEqual(gate.update(self.crop,2.55,True)['elapsed'],0)

    def test_frame_gap_prevents_false_stability(self):
        gate=StabilityGate(3)
        gate.update(self.crop,0,True)
        result=gate.update(self.crop,4,True)
        self.assertFalse(result['ready'])
        self.assertEqual(result['reason'],'FRAME_GAP')

    def test_accumulated_exposure_drift_resets_despite_small_pair_difference(self):
        gate=StabilityGate(4)
        result=None
        # Brightness transforms of a real photograph test the anchored comparison.
        for i in range(60):
            photo=cv2.convertScaleAbs(self.crop,alpha=1,beta=i//5)
            result=gate.update(photo,i*.05,True)
        self.assertFalse(result['ready'])
        self.assertLess(result['elapsed'],2.95)

    def test_board_presence_is_required_and_cloth_does_not_arm(self):
        self.assertTrue(board_in_guide(self.raw,self.guide)[0])
        x,y,w,h=self.guide
        self.assertFalse(board_in_guide(self.raw,(x+round(.15*w),y,w,h))[0])
        cloth=self.raw[:100,:300]
        self.assertFalse(board_in_guide(cloth,(0,0,300,100))[0])

    def test_real_board_quality_and_invalid_timestamps(self):
        good,metrics=frame_quality(self.crop)
        self.assertTrue(good,metrics)
        gate=StabilityGate(4)
        gate.update(self.crop,1,True)
        self.assertEqual(gate.update(self.crop,.5,True)['reason'],'TIMESTAMP_ERROR')


if __name__=='__main__':
    unittest.main()
