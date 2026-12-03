"""Kiem tra chuc nang LED (stage "function", FAIL2) - phan da kiem chung duoc khi CHUA co LED sang that.

- Hinh hoc: tren anh that 2026-11-29_co_hop, bo dat lech van lay dung o chu so DS1 (so voi ref_01).
- Ca luong tren anh that LED TAT, muc hieu chuan gia: phai ra UNKNOWN (khong thay so 0), khong PASS/FAIL.
- Server: anh xa PASS/FAIL/UNKNOWN -> PASS/FAIL2/error; thieu hieu chuan -> error; khong "stage" -> visual nhu cu.
30/11/2026: phat lai video LED sang that (tap phat trien). Chua kiem chung: video du vong, bo khac.
"""
from pathlib import Path
import csv
import json
import unittest

import cv2
import numpy as np

from inspection_pipeline.camera import rotate_capture
from inspection_pipeline.function_test import (align_frame, describe_led, digit_patch, digit_transform,
                                               _led_is_off, led_settings, run_function_test)
from inspection_pipeline.tcp_server import response_for_request

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ffi" / "datasets" / "2026-11-29_co_hop"
CONFIG = DATA / "config_co_hop_DRAFT.json"
LED = ROOT / "ffi" / "datasets" / "2026-11-30_led"


class LedSettingsTests(unittest.TestCase):
    def test_refuses_without_section_or_calibration(self):
        with self.assertRaisesRegex(ValueError, "chưa có mục led_function"):
            led_settings({}, (1080, 1920))
        with self.assertRaisesRegex(ValueError, "chưa hiệu chuẩn"):
            led_settings({"led_function": {"roi": [1037, 112, 147, 217]}}, (1080, 1920))

    def test_refuses_too_small_brightness_gap(self):
        cfg = {"led_function": {"roi": [1037, 112, 147, 217], "off_levels": [100] * 7, "on_levels": [105] * 7}}
        with self.assertRaises(ValueError):
            led_settings(cfg, (1080, 1920))


@unittest.skipUnless(CONFIG.is_file(), "thieu bo du lieu co hop che")
class RealImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        cls.rot = cls.cfg["capture_rotation"]
        cls.ref = rotate_capture(cv2.imread(str(ROOT / cls.cfg["reference"])), cls.rot)
        cls.roi = cls.cfg["led_function"]["roi"]
        x, y, w, h = cls.roi
        cls.ref_patch = cls.ref[y:y + h, x:x + w]

    def test_project_profile_led_settings(self):
        s = led_settings(self.cfg, self.ref.shape)
        self.assertEqual(s["camera_controls"]["exposure_time_absolute"], 1000)
        self.assertEqual(s["slant"], 0.15)

    @unittest.skipUnless((LED / "som_01" / "exp_1000").is_dir(), "thieu video LED")
    def test_replay_real_led_recording(self):
        # TAP PHAT TRIEN (chinh muc hieu chuan tu chinh video nay). Dung phep can co san (nhu server dung
        # phep can cua buoc kiem tra linh kien) vi kep nguon che mep duoi bo -> can lai khong on dinh.
        rows = list(csv.DictReader(open(LED / "som_01" / "exp_1000" / "timestamps.csv", encoding="utf-8")))
        H = np.array(json.loads((LED / "som_01" / "alignment_H.json").read_text(encoding="utf-8"))["H"])
        frames = [(float(r["time_s"]), cv2.imread(str(LED / "som_01" / "exp_1000" / r["file"]))) for r in rows]
        report = run_function_test(frames, self.ref, self.cfg, H=H)
        # Video chi 4 s (chua du 1 vong) -> UNKNOWN, nhung day so doc duoc phai dung thu tu, khong FAIL.
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertEqual(report["reason"], "video_ended_before_complete_cycle")
        self.assertEqual(report["sequence"], [6, 7, 8, 9, 0, 1, 2])
        readable = sum(o["digit"] is not None for o in report["observations"])
        self.assertGreaterEqual(readable, len(report["observations"]) - 2)

        # Phep can lech ~15 px (nhu lan thu TCP 30/11/2026: buoc linh kien can du phong vi kep nguon che bo)
        # -> buoc do lai vi tri o chu so o phoi sang LED phai bu duoc va doc cung day so.
        shifted = H @ np.array([[1, 0, 5.4], [0, 1, -14.6], [0, 0, 1]])
        report = run_function_test(frames, self.ref, self.cfg, H=shifted)
        self.assertEqual(report["sequence"], [6, 7, 8, 9, 0, 1, 2])
        self.assertLessEqual(abs(report["roi_refine"]["dy"] + 15), 3)

    @unittest.skipUnless((LED / "hong_01" / "exp_1000").is_dir(), "thieu video LED loi")
    def test_replay_faulty_led_is_fail2(self):
        # Bo 5 (30/11/2026): du linh kien, LED dut chan - dung yen hinh "8 thieu thanh f", nhoe chap chon.
        # TAP PHAT TRIEN (luat FAIL2 va cach do vi tri chinh theo video nay). Phep can that + lech 15 px.
        rows = list(csv.DictReader(open(LED / "hong_01" / "exp_1000" / "timestamps.csv", encoding="utf-8")))
        frames = [(float(r["time_s"]), cv2.imread(str(LED / "hong_01" / "exp_1000" / r["file"]))) for r in rows]
        H = np.array(json.loads((LED / "hong_01" / "alignment_H.json").read_text(encoding="utf-8"))["H"])
        for name, homography in (("can that", H), ("can lech", H @ np.array([[1, 0, 5.4], [0, 1, -14.6], [0, 0, 1]]))):
            with self.subTest(alignment=name):
                report = run_function_test(frames, self.ref, self.cfg, H=homography)
                self.assertEqual((report["status"], report["reason"]), ("FAIL", "invalid_pattern_1111101"))
                self.assertEqual(describe_led(report), "hiển thị sai: giống số 8 nhưng thiếu thanh f")

    @unittest.skipUnless((LED / "hong_02").is_dir(), "thieu khung LED loi lech 24 px")
    def test_faulty_led_shifted_24px_is_fail2(self):
        # Bo 5 TCP 30/11 toi: o chu so lech dy ~24 px (> refine_margin cu 20) va "light" bao hoa dung o
        # cho thanh d mo -> UNKNOWN. Sau sua (margin 32 + do tinh theo do ro): FAIL dung hinh "8 thieu f".
        frame = rotate_capture(cv2.imread(str(LED / "hong_02" / "first_frame_rotated.png")), self.rot)
        H = np.array(json.loads((LED / "hong_02" / "alignment_H.json").read_text(encoding="utf-8"))["H"])
        report = run_function_test([(i * 0.08, frame) for i in range(40)], self.ref, self.cfg, H=H)
        self.assertEqual((report["status"], report["reason"]), ("FAIL", "invalid_pattern_1111101"))
        self.assertGreaterEqual(report["roi_refine"]["dy"], 22)

    def test_shifted_boards_give_same_digit_patch(self):
        # Do lech bang tuong quan pha (khong dung NCC: do sang thanh LED doi theo anh, vd u1_nguoc_01).
        # 29/11/2026: lech thuc te <= 1,6 px tren ok_01, ok_03, u1_nguoc_01, u2_nguoc_01, ds1_nguoc_01.
        for name in ("ok_01", "ok_03", "u1_nguoc_01", "u2_nguoc_01"):
            with self.subTest(image=name):
                frame = rotate_capture(cv2.imread(str(DATA / f"{name}.jpg")), self.rot)
                H, _ = align_frame(self.ref, frame, self.cfg, 0.4)
                patch = digit_patch(frame, digit_transform(H, self.roi))
                self.assertEqual(patch.shape, self.ref_patch.shape)
                gray = [cv2.cvtColor(i, cv2.COLOR_BGR2GRAY).astype(np.float32) for i in (self.ref_patch, patch)]
                (dx, dy), _ = cv2.phaseCorrelate(*gray)
                self.assertLess(np.hypot(dx, dy), 2.5)

    def test_led_off_real_frames_give_unknown(self):
        cfg = json.loads(json.dumps(self.cfg))
        # Muc hieu chuan GIA chi de chay duoc luong xu ly: thanh LED tat tren anh that da sang 192-247/255
        # nen dat "tat" = muc that - 10, "sang" = 255. Ket qua mong doi: khong doc ra so 0 -> UNKNOWN.
        from led_counter.check_led_counter import segment_levels
        off = segment_levels(self.ref_patch, (0, 0, self.roi[2], self.roi[3]))
        cfg["led_function"].update(off_levels=[v - 10 for v in off], on_levels=[255] * 7, start_timeout=1.0)
        frame = cv2.imread(str(DATA / "ok_01.jpg"))
        frames = [(i * 0.08, frame) for i in range(40)]
        report = run_function_test(frames, self.ref, cfg)
        self.assertEqual(report["status"], "UNKNOWN")
        self.assertEqual(report["reason"], "no_stable_digit_in_start_window")
        self.assertIsNotNone(report["alignment"])


@unittest.skipUnless((LED / "tat_01").is_dir() and (LED / "hong_02").is_dir(), "thieu khung LED tat/sang that")
class LedOffRealFrameTests(unittest.TestCase):
    """Luat led_off (03/12/2026) tren khung that: tat_01 = PLC chua cap nguon (LED tat han), hong_02 = LED sang."""

    @classmethod
    def setUpClass(cls):
        cls.cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        ref = rotate_capture(cv2.imread(str(ROOT / cls.cfg["reference"])), cls.cfg["capture_rotation"])
        cls.s = led_settings(cls.cfg, ref.shape)

    def load(self, name, image):
        frame = cv2.imread(str(LED / name / image))
        H = np.array(json.loads((LED / name / "alignment_H.json").read_text(encoding="utf-8"))["H"])
        return frame, H

    def test_real_led_off_run_is_led_off(self):
        frame, H = self.load("tat_01", "last_frame_rotated.png")
        report = json.loads((LED / "tat_01" / "result_tcp.json").read_text(encoding="utf-8"))
        self.assertTrue(_led_is_off(report["observations"], report["roi_refine"], (frame, None), H, self.s))

    def test_lit_led_is_not_led_off(self):
        # Gia su moi khung deu "blank" (vd doc sai) nhung vung rong quanh o chu so co thanh sang -> van UNKNOWN.
        frame, H = self.load("hong_02", "first_frame_rotated.png")
        rows = [{"reason": "blank"}] * 40
        self.assertFalse(_led_is_off(rows, {"light": 0.1}, (frame, None), H, self.s))

    def test_missing_evidence_stays_unknown(self):
        frame, H = self.load("tat_01", "last_frame_rotated.png")
        report = json.loads((LED / "tat_01" / "result_tcp.json").read_text(encoding="utf-8"))
        rows, refine = report["observations"], report["roi_refine"]
        self.assertFalse(_led_is_off(rows[:5], refine, (frame, None), H, self.s))           # qua it khung
        self.assertFalse(_led_is_off(rows, None, (frame, None), H, self.s))                 # khong do duoc vi tri
        self.assertFalse(_led_is_off(rows + [{"reason": "ambiguous_segments"}], refine, (frame, None), H, self.s))
        self.assertFalse(_led_is_off(rows, dict(refine, light=0.9), (frame, None), H, self.s))


class FakeServer:
    def __init__(self, status, reason, sequence):
        self.report = {"status": status, "reason": reason, "sequence": sequence,
                       "output_dir": "/x/20261129_130000_000001_function", "process_time_ms": 9000.0}

    def function_test(self):
        return dict(self.report), b"jpeg"

    def inspect(self):
        raise AssertionError("visual inspect must not run for stage=function")


class FunctionResponseTests(unittest.TestCase):
    def reply(self, status, reason, sequence=(), stage="function"):
        return response_for_request(FakeServer(status, reason, list(sequence)),
                                    {"id": 5, "cmd": "inspect", "stage": stage})

    def test_pass(self):
        r, img = self.reply("PASS", "observed_0_to_9_to_0", range(10))
        self.assertEqual((r["status"], r["result"], r["stage"]), ("ok", "PASS", "function"))
        self.assertNotIn("defect", r)
        self.assertEqual(img, b"jpeg")

    def test_fail_is_fail2(self):
        r, _ = self.reply("FAIL", "wrong_order_expected_4_got_6", [0, 1, 2, 3])
        self.assertEqual((r["status"], r["result"]), ("ok", "FAIL2"))
        self.assertEqual(r["defect"], "LED đếm sai thứ tự (chờ 4, thấy 6); đã thấy 0 → 1 → 2 → 3")

    def test_unknown_not_classified(self):
        r, _ = self.reply("UNKNOWN", "zero_not_observed_in_start_window")
        self.assertEqual(r["status"], "error")
        self.assertNotIn("result", r)

    def test_not_calibrated_is_error(self):
        class Uncalibrated(FakeServer):
            def function_test(self):
                raise ValueError("LED chưa hiệu chuẩn: cần ảnh LED tắt và LED sáng số 8 thật.")
        r, img = response_for_request(Uncalibrated("PASS", "", []), {"id": 6, "cmd": "inspect", "stage": "function"})
        self.assertEqual((r["status"], r["stage"]), ("error", "function"))
        self.assertIn("chưa hiệu chuẩn", r["message"])
        self.assertIsNone(img)

    def test_unknown_stage_rejected(self):
        r, _ = self.reply("PASS", "", stage="power")
        self.assertEqual(r["status"], "error")

    def test_no_stage_still_runs_visual(self):
        class Visual(FakeServer):
            def inspect(self):
                return {"status": "PASS", "errors": [], "output_dir": "/x/run", "process_time_ms": 1.0}, b"v"
        r, img = response_for_request(Visual("", "", []), {"id": 7, "cmd": "inspect"})
        self.assertEqual((r["result"], img), ("PASS", b"v"))
        self.assertNotIn("stage", r)

    def test_held_digit_defect_has_single_led_prefix(self):
        r, _ = self.reply("FAIL", "digit_7_held_too_long", [0, 1])
        self.assertEqual(r["defect"], "LED đứng ở số 7 quá lâu; đã thấy 0 → 1")

    def test_led_off_is_fail2(self):
        r, _ = self.reply("FAIL", "led_off")
        self.assertEqual((r["status"], r["result"], r["stage"]), ("ok", "FAIL2", "function"))
        self.assertEqual(r["defect"], "LED không sáng (đã cấp nguồn nhưng không thanh nào sáng)")
        self.assertIsNone(r["led_last_digit"])

    def test_led_last_digit(self):
        server = FakeServer("FAIL", "invalid_pattern_1111101", [3, 4])
        server.report["observations"] = [{"digit": 3}, {"digit": 4}, {"digit": None}]
        r, _ = response_for_request(server, {"id": 8, "cmd": "inspect", "stage": "function"})
        self.assertEqual(r["led_last_digit"], 4)

    def test_visual_stage_echoed_when_requested(self):
        class Visual(FakeServer):
            def inspect(self):
                return {"status": "FAIL", "errors": [], "output_dir": "/x/run", "process_time_ms": 1.0}, b"v"
        r, _ = response_for_request(Visual("", "", []), {"id": 9, "cmd": "inspect", "stage": "visual"})
        self.assertEqual((r["stage"], r["result"]), ("visual", "FAIL1"))

    def test_invalid_pattern_server_reply_is_fail2(self):
        r, _ = self.reply("FAIL", "invalid_pattern_1111101")
        self.assertEqual((r["status"], r["result"]), ("ok", "FAIL2"))
        self.assertEqual(r["defect"], "LED hiển thị sai: giống số 8 nhưng thiếu thanh f")

    def test_describe(self):
        self.assertEqual(describe_led({"reason": "digit_7_held_too_long", "sequence": [0, 1]}),
                         "đứng ở số 7 quá lâu; đã thấy 0 → 1")
        self.assertEqual(describe_led({"reason": "observed_full_cycle_from_3",
                                       "sequence": [3, 4, 5, 6, 7, 8, 9, 0, 1, 2, 3]}),
                         "đếm đủ 1 vòng: 3 → 4 → 5 → 6 → 7 → 8 → 9 → 0 → 1 → 2 → 3")


if __name__ == "__main__":
    unittest.main()
