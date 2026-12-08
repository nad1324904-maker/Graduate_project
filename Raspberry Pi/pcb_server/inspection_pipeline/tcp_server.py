"""TCP server for the PC test UI and the single-board PCB inspection flow.

The PC is a TCP client.  This process runs on the Raspberry Pi, owns the USB
camera, and exposes three commands:

* ``ping``: verify the protocol connection;
* ``capture``: capture one JPEG from the configured V4L2 camera;
* ``inspect``: capture one image, run presence then orientation, and return
  the final assembly result.

The server deliberately does not control GPIO, conveyor, SCARA, or power.
``inspect`` with ``"stage": "function"`` only OBSERVES the 7-segment LED counting
(FAIL2) while the PLC powers the PCB; without ``stage`` the visual check runs as before.  ``UNKNOWN`` is returned as a protocol error rather than
being converted to PASS/FAIL, so the PC UI never records an uncertain board as
a final classification.
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import socket
import struct
import sys
import time
from typing import Any

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.check_orientation import COLOR, LABEL
from inspection_pipeline.camera import (DEFAULT_ROTATION, apply_camera_controls, capture_jpeg, iter_frames,
                                         open_stream, rotate_capture)
from inspection_pipeline.engine import inspect_assembly
from inspection_pipeline.function_test import describe_led, digit_montage, led_settings, run_function_test
from inspection_pipeline.run import AssemblyInspector


MAX_JSON = 1 << 20
MAX_IMAGE = 20 << 20
ALIGNMENT_MAX_AGE_S = 300   # stage function dung lai phep can cua lan kiem tra linh kien trong 5 phut


class ProtocolError(ValueError):
    """A peer sent a malformed or oversized protocol packet."""


def recv_exact(conn: socket.socket, size: int) -> bytes:
    """Read exactly *size* bytes or raise ConnectionError."""
    chunks: list[bytes] = []
    remaining = size
    while remaining:
        chunk = conn.recv(remaining)
        if not chunk:
            raise ConnectionError("PC closed the connection")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def recv_json(conn: socket.socket) -> dict[str, Any]:
    """Read the length-prefixed UTF-8 JSON request used by pi_tcp_test_ui.py."""
    (size,) = struct.unpack(">I", recv_exact(conn, 4))
    if not 0 < size <= MAX_JSON:
        raise ProtocolError(f"Invalid JSON size: {size}")
    try:
        message = json.loads(recv_exact(conn, size).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("Request is not valid UTF-8 JSON") from exc
    if not isinstance(message, dict):
        raise ProtocolError("Request JSON must be an object")
    return message


def send_packet(conn: socket.socket, message: dict[str, Any], image: bytes | None = None) -> None:
    """Send one JSON response and, optionally, the raw JPEG payload after it."""
    if image is not None:
        if len(image) > MAX_IMAGE:
            raise ValueError("Captured image exceeds the 20 MB protocol limit")
        message = dict(message, image_size=len(image))
    data = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(data) > MAX_JSON:
        raise ValueError("Response JSON exceeds the 1 MB protocol limit")
    conn.sendall(struct.pack(">I", len(data)) + data + (image or b""))


def safe_timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S_%f")


class PiInspectionServer:
    """Camera adapter and inspection executor; networking remains outside it."""

    def __init__(self, camera: str, config_path: Path, result_root: Path):
        self.camera = camera
        self.config_path = config_path.resolve()
        self.result_root = result_root.resolve()
        self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        # P2 (27/11/2026): profile chon phep xoay va thong so camera.
        # Config cu khong co hai khoa nay -> xoay 90 do CW, camera de nguyen.
        self.rotation = self.config.get("capture_rotation", DEFAULT_ROTATION)
        self.camera_controls = self.config.get("camera_controls") or None

        reference_path = (ROOT / self.config["reference"]).resolve()
        raw_reference = cv2.imread(str(reference_path))
        if raw_reference is None:
            raise RuntimeError(f"Cannot read reference image: {reference_path}")
        # ROIs are stored in the rotated coordinate system of the profile.
        self.reference = rotate_capture(raw_reference, self.rotation)
        if self.config.get("image_size") != [self.reference.shape[1], self.reference.shape[0]]:
            raise RuntimeError("Reference dimensions differ from ROI configuration")
        # Phep can cua lan kiem tra linh kien gan nhat, dung lai cho stage "function" (bo bi chan, khong dich).
        self.last_alignment: dict[str, Any] | None = None

    def capture_jpeg(self) -> bytes:
        """Capture a fresh full-HD MJPEG frame through fswebcam.

        fswebcam is deliberately used instead of cv2.VideoCapture because this
        USB camera has previously opened in OpenCV but timed out on ``read``.
        Profile camera controls are re-applied before every capture.
        """
        return capture_jpeg(self.camera, self.camera_controls, MAX_IMAGE)

    def function_test(self) -> tuple[dict[str, Any], bytes | None]:
        """stage "function": PCB dang duoc cap nguon, quay lien tuc va kiem tra LED dem 0 -> 9 -> 0.

        Tu choi truoc khi mo camera neu profile chua hieu chuan LED. Luu ket qua vao thu muc moi.
        OpenCV VideoCapture (khong phai fswebcam): xem ghi chu rui ro o capture_jpeg.
        """
        started = time.monotonic()
        led_settings(self.config, self.reference.shape)
        # Can chinh o phoi sang cua profile, roi ha phoi sang rieng cho LED (led_function.camera_controls).
        # Lan chup linh kien ke tiep tu dat lai thong so profile (capture_jpeg, co anh lam nong).
        led_controls = dict(self.camera_controls or {}, **self.config["led_function"].get("camera_controls", {}))
        cached = self.last_alignment
        if cached is not None and time.monotonic() - cached["time"] > ALIGNMENT_MAX_AGE_S:
            cached = None
        cap = open_stream(self.camera, self.camera_controls)
        try:
            report = run_function_test(iter_frames(cap), self.reference, self.config,
                                       after_align=lambda: apply_camera_controls(self.camera, led_controls),
                                       H=cached["H"] if cached else None)
        finally:
            cap.release()

        folder = self.result_root / (safe_timestamp() + "_function")
        folder.mkdir(parents=True, exist_ok=False)
        images = {key: report.pop(key) for key in ("first_frame", "last_frame", "last_patch")}
        # Anh tra ve app: ghep o chu so 0..9 (moi so luc vua on dinh); khong co so nao -> khung cuoi nhu cu.
        images["digits"] = digit_montage(report["status"], report["sequence"], report.pop("digit_shots", []),
                                         "" if report["status"] == "PASS" else report["reason"],
                                         fail_patch=images["last_patch"])
        for key, image in images.items():
            if image is not None and not cv2.imwrite(str(folder / f"{key}.png"), image):
                raise RuntimeError(f"Cannot save {key}")
        report["alignment_source"] = (f"visual_stage ({time.monotonic() - cached['time']:.0f} s truoc)"
                                      if cached else "first_frame")
        report.update(stage="function", output_dir=str(folder),
                      process_time_ms=round((time.monotonic() - started) * 1000, 1))
        (folder / "result.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        shown = next((images[k] for k in ("digits", "last_frame", "first_frame") if images[k] is not None), None)
        jpeg = None
        if shown is not None:
            encoded, buffer = cv2.imencode(".jpg", shown, [cv2.IMWRITE_JPEG_QUALITY, 85])
            jpeg = buffer.tobytes() if encoded else None
        return report, jpeg

    def inspect(self) -> tuple[dict[str, Any], bytes]:
        """Capture, analyze, and save a new result folder without overwriting data.

        Returns the full result (also saved as result.json) and the annotated
        result image as JPEG for the PC.
        """
        started = time.monotonic()
        jpeg = self.capture_jpeg()
        captured = cv2.imdecode(np.frombuffer(jpeg, dtype=np.uint8), cv2.IMREAD_COLOR)
        if captured is None:
            raise RuntimeError("Captured JPEG cannot be decoded by OpenCV")

        image = rotate_capture(captured, self.rotation)
        inspector = AssemblyInspector(self.reference, self.config)
        result = inspect_assembly(image, inspector)
        if inspector.align_H is not None and (inspector.align_info or {}).get("ok"):
            self.last_alignment = {"H": inspector.align_H, "time": time.monotonic()}
        result.update(
            scope="assembly_presence_and_orientation",
            electrical_test="not_performed",
            capture_mode="usb_camera",
            input=self.camera,
            capture_rotation=self.rotation,
            camera_controls=self.camera_controls,
            reference=str((ROOT / self.config["reference"]).resolve()),
        )

        folder = self.result_root / safe_timestamp()
        folder.mkdir(parents=True, exist_ok=False)
        if not cv2.imwrite(str(folder / "capture.jpg"), captured):
            raise RuntimeError("Cannot save captured JPEG")
        visual = inspector.visualization(image, result)
        if not cv2.imwrite(str(folder / "result.png"), visual):
            raise RuntimeError("Cannot save inspection visualization")
        encoded, visual_jpeg = cv2.imencode(".jpg", visual, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not encoded:
            raise RuntimeError("Cannot encode inspection visualization")
        result["output_dir"] = str(folder)
        result["process_time_ms"] = round((time.monotonic() - started) * 1000, 1)
        (folder / "result.json").write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        return result, visual_jpeg.tobytes()


# Ma loi cua pipeline -> chu de doc tren app master (truong "defect").
DEFECT_TEXT = {
    "MISSING_COMPONENT": "thiếu",
    "REVERSED_COMPONENT": "ngược chiều",
    "PRESENCE_UNCERTAIN": "chưa chắc có/thiếu",
    "ORIENTATION_UNCERTAIN": "chưa chắc chiều",
}


def describe_errors(errors: list[str]) -> str:
    """['MISSING_COMPONENT:R3', 'MISSING_COMPONENT:R7', 'REVERSED_COMPONENT:U1']
    -> 'thiếu R3, R7; ngược chiều U1'. Ma la (vd ERROR_PRESENCE) giu nguyen."""
    groups: dict[str, list[str]] = {}
    for error in errors:
        code, _, name = error.partition(":")
        names = groups.setdefault(DEFECT_TEXT.get(code, code), [])
        if name:
            names.append(name)
    return "; ".join(f"{label} {', '.join(names)}" if names else label for label, names in groups.items())


def led_last_digit(report: dict[str, Any]) -> int | None:
    """So cuoi cung LED hien thi ro (03/12/2026, giao thuc nhom chot); None neu chua doc duoc so nao."""
    digits = [row["digit"] for row in report.get("observations", []) if row.get("digit") is not None]
    return int(digits[-1]) if digits else None


def function_response(server: PiInspectionServer, request_id: int) -> tuple[dict[str, Any], bytes | None]:
    """stage "function": PASS / FAIL2 (LED dem sai) / error (chua hieu chuan, camera, UNKNOWN)."""
    try:
        report, jpeg = server.function_test()
    except Exception as exc:
        return {"id": request_id, "cmd": "inspect", "stage": "function", "status": "error",
                "message": str(exc)}, None
    common = {"run_id": Path(report["output_dir"]).name, "process_time_ms": report["process_time_ms"],
              "led_last_digit": led_last_digit(report)}
    text = describe_led(report)
    if report["status"] == "UNKNOWN":
        return {"id": request_id, "cmd": "inspect", "stage": "function", "status": "error",
                "message": f"Kiểm tra LED không chắc chắn ({text}); PCB chưa được phân loại.",
                **common}, jpeg
    response = {"id": request_id, "cmd": "inspect", "stage": "function", "status": "ok",
                "result": "PASS" if report["status"] == "PASS" else "FAIL2"}
    if report["status"] != "PASS":
        response["defect"] = f"LED {text}"
    response.update(common, electrical_test="led_counter")
    return response, jpeg


def response_for_request(server: PiInspectionServer, request: dict[str, Any]) -> tuple[dict[str, Any], bytes | None]:
    """Return a protocol response while preserving the client request id."""
    request_id = request.get("id")
    if not isinstance(request_id, int):
        return {"id": request_id, "status": "error", "message": "Request requires integer id"}, None

    command = request.get("cmd")
    if command == "ping":
        return {"id": request_id, "status": "ok", "cmd": "ping"}, None
    if command == "capture":
        try:
            image = server.capture_jpeg()
        except Exception as exc:  # User-facing hardware errors must remain protocol responses.
            return {"id": request_id, "status": "error", "message": str(exc)}, None
        return {"id": request_id, "status": "ok", "cmd": "capture"}, image
    if command == "inspect":
        # Khong co "stage" (app master hien tai) = "visual": giu nguyen hanh vi cu.
        stage = request.get("stage", "visual")
        # 03/12/2026 (giao thuc nhom chot): request co "stage" thi phan hoi visual cung ghi "stage":"visual".
        # Request khong co stage (app cu) thi phan hoi y nhu truoc.
        echo = {"stage": "visual"} if "stage" in request else {}
        if stage == "function":
            return function_response(server, request_id)
        if stage != "visual":
            return {"id": request_id, "cmd": "inspect", "status": "error",
                    "message": f"Unknown stage: {stage!r} (visual | function)"}, None
        try:
            inspection, visual_jpeg = server.inspect()
        except Exception as exc:
            return {"id": request_id, "cmd": "inspect", **echo, "status": "error", "message": str(exc)}, None

        # Phan hoi gon cho app master (no in moi truong them ra o ket qua); ma loi day du
        # (errors), stages, diem tung ROI nam trong result.json o thu muc run_id tren Pi.
        state = inspection["status"]
        errors = inspection.get("errors", [])
        common = {
            "run_id": Path(inspection["output_dir"]).name,
            "process_time_ms": inspection["process_time_ms"],
        }
        # UI v1 only accepts PASS / FAIL1 / FAIL2.  FAIL2 is reserved for the
        # future electrical LED-counter test, so all present visual failures
        # are FAIL1.  Never classify UNKNOWN as a final board result.
        if state == "PASS":
            ui_result = "PASS"
        elif state == "FAIL":
            ui_result = "FAIL1"
        else:
            reason = describe_errors(errors) or "không rõ"
            return {
                "id": request_id,
                "cmd": "inspect",
                **echo,
                "status": "error",
                "message": f"Kiểm tra không chắc chắn ({reason}); PCB chưa được phân loại.",
                "pipeline_status": state,
                **common,
            }, visual_jpeg

        response = {"id": request_id, "cmd": "inspect", **echo, "status": "ok", "result": ui_result}
        if errors:
            response["defect"] = describe_errors(errors)
        response.update(common, electrical_test="not_performed")
        return response, visual_jpeg
    return {"id": request_id, "status": "error", "message": f"Unknown command: {command!r}"}, None


def serve(server: PiInspectionServer, host: str, port: int) -> None:
    """Serve sequential UI requests; one TCP connection may issue many commands."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((host, port))
        listener.listen(4)
        print(f"PCB TCP server listening on {host}:{port}; camera={server.camera}", flush=True)
        while True:
            connection, address = listener.accept()
            print(f"PC connected: {address[0]}:{address[1]}", flush=True)
            with connection:
                connection.settimeout(45)
                while True:
                    try:
                        request = recv_json(connection)
                        response, image = response_for_request(server, request)
                        send_packet(connection, response, image)
                        print(f"{request.get('cmd')!r} -> {response.get('status')}", flush=True)
                    except (ConnectionError, socket.timeout):
                        print(f"PC disconnected: {address[0]}:{address[1]}", flush=True)
                        break
                    except ProtocolError as exc:
                        try:
                            send_packet(connection, {"id": None, "status": "error", "message": str(exc)})
                        except OSError:
                            pass
                        break
                    except OSError as exc:
                        print(f"Connection error: {exc}", flush=True)
                        break


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", default="/dev/video0", help="Pi V4L2 camera device")
    parser.add_argument("--host", default="0.0.0.0", help="Address to listen on")
    parser.add_argument("--port", type=int, default=5000, help="TCP port (1-65535)")
    parser.add_argument("--config", type=Path, default=ROOT / "inspection_pipeline/config_raw.json")
    parser.add_argument("--result-root", type=Path, default=ROOT / "ffi/tcp_runs")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be from 1 to 65535")
    try:
        server = PiInspectionServer(args.camera, args.config, args.result_root)
    except Exception as exc:
        parser.error(str(exc))
    try:
        serve(server, args.host, args.port)
    except KeyboardInterrupt:
        print("\nPCB TCP server stopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
