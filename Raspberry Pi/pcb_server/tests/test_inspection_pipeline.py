"""Workflow ordering tests; fake drivers are not PCB image recognition tests."""
import unittest
from inspection_pipeline.engine import run_cycle, StageResult


class FlowTests(unittest.TestCase):
    def cycle(self, presence='pass', orientation='pass', sensor=True, camera_error=False):
        calls=[]

        class Conveyor:
            def start(self): calls.append('start')
            def stop(self): calls.append('stop')

        class Sensor:
            def wait_for_board(self, timeout):
                calls.append('sensor')
                return sensor

        def capture(folder):
            calls.append('capture')
            if camera_error:
                raise RuntimeError('Camera disconnected')
            return object()

        class Inspector:
            def presence(self, image):
                calls.append('presence')
                return StageResult(presence,['MISSING_COMPONENT:R3'] if presence=='fail' else [])
            def orientation(self, image):
                calls.append('orientation')
                return StageResult(orientation,['REVERSED_COMPONENT:U2'] if orientation=='fail' else [])

        result=run_cycle(Conveyor(),Sensor(),capture,Inspector(),None,
                         settle_seconds=3,sleep=lambda s:calls.append(('sleep',s)))
        return result,calls

    def test_complete_assembly_cycle_and_hold(self):
        result,calls=self.cycle()
        self.assertEqual(calls,['start','sensor','stop',('sleep',3),'capture','presence','orientation','stop'])
        self.assertEqual(result['status'],'PASS')
        self.assertEqual(result['electrical_test'],'not_performed')

    def test_missing_stops_before_orientation(self):
        result,calls=self.cycle(presence='fail')
        self.assertEqual(result['status'],'FAIL')
        self.assertIn('MISSING_COMPONENT:R3',result['errors'])
        self.assertNotIn('orientation',calls)
        self.assertEqual(result['stages']['orientation']['state'],'skipped')

    def test_uncertain_presence_never_becomes_pass(self):
        result,calls=self.cycle(presence='unknown')
        self.assertEqual(result['status'],'UNKNOWN')
        self.assertNotIn('orientation',calls)

    def test_reverse_orientation_is_final_fail(self):
        result,calls=self.cycle(orientation='fail')
        self.assertEqual(result['status'],'FAIL')
        self.assertIn('REVERSED_COMPONENT:U2',result['errors'])
        self.assertEqual(calls[-1],'stop')

    def test_uncertain_orientation_is_not_a_failed_electrical_test(self):
        result,_=self.cycle(orientation='unknown')
        self.assertEqual(result['status'],'UNKNOWN')
        self.assertEqual(result['electrical_test'],'not_performed')

    def test_sensor_timeout_never_captures(self):
        result,calls=self.cycle(sensor=False)
        self.assertEqual(result['status'],'UNKNOWN')
        self.assertNotIn('capture',calls)
        self.assertEqual(calls[-1],'stop')

    def test_camera_failure_stops_conveyor(self):
        result,calls=self.cycle(camera_error=True)
        self.assertEqual(result['status'],'UNKNOWN')
        self.assertIn('ERROR_CAPTURE',result['errors'])
        self.assertNotIn('presence',calls)
        self.assertEqual(calls[-1],'stop')


if __name__=='__main__':
    unittest.main()
