#!/usr/bin/env python3
"""Ghi hinh camera tram kiem tra thanh clip (chi quay, KHONG kiem tra gi) - dung lam canh minh hoa khung Live.

Chay tren Pi (tu thu muc /home/pi/PCB):
    python3 tools/record_clip.py              # quay 60 s, Ctrl+C de dung som
    python3 tools/record_clip.py -t 90        # quay 90 s
    python3 tools/record_clip.py --exposure 8000   # toi hon (mac dinh 15000)
    python3 tools/record_clip.py --auto       # phoi sang tu dong

Luc quay: TAT nut Live tren app master va khong cho Pi kiem tra (camera chi 1 chuong trinh dung duoc).
Clip luu o ffi/clips/clip_<ngay_gio>.mp4 (khong mo duoc mp4 thi .avi). Xoay anh theo profile (giong app).
Quay xong tra camera ve thong so profile -> lan kiem tra sau khong bi anh huong.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from inspection_pipeline.camera import apply_camera_controls, open_stream, rotate_capture  # noqa: E402

DEFAULT_CONFIG = ROOT / "ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json"


def open_writer(stem: Path, fps: float, size: tuple[int, int]):
    for ext, codec in ((".mp4", "mp4v"), (".avi", "MJPG")):
        path = stem.with_suffix(ext)
        writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*codec), fps, size)
        if writer.isOpened():
            return writer, path
        writer.release()
    raise RuntimeError("Khong tao duoc file video (mp4v / MJPG)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Ghi hinh camera tram kiem tra (chi quay).")
    ap.add_argument("-t", "--seconds", type=float, default=60, help="thoi gian quay, giay (mac dinh 60)")
    ap.add_argument("--camera", default="/dev/video0")
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="profile: lay thong so camera + phep xoay")
    ap.add_argument("--exposure", type=int, default=15000,
                    help="phoi sang tay khi quay (mac dinh 15000: thay ro bo va so LED; profile kiem tra = 70000 bi loa)")
    ap.add_argument("--auto", action="store_true", help="phoi sang tu dong (bo qua --exposure)")
    ap.add_argument("--fps", type=float, default=15, help="fps cua file (khung duoc nhan/bo theo thoi gian that)")
    ap.add_argument("--width", type=int, default=1280, help="chieu rong file (giu ti le)")
    ap.add_argument("--out", type=Path, default=ROOT / "ffi/clips")
    a = ap.parse_args()

    config = json.loads(a.config.read_text(encoding="utf-8"))
    profile = config.get("camera_controls") or None
    rotation = config.get("capture_rotation")
    if a.auto:
        controls = dict(profile or {}, auto_exposure=3)
        controls.pop("exposure_time_absolute", None)
    else:                                     # 12/12/2026: 70000 lam LED loa, 15000 thay ro ca bo lan so
        controls = dict(profile or {}, auto_exposure=1, exposure_time_absolute=a.exposure)

    a.out.mkdir(parents=True, exist_ok=True)
    stem = a.out / f"clip_{datetime.now():%Y%m%d_%H%M%S}"
    try:
        cap = open_stream(a.camera, controls)
    except RuntimeError as exc:
        print(f"Khong mo duoc camera: {exc}\n-> Tat Live tren app master / doi Pi kiem tra xong roi chay lai.")
        return 1
    writer = path = None
    written, grabbed, start = 0, 0, None
    try:
        for _ in range(5):                    # bo vai khung dau (camera dang on dinh)
            cap.read()
        print(f"Dang quay {a.seconds:g} s ... (Ctrl+C de dung som)")
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Camera ngung gui hinh - dung quay.")
                break
            now = time.monotonic()
            start = start or now
            t = now - start
            if t > a.seconds:
                break
            frame = rotate_capture(frame, rotation)
            h, w = frame.shape[:2]
            if a.width and w > a.width:
                frame = cv2.resize(frame, (a.width, round(h * a.width / w)), interpolation=cv2.INTER_AREA)
            if writer is None:
                writer, path = open_writer(stem, a.fps, (frame.shape[1], frame.shape[0]))
            grabbed += 1
            # Ghi theo thoi gian that: camera ~12-30 khung/s khong deu -> lap/bo khung de clip chay dung toc do.
            while written <= t * a.fps:
                writer.write(frame)
                written += 1
    except KeyboardInterrupt:
        print("\nDung theo Ctrl+C.")
    finally:
        cap.release()
        if writer is not None:
            writer.release()
        try:
            apply_camera_controls(a.camera, profile)   # tra ve thong so profile cho lan kiem tra sau
        except RuntimeError as exc:
            print(f"Canh bao: chua dat lai thong so camera ({exc}). Server tu dat lai truoc moi lan chup.")
    if path is None:
        print("Khong ghi duoc khung nao.")
        return 1
    secs = written / a.fps
    print(f"Xong: {path}  ({secs:.1f} s, camera thuc te ~{grabbed / max(secs, 1e-6):.1f} khung/s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
