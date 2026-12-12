#!/usr/bin/env python3
"""Che do QUAY CLIP gia lap 1 lan PASS (12/12/2026) - thay cho dich vu kiem tra trong luc quay.

- Ghi hinh lien tuc tu luc bat (phoi sang 15000 nhu record_clip.py) -> quay duoc ca canh mach di vao.
- App master chay AUTO nhu thuong (PLC, xi lanh, cap nguon, LED dem deu that). Lenh kiem tra KHONG kiem tra:
  cho dung thoi gian + tra dung ket qua/anh cua 1 lan PASS that da luu (ffi/tcp_runs) -> nhip giong het PASS.
- Tu dung ghi hinh --tail giay sau khi tra ket qua LED (thanh chan nang, mach di tiep), luu clip o ffi/clips.
- Khong ghi thu muc ket qua moi, khong dung code kiem tra. Moi mach deu bao PASS -> chi dung mach tot.

Chay tu laptop (tat dich vu kiem tra -> quay -> Ctrl+C -> tu bat lai dich vu):
    ssh -t pi@192.168.10.100 "sudo systemctl stop pcb-tcp; cd /home/pi/PCB && python3 tools/demo_record_server.py; sudo systemctl start pcb-tcp"
Sau do tren app: ket noi lai Raspberry Pi, bam START.
"""
from __future__ import annotations

import argparse
import json
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
from inspection_pipeline.camera import apply_camera_controls, open_stream, rotate_capture  # noqa: E402
from inspection_pipeline.tcp_server import PiInspectionServer, serve  # noqa: E402
from record_clip import open_writer  # noqa: E402

DEFAULT_CONFIG = ROOT / "ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json"


class Recorder(threading.Thread):
    """Giu camera, ghi clip theo thoi gian that; giu khung moi nhat cho lenh capture (Live)."""

    def __init__(self, camera, controls, profile, rotation, out_dir: Path, fps, width, max_s):
        super().__init__(daemon=True)
        self.camera, self.controls, self.profile, self.rotation = camera, controls, profile, rotation
        self.stem = out_dir / f"clip_{datetime.now():%Y%m%d_%H%M%S}"
        self.fps, self.width, self.max_s = fps, width, max_s
        self.latest = None                     # khung goc (chua xoay) moi nhat
        self.stop_at = None                    # monotonic; None = chua hen dung
        self.path, self.error = None, None
        self.ready, self.done = threading.Event(), threading.Event()
        out_dir.mkdir(parents=True, exist_ok=True)

    def stop_after(self, seconds: float):
        when = time.monotonic() + seconds
        self.stop_at = when if self.stop_at is None else min(self.stop_at, when)

    def run(self):
        writer, written, start = None, 0, None
        try:
            cap = open_stream(self.camera, self.controls)
        except Exception as exc:
            self.error = str(exc)
            self.ready.set()
            self.done.set()
            return
        try:
            for _ in range(5):
                cap.read()
            while True:
                ok, frame = cap.read()
                if not ok:
                    self.error = "Camera ngung gui hinh"
                    break
                now = time.monotonic()
                start = start or now
                t = now - start
                self.latest = frame
                self.ready.set()
                if t > self.max_s or (self.stop_at is not None and now >= self.stop_at):
                    break
                out = rotate_capture(frame, self.rotation)
                h, w = out.shape[:2]
                if self.width and w > self.width:
                    out = cv2.resize(out, (self.width, round(h * self.width / w)), interpolation=cv2.INTER_AREA)
                if writer is None:
                    writer, self.path = open_writer(self.stem, self.fps, (out.shape[1], out.shape[0]))
                    print(f"[QUAY] Bat dau ghi: {self.path}", flush=True)
                while written <= t * self.fps:
                    writer.write(out)
                    written += 1
        finally:
            cap.release()
            if writer is not None:
                writer.release()
            self.latest = None
            try:
                apply_camera_controls(self.camera, self.profile)
            except Exception as exc:
                print(f"[QUAY] Canh bao: chua dat lai thong so camera ({exc})", flush=True)
            print(f"[QUAY] Da luu clip: {self.path} ({written / self.fps:.1f} s)"
                  + (f" - {self.error}" if self.error else ""), flush=True)
            self.ready.set()
            self.done.set()


def latest_pass_run(result_root: Path, function: bool) -> Path:
    """Thu muc PASS that gan nhat: function = co digits.png; visual = co result.png."""
    for folder in sorted(result_root.glob("2026*"), reverse=True):
        if folder.name.endswith("_function") != function:
            continue
        need = "digits.png" if function else "result.png"
        try:
            report = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if report.get("status") == "PASS" and (folder / need).exists():
            return folder
    raise RuntimeError(f"Khong tim thay lan PASS {'function' if function else 'visual'} nao trong {result_root}")


def load_replay(folder: Path, image_name: str) -> tuple[dict[str, Any], bytes]:
    report = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    report["output_dir"] = str(folder)
    image = cv2.imread(str(folder / image_name))
    if image is None:
        raise RuntimeError(f"Khong doc duoc {folder / image_name}")
    ok, buffer = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise RuntimeError(f"Khong ma hoa duoc {image_name}")
    return report, buffer.tobytes()


class DemoServer(PiInspectionServer):
    """Giao thuc y het dich vu that (dung lai serve / response_for_request), nhung khong kiem tra."""

    def __init__(self, camera, config_path, result_root, recorder: Recorder, visual_run, function_run, tail):
        super().__init__(camera, config_path, result_root)
        self.recorder, self.tail = recorder, tail
        self.visual, self.visual_jpeg = load_replay(visual_run, "result.png")
        self.function, self.function_jpeg = load_replay(function_run, "digits.png")

    def capture_jpeg(self) -> bytes:
        if not self.recorder.done.is_set():
            frame = self.recorder.latest
            if frame is not None:
                ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ok:
                    return buffer.tobytes()
            raise RuntimeError("Dang quay clip, chua co khung hinh")
        return super().capture_jpeg()          # quay xong: camera ranh, chup that nhu cu

    def _replay(self, report, jpeg, label):
        wait = float(report.get("process_time_ms", 0)) / 1000
        print(f"[GIA LAP] {label}: cho {wait:.1f} s roi tra PASS ({Path(report['output_dir']).name})", flush=True)
        time.sleep(wait)
        return dict(report), jpeg

    def inspect(self):
        return self._replay(self.visual, self.visual_jpeg, "kiem tra linh kien")

    def function_test(self):
        result = self._replay(self.function, self.function_jpeg, "kiem tra LED")
        self.recorder.stop_after(self.tail)
        print(f"[QUAY] Se dung ghi sau {self.tail:g} s (mach di tiep).", flush=True)
        return result


def main() -> int:
    ap = argparse.ArgumentParser(description="Quay clip, gia lap 1 lan PASS (khong kiem tra).")
    ap.add_argument("--camera", default="/dev/video0")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    ap.add_argument("--result-root", type=Path, default=ROOT / "ffi/tcp_runs", help="noi lay lan PASS that")
    ap.add_argument("--visual-run", type=Path, help="thu muc PASS visual cu the (mac dinh: gan nhat)")
    ap.add_argument("--function-run", type=Path, help="thu muc PASS function cu the (mac dinh: gan nhat)")
    ap.add_argument("--tail", type=float, default=10, help="giay ghi tiep sau ket qua LED (mac dinh 10)")
    ap.add_argument("--max", type=float, default=300, help="ghi toi da, giay (mac dinh 300)")
    ap.add_argument("--exposure", type=int, default=15000)
    ap.add_argument("--fps", type=float, default=25)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--out", type=Path, default=ROOT / "ffi/clips")
    a = ap.parse_args()

    config = json.loads(a.config.read_text(encoding="utf-8"))
    profile = config.get("camera_controls") or None
    controls = dict(profile or {}, auto_exposure=1, exposure_time_absolute=a.exposure)
    visual_run = a.visual_run or latest_pass_run(a.result_root, function=False)
    function_run = a.function_run or latest_pass_run(a.result_root, function=True)

    recorder = Recorder(a.camera, controls, profile, config.get("capture_rotation"), a.out, a.fps, a.width, a.max)
    server = DemoServer(a.camera, a.config, a.result_root, recorder, visual_run, function_run, a.tail)
    print(f"CHE DO QUAY CLIP (gia lap PASS) - visual: {visual_run.name} "
          f"({server.visual['process_time_ms'] / 1000:.1f} s), function: {function_run.name} "
          f"({server.function['process_time_ms'] / 1000:.1f} s)", flush=True)
    recorder.start()
    recorder.ready.wait(15)
    if recorder.error:
        print(f"Khong mo duoc camera: {recorder.error}\n-> Dich vu pcb-tcp con chay? (sudo systemctl stop pcb-tcp)")
        return 1
    print("Tren app master: ket noi lai Raspberry Pi roi bam START. Ctrl+C de thoat.", flush=True)
    try:
        serve(server, a.host, a.port)
    except KeyboardInterrupt:
        print("\nThoat che do quay clip.", flush=True)
    except OSError as exc:
        print(f"Khong mo duoc cong {a.port}: {exc} -> dich vu pcb-tcp con chay?", flush=True)
    finally:
        recorder.stop_after(0)
        recorder.done.wait(10)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:              # thoat binh thuong (khong chet vi SIGINT) -> lenh bat lai pcb-tcp van chay
        raise SystemExit(130)
