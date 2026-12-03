"""Phan hoi TCP cua lenh inspect theo giao thuc app master (Graduate_project/Raspberry Pi/README.md).

Dung server gia (khong can camera): kiem tra cmd, anh JPEG gui kem, truong defect gon,
khong gui khoi stages, UNKNOWN -> status error (khong phan loai).
"""
import json
import unittest

from inspection_pipeline.tcp_server import describe_errors, response_for_request

JPEG = b"\xff\xd8fake-jpeg\xff\xd9"


class FakeServer:
    def __init__(self, status, errors):
        self.result = {"status": status, "errors": errors, "stages": {"presence": {"details": "x" * 100}},
                       "output_dir": "/home/pi/PCB/ffi/tcp_runs/20261129_120000_000001", "process_time_ms": 2500.0}

    def inspect(self):
        return dict(self.result), JPEG


class InspectResponseTests(unittest.TestCase):
    def reply(self, status, errors):
        return response_for_request(FakeServer(status, errors), {"id": 7, "cmd": "inspect"})

    def test_pass(self):
        r, img = self.reply("PASS", [])
        self.assertEqual((r["id"], r["cmd"], r["status"], r["result"]), (7, "inspect", "ok", "PASS"))
        self.assertNotIn("defect", r)
        self.assertNotIn("stages", r)
        self.assertEqual(r["run_id"], "20261129_120000_000001")
        self.assertEqual(r["process_time_ms"], 2500.0)
        self.assertEqual(img, JPEG)

    def test_fail_has_readable_defect(self):
        r, img = self.reply("FAIL", ["MISSING_COMPONENT:R3", "MISSING_COMPONENT:R7"])
        self.assertEqual((r["status"], r["result"], r["defect"]), ("ok", "FAIL1", "thiếu R3, R7"))
        self.assertNotIn("errors", r)   # ma loi day du chi luu trong result.json tren Pi
        self.assertEqual(img, JPEG)

    def test_unknown_is_not_classified(self):
        r, img = self.reply("UNKNOWN", ["PRESENCE_UNCERTAIN:R5"])
        self.assertEqual((r["cmd"], r["status"]), ("inspect", "error"))
        self.assertNotIn("result", r)
        self.assertIn("chưa chắc có/thiếu R5", r["message"])
        self.assertEqual(img, JPEG)

    def test_camera_error(self):
        class Broken:
            def inspect(self):
                raise RuntimeError("camera treo")
        r, img = response_for_request(Broken(), {"id": 3, "cmd": "inspect"})
        self.assertEqual((r["id"], r["cmd"], r["status"], r["message"]), (3, "inspect", "error", "camera treo"))
        self.assertIsNone(img)

    def test_reply_is_small(self):
        r, _ = self.reply("FAIL", [f"MISSING_COMPONENT:R{i}" for i in range(1, 10)])
        self.assertLess(len(json.dumps(r, ensure_ascii=False).encode()), 2000)


class DescribeErrorsTests(unittest.TestCase):
    def test_groups_and_unknown_codes(self):
        self.assertEqual(describe_errors(["REVERSED_COMPONENT:U1", "REVERSED_COMPONENT:U2"]), "ngược chiều U1, U2")
        self.assertEqual(describe_errors(["MISSING_COMPONENT:R3", "REVERSED_COMPONENT:U1"]),
                         "thiếu R3; ngược chiều U1")
        self.assertEqual(describe_errors(["ERROR_PRESENCE"]), "ERROR_PRESENCE")
        self.assertEqual(describe_errors([]), "")


if __name__ == "__main__":
    unittest.main()
