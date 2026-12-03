"""Standalone LED counter inspection. Run with --help; no other project imports."""
import argparse
from datetime import datetime
import json
import math
from pathlib import Path
import time

import cv2
import numpy as np


# Order: a (top), b, c, d (bottom), e, f, g (middle).
PATTERNS = {
    (1, 1, 1, 1, 1, 1, 0): 0,
    (0, 1, 1, 0, 0, 0, 0): 1,
    (1, 1, 0, 1, 1, 0, 1): 2,
    (1, 1, 1, 1, 0, 0, 1): 3,
    (0, 1, 1, 0, 0, 1, 1): 4,
    (1, 0, 1, 1, 0, 1, 1): 5,
    (1, 0, 1, 1, 1, 1, 1): 6,
    (1, 1, 1, 0, 0, 0, 0): 7,
    (1, 1, 1, 1, 1, 1, 1): 8,
    (1, 1, 1, 1, 0, 1, 1): 9,
}
WINDOWS = (
    (.28, .04, .72, .14),  # a
    (.78, .18, .92, .40),  # b
    (.78, .60, .92, .82),  # c
    (.28, .86, .72, .96),  # d
    (.08, .60, .22, .82),  # e
    (.08, .18, .22, .40),  # f
    (.28, .45, .72, .55),  # g
)
TERMINAL = {"PASS", "FAIL", "UNKNOWN"}


def rotate(frame, degrees):
    return np.ascontiguousarray(np.rot90(frame, -(degrees // 90)))


def segment_levels(frame, roi, slant=0.0):
    """slant: chu so in nghieng; o do cua moi thanh dich ngang slant*(0,5 - y_giua) (ty le be rong ROI).
    30/11/2026, LED DS1 cua PCB: slant 0,15 (o mac dinh dat thanh d trung dau duoi thanh c)."""
    x, y, w, h = roi
    if (x < 0 or y < 0 or w < 24 or h < 40 or
            x + w > frame.shape[1] or y + h > frame.shape[0]):
        raise ValueError("ROI ngoai anh/qua nho; can w>=24, h>=40.")
    patch = cv2.resize(frame[y:y+h, x:x+w], (100, 160), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    levels = []
    for xa, ya, xb, yb in WINDOWS:
        shift = slant * (.5 - (ya + yb) / 2)
        x0, x1 = max(0, round((xa + shift)*100)), min(100, round((xb + shift)*100))
        region = gray[round(ya*160):round(yb*160), x0:x1]
        levels.append(float(np.mean(region)))
    return levels


def calibration(off, eight, roi, degrees, min_gap=15.0):
    if off.shape != eight.shape:
        raise ValueError("Hai anh hieu chuan phai cung kich thuoc.")
    off, eight = rotate(off, degrees), rotate(eight, degrees)
    dark = np.array(segment_levels(off, roi))
    light = np.array(segment_levels(eight, roi))
    if np.any(light - dark < min_gap):
        raise ValueError("Hieu chuan khong dat: moi thanh cua so 8 phai sang hon anh tat "
                         f"it nhat {min_gap:g}/255. Kiem tra ROI, phoi sang va anh so 8.")
    return {"version": 1, "rotation_cw": degrees,
            "frame_size": [off.shape[1], off.shape[0]], "roi": list(roi),
            "off_levels": dark.tolist(), "on_levels": light.tolist(),
            "min_gap": min_gap, "segment_order": "abcdefg"}


def validate_config(config):
    if config.get("version") != 1 or config.get("segment_order") != "abcdefg":
        raise ValueError("Cau hinh LED khong hop le.")
    if config.get("rotation_cw") not in (0, 90, 180, 270):
        raise ValueError("Goc xoay cau hinh khong hop le.")
    size, roi = config.get("frame_size", []), config.get("roi", [])
    if (len(size) != 2 or len(roi) != 4 or
            any(type(v) is not int for v in size + roi) or min(size) <= 0):
        raise ValueError("Kich thuoc/ROI cau hinh khong hop le.")
    x, y, w, h = roi
    if x < 0 or y < 0 or w < 24 or h < 40 or x+w > size[0] or y+h > size[1]:
        raise ValueError("ROI cau hinh ngoai anh/qua nho.")
    low = np.asarray(config.get("off_levels", []), dtype=float)
    high = np.asarray(config.get("on_levels", []), dtype=float)
    gap = float(config.get("min_gap", 15))
    if (low.shape != (7,) or high.shape != (7,) or not math.isfinite(gap) or gap < 5 or
            not np.isfinite(low).all() or not np.isfinite(high).all() or
            np.any(low < 0) or np.any(high > 255) or np.any(high-low < gap)):
        raise ValueError("Muc sang hieu chuan khong hop le.")


def decode_levels(levels, config):
    low, high = np.array(config["off_levels"]), np.array(config["on_levels"])
    normalized = (np.asarray(levels) - low) / (high - low)
    if (not np.isfinite(normalized).all() or np.any(normalized < -.5) or
            np.any(normalized > 1.5)):
        return None, "brightness_out_of_calibration", normalized.tolist()
    if np.any((normalized > .35) & (normalized < .65)):
        return None, "ambiguous_segments", normalized.tolist()
    bits = tuple((normalized >= .5).astype(int).tolist())
    digit = PATTERNS.get(bits)
    reason = "digit" if digit is not None else ("blank" if not any(bits) else "invalid_pattern")
    return digit, reason, normalized.tolist()


class SequenceTracker:
    """Debounce observations using timestamps; failures require continuous readable evidence.

    any_start=False (mac dinh, CLI cu): cho thay so 0 roi moi theo doi 0 -> 9 -> 0.
    any_start=True (30/11/2026, kiem tra chuc nang tren day chuyen): bat dau tu so on dinh dau tien
    k, PASS khi thay du vong k -> ... -> 9 -> 0 -> ... -> k (du 10 so). So dau tien da hien truoc khi
    camera thay nen KHONG kiem tra thoi gian giu cua no (tranh FAIL oan "qua ngan").
    """
    def __init__(self, period=.5, tolerance=.5, stable_frames=3, stable_seconds=.06,
                 max_gap=.2, unknown_limit=.25, start_timeout=3.0, any_start=False):
        self.any_start = any_start
        self.period, self.tolerance = period, tolerance
        self.stable_frames, self.stable_seconds = stable_frames, stable_seconds
        self.max_gap, self.unknown_limit = max_gap, unknown_limit
        self.start_timeout = start_timeout
        self.status, self.reason = "WAITING", "waiting_for_zero"
        self.first_time = self.last_time = None
        self.candidate, self.candidate_time, self.candidate_count = None, None, 0
        self.unknown_since = None
        self.current, self.current_time = None, None
        self.events = []

    def finish(self, status, reason):
        if self.status not in TERMINAL:
            self.status, self.reason = status, reason
        return self.status

    def _start_reason(self):
        return "no_stable_digit_in_start_window" if self.any_start else "zero_not_observed_in_start_window"

    def update(self, timestamp, digit):
        if self.status in TERMINAL:
            return self.status
        if not math.isfinite(timestamp):
            return self.finish("UNKNOWN", "invalid_timestamp")
        if self.first_time is None:
            self.first_time = timestamp
        if self.last_time is not None:
            if timestamp <= self.last_time:
                return self.finish("UNKNOWN", "non_increasing_timestamp")
            if timestamp - self.last_time > self.max_gap:
                return self.finish("UNKNOWN", "capture_gap_too_long")
        self.last_time = timestamp
        if digit is None:
            self.candidate, self.candidate_count = None, 0
            if self.current is None:
                # LED may be off while the operator is about to power the PCB.
                # Use the startup window, not the short in-cycle unreadable limit.
                if timestamp-self.first_time > self.start_timeout:
                    return self.finish("UNKNOWN", self._start_reason())
                return self.status
            if self.unknown_since is None:
                self.unknown_since = timestamp
            if timestamp - self.unknown_since >= self.unknown_limit:
                return self.finish("UNKNOWN", "display_unreadable_too_long")
            # Do not declare a stuck counter on unreadable evidence.
            return self.status
        if type(digit) is not int or digit not in range(10):
            raise ValueError("digit must be 0..9 or None")
        if self.unknown_since is not None and timestamp-self.unknown_since >= self.unknown_limit:
            return self.finish("UNKNOWN", "display_unreadable_too_long")
        self.unknown_since = None
        if self.candidate != digit:
            self.candidate, self.candidate_time, self.candidate_count = digit, timestamp, 1
        else:
            self.candidate_count += 1
        stable = (self.candidate_count >= self.stable_frames and
                  timestamp-self.candidate_time >= self.stable_seconds)
        if stable and self.current is None and (digit == 0 or self.any_start):
            self.status, self.reason = "RUNNING", "tracking_sequence"
            self.current, self.current_time = digit, self.candidate_time
            self.events.append({"digit": digit, "time": self.candidate_time})
        elif stable and self.current is not None and digit != self.current:
            expected = (self.current + 1) % 10
            if digit != expected:
                return self.finish("FAIL", f"wrong_order_expected_{expected}_got_{digit}")
            duration = self.candidate_time - self.current_time
            first_seen_midway = self.any_start and len(self.events) == 1
            if (not first_seen_midway and
                    not self.period*(1-self.tolerance) <= duration <= self.period*(1+self.tolerance)):
                return self.finish("FAIL", f"wrong_duration_digit_{self.current}_{duration:.3f}s")
            self.events.append({"digit": digit, "time": self.candidate_time,
                                "previous_duration": duration})
            self.current, self.current_time = digit, self.candidate_time
            if len(self.events) >= 11:
                start = self.events[0]["digit"]
                return self.finish("PASS", "observed_0_to_9_to_0" if start == 0 and not self.any_start
                                   else f"observed_full_cycle_from_{start}")
        if self.current is None and timestamp-self.first_time > self.start_timeout:
            return self.finish("UNKNOWN", self._start_reason())
        if (self.current is not None and digit == self.current and stable and
                timestamp-self.current_time > self.period*(1+self.tolerance)+self.stable_seconds):
            return self.finish("FAIL", f"digit_{digit}_held_too_long")
        return self.status


def read_image(path):
    image = cv2.imread(str(path))
    if image is None:
        raise ValueError("Khong doc duoc anh: " + str(path))
    return image


def select_roi(args):
    image = rotate(read_image(args.image), args.rotate)
    roi = cv2.selectROI("Select DIGIT bars only - exclude decimal point/case", image, False)
    cv2.destroyAllWindows()
    if roi[2] == 0 or roi[3] == 0:
        raise ValueError("Da huy chon ROI.")
    print("--roi", *roi, "--rotate", args.rotate)


def calibrate(args):
    target = Path(args.config)
    if target.exists():
        raise ValueError("Khong ghi de cau hinh da co; chon ten --config moi.")
    cfg = calibration(read_image(args.off), read_image(args.eight), args.roi, args.rotate, args.min_gap)
    validate_config(cfg)
    cfg["sources"] = {"off": str(Path(args.off).resolve()), "eight": str(Path(args.eight).resolve())}
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8") as stream:
        json.dump(cfg, stream, indent=2)
    print("Da luu:", target)


def check(args):
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    validate_config(cfg)
    out = Path(args.out)
    if out.exists():
        raise ValueError("Thu muc --out da ton tai; chon thu muc moi de giu ket qua cu.")
    cap = cv2.VideoCapture(str(args.video) if args.video else args.camera)
    if not cap.isOpened():
        cap.release()
        raise ValueError("Khong mo duoc video/camera.")
    tracker = SequenceTracker(period=args.period, tolerance=args.tolerance,
                              max_gap=args.max_gap, start_timeout=args.start_timeout)
    if not args.video:
        raw_w, raw_h = cfg["frame_size"]
        if cfg["rotation_cw"] in (90, 270):
            raw_w, raw_h = raw_h, raw_w
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, raw_w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, raw_h)
        cap.set(cv2.CAP_PROP_FPS, args.fps)
    fps = float(cap.get(cv2.CAP_PROP_FPS))
    if args.video and (not math.isfinite(fps) or fps <= 0):
        cap.release()
        raise ValueError("Video khong co FPS hop le; can video co moc thoi gian.")
    rows, count, previous_event_count = [], 0, 0
    start, last_frame, last_panel = time.monotonic(), None, None
    out.mkdir(parents=True)
    try:
        while tracker.status not in TERMINAL:
            ok, frame = cap.read()
            if not ok:
                tracker.finish("UNKNOWN", "video_ended_or_capture_failed_before_complete_cycle")
                break
            now = time.monotonic()
            if args.video:
                timestamp = count / fps
            else:
                timestamp = now-start
            count += 1
            if timestamp > args.duration:
                tracker.finish("UNKNOWN", "observation_timeout")
                break
            panel = rotate(frame, cfg["rotation_cw"])
            last_frame, last_panel = frame, panel
            if [panel.shape[1], panel.shape[0]] != cfg["frame_size"]:
                tracker.finish("UNKNOWN", "frame_size_differs_from_calibration")
                break
            levels = segment_levels(panel, cfg["roi"])
            digit, reason, values = decode_levels(levels, cfg)
            tracker.update(timestamp, digit)
            rows.append({"time": timestamp, "digit": digit, "reason": reason,
                         "normalized_segments": values, "status": tracker.status})
            if len(tracker.events) != previous_event_count:
                previous_event_count = len(tracker.events)
                cv2.imwrite(str(out / f"transition_{previous_event_count:02d}_{digit}.png"), frame)
            if args.show:
                preview = panel.copy()
                x, y, w, h = cfg["roi"]
                cv2.rectangle(preview, (x, y), (x+w, y+h), (0, 220, 0), 2)
                cv2.putText(preview, f"{digit if digit is not None else '?'} | {tracker.status}",
                            (15, 35), cv2.FONT_HERSHEY_SIMPLEX, .8, (0, 220, 255), 2)
                cv2.imshow("LED counter - q: stop", preview)
                if cv2.waitKey(1) & 255 == ord("q"):
                    tracker.finish("UNKNOWN", "user_stopped")
    finally:
        cap.release()
        if args.show:
            cv2.destroyAllWindows()
    if last_frame is not None:
        cv2.imwrite(str(out / "last_frame.png"), last_frame)
    if last_panel is not None and [last_panel.shape[1], last_panel.shape[0]] == cfg["frame_size"]:
        x, y, w, h = cfg["roi"]
        cv2.imwrite(str(out / "last_digit.png"), last_panel[y:y+h, x:x+w])
    report = {"status": tracker.status, "reason": tracker.reason,
              "events": tracker.events, "observations": rows,
              "source": str(args.video) if args.video else {"camera": args.camera},
              "nominal_fps": fps if math.isfinite(fps) else None,
              "frames_read": count, "period_seconds": args.period,
              "tolerance_fraction": args.tolerance, "config": cfg,
              "timestamp_method": "frame_index/nominal_fps (constant-frame-rate video required)"
                                  if args.video else "monotonic time after read()",
              "limitations": ["Camera buffering and LED PWM are not independently measured.",
                              "FAIL describes observed count/timing, not the faulty circuit component."]}
    (out / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(tracker.status + ": " + tracker.reason)
    print("Day so:", " -> ".join(str(e["digit"]) for e in tracker.events))
    print("Ket qua:", out / "result.json")
    return 0 if tracker.status == "PASS" else (1 if tracker.status == "FAIL" else 2)


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("Gia tri phai la so duong huu han.")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    selection = commands.add_parser("select-roi", help="Windows GUI: chon khung om rieng chu so LED")
    selection.add_argument("--image", required=True)
    selection.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0)
    selection.set_defaults(func=select_roi)
    cal = commands.add_parser("calibrate", help="Hieu chuan tu anh LED tat va sang so 8")
    cal.add_argument("--off", required=True)
    cal.add_argument("--eight", required=True)
    cal.add_argument("--roi", nargs=4, type=int, required=True, metavar=("X", "Y", "W", "H"))
    cal.add_argument("--rotate", type=int, choices=(0, 90, 180, 270), default=0)
    cal.add_argument("--min-gap", type=positive, default=15.0)
    cal.add_argument("--config", required=True)
    cal.set_defaults(func=calibrate)
    run = commands.add_parser("check", help="Kiem tra video CFR hoac webcam; mac dinh khong GUI")
    source = run.add_mutually_exclusive_group(required=True)
    source.add_argument("--video")
    source.add_argument("--camera", type=int)
    run.add_argument("--config", required=True)
    run.add_argument("--period", type=positive, default=.5)
    run.add_argument("--tolerance", type=positive, default=.5)
    run.add_argument("--fps", type=positive, default=30)
    run.add_argument("--duration", type=positive, default=12)
    run.add_argument("--start-timeout", type=positive, default=3)
    run.add_argument("--max-gap", type=positive, default=.2)
    run.add_argument("--show", action="store_true", help="Windows/OpenCV co GUI")
    run.add_argument("--out", default="led_counter/results/" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    run.set_defaults(func=check)
    args = parser.parse_args()
    if args.command == "check" and (args.tolerance >= 1 or args.max_gap >= args.period):
        parser.error("Can tolerance < 1 va max-gap < period de khong bo qua mot so.")
    try:
        return args.func(args) or 0
    except (ValueError, OSError, cv2.error, KeyError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
