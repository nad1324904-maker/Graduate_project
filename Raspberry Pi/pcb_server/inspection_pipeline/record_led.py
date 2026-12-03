"""Ghi chuoi khung hinh lien tuc (LED dem) de hieu chuan va thu lai kiem tra chuc nang tren laptop.

Chay tren Pi (phai dung server truoc vi server giu camera):
    sudo systemctl stop pcb-tcp
    cd ~/PCB && python3 -B inspection_pipeline/record_led.py --out ffi/datasets/<ngay>_led/b1_01 --seconds 20
    sudo systemctl start pcb-tcp

Dem nguoc --delay giay (mac dinh 3) roi moi ghi; cap nguon 5V ngay khi thay DANG GHI (de co ca khung tat va
khung dem 0 -> 9). Khung luu nguyen goc camera (CHUA xoay), JPEG; thoi gian o timestamps.csv.
Khong ghi de thu muc da co.

--exposures 20000 8000 3000 ...: trong MOT lan cap nguon, ghi lan luot --seconds giay o moi muc
exposure_time_absolute (camera doi thong so khi dang quay, bo 0,5 s dau moi muc), luu vao out/exp_<muc>/.
30/11/2026: o muc 70000 cua profile, LED do sang bi loang trang, khong doc duoc thanh nao sang.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path
import sys

import cv2

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from inspection_pipeline.camera import apply_camera_controls, iter_frames, open_stream  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="thu muc MOI de luu khung hinh")
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--delay", type=float, default=3.0, help="dem nguoc truoc khi ghi (giay)")
    parser.add_argument("--exposures", type=int, nargs="+", metavar="E",
                        help="thu nhieu muc exposure_time_absolute (80..100000), moi muc --seconds giay")
    parser.add_argument("--camera", default="/dev/video0")
    parser.add_argument("--config", type=Path,
                        default=ROOT / "ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json",
                        help="lay camera_controls tu profile")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 60:
        parser.error("--seconds trong khoang 1..60")
    if not 0 <= args.delay <= 30:
        parser.error("--delay trong khoang 0..30")
    out = args.out if args.out.is_absolute() else ROOT / args.out
    if out.exists():
        parser.error(f"{out} da ton tai; chon thu muc moi")
    controls = json.loads(args.config.read_text(encoding="utf-8")).get("camera_controls")

    if args.exposures and not all(80 <= e <= 100000 for e in args.exposures):
        parser.error("--exposures trong khoang 80..100000")
    plan = [(None, controls)] if not args.exposures else         [(e, dict(controls or {}, exposure_time_absolute=e)) for e in args.exposures]

    cap = open_stream(args.camera, controls)
    groups = []
    try:
        stream = iter_frames(cap)
        shown = None
        for timestamp, _ in stream:              # dem nguoc: doc bo khung de bo dem camera luon moi
            if timestamp >= args.delay:
                break
            left = math.ceil(args.delay - timestamp)
            if left != shown:
                print(f"Bat dau ghi sau {left} s...", flush=True)
                shown = left
        print(f"DANG GHI {args.seconds * len(plan):g} s - CAP NGUON CHO BO NGAY BAY GIO", flush=True)
        for level, level_controls in plan:
            settle = 0.0
            if level is not None:
                apply_camera_controls(args.camera, level_controls)
                settle = 0.5                     # bo khung dang chuyen muc phoi sang
                print(f"  exposure {level}...", flush=True)
            frames, start = [], None
            for timestamp, frame in stream:
                if start is None:
                    start = timestamp
                elapsed = timestamp - start
                if elapsed < settle:
                    continue
                if elapsed - settle > args.seconds:
                    break
                ok, buffer = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 92])
                if not ok:
                    raise RuntimeError("Khong ma hoa duoc khung hinh")
                frames.append((elapsed - settle, buffer.tobytes()))
            groups.append((level, level_controls, frames))
    finally:
        cap.release()

    for level, level_controls, frames in groups:
        folder = out if level is None else out / f"exp_{level}"
        folder.mkdir(parents=True)
        with (folder / "timestamps.csv").open("x", newline="", encoding="utf-8") as stream_csv:
            writer = csv.writer(stream_csv)
            writer.writerow(["file", "time_s"])
            for index, (timestamp, data) in enumerate(frames):
                name = f"frame_{index:04d}.jpg"
                (folder / name).write_bytes(data)
                writer.writerow([name, f"{timestamp:.4f}"])
        gaps = [b[0] - a[0] for a, b in zip(frames, frames[1:])]
        meta = {"frames": len(frames), "seconds": args.seconds, "camera": args.camera,
                "camera_controls": level_controls, "config": str(args.config), "rotation": "raw (chua xoay)",
                "fps": round(len(frames) / frames[-1][0], 2) if len(frames) > 1 and frames[-1][0] > 0 else None,
                "max_gap_s": round(max(gaps), 4) if gaps else None}
        (folder / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Da luu {len(frames)} khung vao {folder} (fps {meta['fps']}, khe lon nhat {meta['max_gap_s']} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
