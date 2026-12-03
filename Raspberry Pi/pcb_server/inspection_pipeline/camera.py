"""Camera helpers shared by the TCP server and dataset capture (P2, 27/11/2026).

* ``apply_camera_controls`` pins V4L2 controls before every capture.  V4L2
  controls reset when the USB camera is replugged or the Pi reboots, so they
  must be re-applied by the program instead of being set once by hand.
* ``capture_jpeg`` keeps the fswebcam command that was verified on the Pi.
* ``rotate_capture`` maps the raw camera frame to the profile's ROI frame.

A config without ``camera_controls`` / ``capture_rotation`` behaves exactly as
before: camera left in its current (auto) mode, image rotated 90 deg clockwise.
"""

from __future__ import annotations

import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Mapping

import cv2

ROTATIONS = {
    "cw": cv2.ROTATE_90_CLOCKWISE,
    "ccw": cv2.ROTATE_90_COUNTERCLOCKWISE,
    "180": cv2.ROTATE_180,
    "none": None,
}
DEFAULT_ROTATION = "cw"   # config_raw.json coordinate system

# Fixed USB setup, camera 5258:4a55, measured 27/11/2026 on the Pi
# (ffi/legacy/usb_trials_2026-11/exposure_test): manual exposure 70000 gave the auto
# brightness with 1.7% clipped board pixels (auto 3.8%) and ~40% less noise.
# The remaining values pin what the camera reported at that time.
FIXED_SETUP_CONTROLS = {
    "auto_exposure": 1,                 # 1 = Manual Mode, 3 = Aperture Priority (auto)
    "exposure_time_absolute": 70000,
    "power_line_frequency": 1,          # 50 Hz mains (Vietnam)
    "gain": 3,
    "brightness": 10,
    "contrast": 256,
    "saturation": 400,
    "gamma": 20,                        # camera chi nhan buoc 10 (18 bi lam tron thanh 20)
    "white_balance_temperature": 4500,
    "sharpness": 125,
    "backlight_compensation": 0,
}

_ANSI = re.compile(r"\x1b\[[0-9;]*m")


def rotate_capture(image, mode: str | None):
    mode = DEFAULT_ROTATION if mode is None else str(mode)
    if mode not in ROTATIONS:
        raise ValueError(f"Unknown capture_rotation {mode!r}; use one of {sorted(ROTATIONS)}")
    code = ROTATIONS[mode]
    return image if code is None else cv2.rotate(image, code)


def _run(command: list[str], timeout: float, timeout_message: str | None = None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(command, check=False, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise RuntimeError(f"{command[0]} is not installed on the Raspberry Pi") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(timeout_message or f"{command[0]} timed out") from exc


def read_camera_controls(device: str, names) -> dict[str, int]:
    done = _run(["v4l2-ctl", "-d", device, "-C", ",".join(names)], timeout=10)
    if done.returncode != 0:
        raise RuntimeError("Cannot read camera controls: " + _ANSI.sub("", done.stderr).strip())
    values = {}
    for line in done.stdout.splitlines():
        key, _, value = line.partition(":")
        value = value.strip().split(" ")[0]
        if key.strip() and value.lstrip("-").isdigit():
            values[key.strip()] = int(value)
    return values


def controls_need_change(device: str, controls: Mapping[str, Any] | None) -> bool:
    """True neu camera dang KHONG o dung thong so (vd vua khoi dong lai / camera_guide de auto)."""
    if not controls:
        return False
    current = read_camera_controls(device, list(controls))
    return any(current.get(str(k)) != int(v) for k, v in controls.items())


def apply_camera_controls(device: str, controls: Mapping[str, Any] | None) -> dict[str, int]:
    """Set controls, then read them back; raise if the camera did not accept them."""
    if not controls:
        return {}
    controls = {str(k): int(v) for k, v in controls.items()}
    # auto_exposure must switch to manual before exposure_time_absolute is writable.
    ordered = [{k: controls[k]} for k in ("auto_exposure",) if k in controls]
    rest = {k: v for k, v in controls.items() if k != "auto_exposure"}
    if rest:
        ordered.append(rest)
    for group in ordered:
        args = ["v4l2-ctl", "-d", device]
        for key, value in group.items():
            args += ["-c", f"{key}={value}"]
        done = _run(args, timeout=10)
        if done.returncode != 0:
            raise RuntimeError("Cannot set camera controls: " + _ANSI.sub("", done.stderr).strip())
    actual = read_camera_controls(device, controls)
    wrong = {k: (v, actual.get(k)) for k, v in controls.items() if actual.get(k) != v}
    if wrong:
        raise RuntimeError(f"Camera did not keep controls (wanted, got): {wrong}")
    return actual


def capture_jpeg(device: str, controls: Mapping[str, Any] | None = None, max_bytes: int = 20 << 20) -> bytes:
    """Capture one fresh full-HD MJPEG frame through fswebcam.

    27/11/2026: ngay sau khi camera chuyen sang phoi sang tay, anh dau tien bi toi du
    thong so doc lai da dung (ffi/datasets/2026-11-27_fixed_dot/ref_01.jpg: sang TB 43.8 so voi ~136).
    Vi vay khi thong so vua bi doi, chup bo mot anh "lam nong" truoc anh that.
    """
    warm_up = controls_need_change(device, controls)
    apply_camera_controls(device, controls)
    if warm_up:
        _fswebcam_once(device, max_bytes)
    return _fswebcam_once(device, max_bytes)


def _fswebcam_once(device: str, max_bytes: int) -> bytes:
    with tempfile.TemporaryDirectory(prefix="pcb_cam_") as temporary:
        target = Path(temporary) / "capture.jpg"
        command = [
            "fswebcam", "-d", device, "-p", "MJPEG", "-r", "1920x1080",
            # Verified on the Pi USB camera: skipping 30 frames can time
            # out intermittently, while one-second settling plus five
            # fresh frames reliably produces a 1920x1080 JPEG.
            "--fps", "30", "-D", "1", "-S", "5", "-F", "1", "--no-banner",
            "--jpeg", "95", str(target),
        ]
        done = _run(command, timeout=30, timeout_message="Camera capture timed out")
        if done.returncode != 0 or not target.is_file():
            message = _ANSI.sub("", done.stderr or done.stdout or "unknown fswebcam error").strip()
            raise RuntimeError(f"Camera capture failed: {message}")
        image = target.read_bytes()
    if not image:
        raise RuntimeError("Camera returned an empty JPEG")
    if len(image) > max_bytes:
        raise RuntimeError("Captured JPEG exceeds the 20 MB protocol limit")
    return image


def open_stream(device: str, controls: Mapping[str, Any] | None = None,
                size: tuple[int, int] = (1920, 1080), fps: int = 30) -> cv2.VideoCapture:
    """Mo camera o che do quay lien tuc (MJPEG) cho kiem tra LED dem.

    Do tren Pi 29/11/2026 (phoi sang tay 70000): 1920x1080 ~12 khung/s, khe lon nhat 0,085 s;
    1280x720 ~14 khung/s. libjpeg in canh bao "Corrupt JPEG data: extraneous bytes" nhung
    khung van giai ma dung. Nguoi goi phai release().
    """
    apply_camera_controls(device, controls)
    cap = cv2.VideoCapture(device, cv2.CAP_V4L2)
    if not cap.isOpened():
        cap.release()
        raise RuntimeError(f"Cannot open camera stream {device}")
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, size[0])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, size[1])
    cap.set(cv2.CAP_PROP_FPS, fps)
    return cap


def iter_frames(cap: cv2.VideoCapture, warm_up: int = 5, clock=None):
    """Sinh (giay_tu_luc_bat_dau, khung_BGR) vo han; nguoi dung tu dung. Bo vai khung dau."""
    clock = clock or time.monotonic
    for _ in range(warm_up):
        cap.read()
    start = clock()
    while True:
        ok, frame = cap.read()
        if not ok:
            raise RuntimeError("Camera stopped streaming")
        yield clock() - start, frame
