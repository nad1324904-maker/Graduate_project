"""Chup bo du lieu moi cho setup co dinh (P2, 27/11/2026). Chay tren Raspberry Pi.

    python3 inspection_pipeline/capture_dataset.py
    python3 inspection_pipeline/capture_dataset.py --out ffi/datasets/2026-11-27_fixed_dot --controls fixed

Mac dinh luu vao ffi/datasets/<ngay hom nay>_capture/.

Moi lan chup: nhap NHAN (vd: ref, ok, u1_nguoc, u2_nguoc, ds1_nguoc, thieu_r2_r6),
Enter de dung lai nhan truoc, q de thoat. File duoc danh so tu dong (ok_01.jpg,
ok_02.jpg, ...), KHONG BAO GIO ghi de. Moi anh duoc ghi vao manifest.csv kem thoi
gian, thong so camera doc lai tu V4L2, sha256 va ghi chu.

Thong so camera (--controls fixed) duoc dat lai truoc MOI lan chup, giong tcp_server
khi config co "camera_controls". Ket thuc script, camera giu thong so do; muon tra ve
tu dong: v4l2-ctl -d /dev/video0 -c auto_exposure=3
Khong dung chung camera voi camera_guide.py / live.py (thoat cua so do truoc).
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from inspection_pipeline.camera import FIXED_SETUP_CONTROLS, capture_jpeg, read_camera_controls

LABEL_RE = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")
FIELDS = ["file", "label", "time", "note", "mean_gray", "clipped_pct", "camera_controls", "sha256"]


def next_name(folder: Path, label: str) -> Path:
    used = [int(m.group(1)) for p in folder.glob(f"{label}_*.jpg")
            if (m := re.fullmatch(re.escape(label) + r"_(\d+)", p.stem))]
    return folder / f"{label}_{(max(used) + 1 if used else 1):02d}.jpg"


def quick_check(jpeg: bytes) -> tuple[float, float]:
    """Do nhanh vung giua khung hinh: do sang trung binh va % diem chay sang."""
    image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise RuntimeError("Anh chup khong giai ma duoc")
    h, w = image.shape
    centre = image[h // 8:7 * h // 8, w // 6:5 * w // 6]
    return float(centre.mean()), float((centre >= 250).mean() * 100)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--camera", default="/dev/video0")
    ap.add_argument("--out", type=Path,
                    default=ROOT / "ffi/datasets" / f"{datetime.now():%Y-%m-%d}_capture")
    ap.add_argument("--controls", choices=("fixed", "none"), default="fixed",
                    help="fixed = phoi sang tay da chot; none = de camera nhu hien tai")
    a = ap.parse_args()

    controls = dict(FIXED_SETUP_CONTROLS) if a.controls == "fixed" else None
    a.out.mkdir(parents=True, exist_ok=True)
    manifest = a.out / "manifest.csv"
    if not manifest.exists():
        with manifest.open("w", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, FIELDS).writeheader()

    print(f"Luu vao: {a.out}")
    print(f"Thong so camera: {json.dumps(controls) if controls else 'giu nguyen (khong dat)'}")
    print("Nhan goi y: ref, ok, u1_nguoc, u2_nguoc, ds1_nguoc, thieu_r2_r6 ... (chu thuong, so, dau _)")
    last = None
    while True:
        prompt = f"Nhan [{last}]" if last else "Nhan"
        label = input(f"{prompt} (q = thoat): ").strip().lower()
        if label == "q":
            break
        label = label or last
        if not label or not LABEL_RE.match(label):
            print("  Nhan khong hop le. Vi du: ok, u1_nguoc, thieu_r2_r6")
            continue
        note = input("  Ghi chu (Enter de bo qua): ").strip()
        target = next_name(a.out, label)
        try:
            jpeg = capture_jpeg(a.camera, controls)
            actual = read_camera_controls(a.camera, list(controls)) if controls else {}
            mean, clipped = quick_check(jpeg)
        except Exception as exc:  # loi phan cung: bao va cho chup lai, khong thoat
            print(f"  LOI: {exc}")
            continue
        with target.open("xb") as f:          # "x": khong ghi de file da co
            f.write(jpeg)
        row = dict(file=target.name, label=label, time=datetime.now().isoformat(timespec="seconds"),
                   note=note, mean_gray=round(mean, 1), clipped_pct=round(clipped, 2),
                   camera_controls=json.dumps(actual, sort_keys=True),
                   sha256=hashlib.sha256(jpeg).hexdigest())
        with manifest.open("a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, FIELDS).writerow(row)
        warn = "  << CHAY SANG NHIEU" if clipped > 5 else ""
        print(f"  Da luu {target.name}: sang TB {mean:.0f}, chay {clipped:.1f}%{warn}")
        last = label
    print(f"Xong. Danh sach anh: {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
