"""Kiem thu logic camera (P2, 27/11/2026) bang subprocess gia lap, khong can phan cung."""
from pathlib import Path
import json
import subprocess
import unittest
from unittest import mock

import numpy as np

from inspection_pipeline import camera
from inspection_pipeline.tcp_server import PiInspectionServer

ROOT = Path(__file__).resolve().parents[1]


class FakeV4L2:
    """Ghi lai lenh, giu trang thai control, tra ve dung dinh dang 'v4l2-ctl -C'."""

    def __init__(self, ignore=()):
        self.calls, self.state, self.ignore = [], {}, set(ignore)

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        if command[0] == "v4l2-ctl" and "-c" in command:
            for i, arg in enumerate(command):
                if arg == "-c":
                    key, value = command[i + 1].split("=")
                    if key not in self.ignore:
                        self.state[key] = int(value)
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[0] == "v4l2-ctl" and "-C" in command:
            names = command[command.index("-C") + 1].split(",")
            out = "".join(f"{n}: {self.state.get(n, 0)}\n" for n in names)
            return subprocess.CompletedProcess(command, 0, out, "")
        if command[0] == "fswebcam":
            Path(command[-1]).write_bytes(b"\xff\xd8fake\xff\xd9")
            return subprocess.CompletedProcess(command, 0, "", "")
        raise AssertionError(command)


class CameraControlTests(unittest.TestCase):
    def test_manual_exposure_set_before_exposure_time(self):
        fake = FakeV4L2()
        with mock.patch.object(camera.subprocess, "run", fake):
            camera.apply_camera_controls("/dev/video0", camera.FIXED_SETUP_CONTROLS)
        sets = [c for c in fake.calls if "-c" in c]
        self.assertEqual(sets[0][-1], "auto_exposure=1")
        self.assertIn("exposure_time_absolute=70000", sets[1])

    def test_control_not_kept_raises(self):
        fake = FakeV4L2(ignore={"exposure_time_absolute"})
        with mock.patch.object(camera.subprocess, "run", fake):
            with self.assertRaises(RuntimeError):
                camera.apply_camera_controls("/dev/video0", {"auto_exposure": 1, "exposure_time_absolute": 70000})

    def test_capture_warms_up_when_controls_changed(self):
        fake = FakeV4L2()                       # camera dang o thong so khac -> can doi
        with mock.patch.object(camera.subprocess, "run", fake):
            data = camera.capture_jpeg("/dev/video0", {"auto_exposure": 1})
        self.assertTrue(data.startswith(b"\xff\xd8"))
        # doc truoc, dat, doc lai, chup lam nong, chup that
        self.assertEqual([c[0] for c in fake.calls], ["v4l2-ctl", "v4l2-ctl", "v4l2-ctl", "fswebcam", "fswebcam"])

    def test_capture_no_warm_up_when_already_set(self):
        fake = FakeV4L2()
        fake.state["auto_exposure"] = 1         # da dung thong so tu lan truoc
        with mock.patch.object(camera.subprocess, "run", fake):
            camera.capture_jpeg("/dev/video0", {"auto_exposure": 1})
        self.assertEqual([c[0] for c in fake.calls].count("fswebcam"), 1)

    def test_no_controls_leaves_camera_untouched(self):
        fake = FakeV4L2()
        with mock.patch.object(camera.subprocess, "run", fake):
            camera.capture_jpeg("/dev/video0", None)
        self.assertEqual([c[0] for c in fake.calls], ["fswebcam"])

    def test_fswebcam_error_has_no_ansi_codes(self):
        def failing(command, **kwargs):
            return subprocess.CompletedProcess(command, 1, "", "\x1b[31mVIDIOC_S_INPUT: Device busy\x1b[0m")
        with mock.patch.object(camera.subprocess, "run", failing):
            with self.assertRaises(RuntimeError) as ctx:
                camera.capture_jpeg("/dev/video0")
        self.assertNotIn("\x1b", str(ctx.exception))

    def test_rotation(self):
        image = np.zeros((2, 3), np.uint8)
        self.assertEqual(camera.rotate_capture(image, None).shape, (3, 2))      # mac dinh cw
        self.assertEqual(camera.rotate_capture(image, "180").shape, (2, 3))
        with self.assertRaises(ValueError):
            camera.rotate_capture(image, "45")


class ServerProfileTests(unittest.TestCase):
    def test_old_config_keeps_clockwise_and_no_controls(self):
        server = PiInspectionServer("/dev/video0", ROOT / "inspection_pipeline/config_raw.json", ROOT / "outputs")
        self.assertEqual(server.rotation, "cw")
        self.assertIsNone(server.camera_controls)

    def test_profile_keys_are_read(self):
        cfg_path = ROOT / "ffi/legacy/usb_trials_2026-11/config_111_180_P2_DRAFT.json"
        if not cfg_path.is_file():
            self.skipTest("thieu config nhap P2")
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        cfg.update(capture_rotation="180", camera_controls={"auto_exposure": 1})
        tmp = ROOT / "outputs" / "_tmp_test_profile.json"
        tmp.write_text(json.dumps(cfg), encoding="utf-8")
        try:
            server = PiInspectionServer("/dev/video0", tmp, ROOT / "outputs")
        finally:
            tmp.unlink()
        self.assertEqual(server.rotation, "180")
        self.assertEqual(server.reference.shape[:2], (1080, 1920))
        self.assertEqual(server.camera_controls, {"auto_exposure": 1})


if __name__ == "__main__":
    unittest.main()
