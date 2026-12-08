"""Kiem tra chuc nang (FAIL2): LED 7 doan DS1 phai dem 0 -> 9 -> 0 khi PCB duoc cap nguon.

Dung lai led_counter (doc muc sang 7 thanh, theo doi thu tu/thoi gian). Khac led_counter chay
rieng: vung chu so khai bao trong he toa do ANH GOC cua profile (muc "led_function" trong config);
khung hinh dau duoc can chinh voi anh goc, cac khung sau dung lai phep can (xi lanh 2 giu bo dung
yen trong luc cap nguon) nen bo lech tren bang tai khong lam sai vung doc.

Chua hieu chuan (chua co off_levels/on_levels do tu LED tat va LED sang so 8 THAT) thi tu choi chay.
Bat dau tu so bat ky: PASS khi thay du 1 vong 10 so (k -> ... -> 9 -> 0 -> ... -> k).
Ket qua: PASS / FAIL (dem sai, co bang chung doc duoc) / UNKNOWN (khong du bang chung).
"""
from __future__ import annotations

import re
from typing import Any, Iterable

import cv2
import numpy as np

from core.align import align_to_reference, board_segmentation
from inspection_pipeline.camera import DEFAULT_ROTATION, rotate_capture
from led_counter.check_led_counter import (PATTERNS, TERMINAL, SequenceTracker, decode_levels,
                                           segment_levels, validate_config)

DEFAULTS = {"period": 0.5, "tolerance": 0.5, "max_gap": 0.2, "start_timeout": 6.0, "duration": 14.0,
            "min_gap": 15.0, "min_align_score": 0.4, "skip_after_align": 4, "slant": 0.0,
            "settle_after_switch": 0.5, "refine_margin": 32, "refine_step": 2, "refine_frames": 8,
            "refine_min_crisp": 0.25, "invalid_hold": 0.2, "invalid_frames": 4,
            "led_off_frames": 20, "led_off_max_light": 0.5, "led_off_wide_margin": 100, "led_off_max_lit_frac": 0.002,
            "collect_after_fail": None}   # None = 10*period + 0.5 s (1 vong dem); 0 = dung ngay khi FAIL
SEGMENTS = "abcdefg"


def led_settings(config: dict[str, Any], reference_shape) -> dict[str, Any]:
    """Doc muc led_function cua profile; raise ValueError neu thieu hoac chua hieu chuan."""
    section = config.get("led_function")
    if not section or "roi" not in section:
        raise ValueError("Profile chưa có mục led_function (chưa cấu hình kiểm tra LED).")
    if not section.get("off_levels") or not section.get("on_levels"):
        raise ValueError("LED chưa hiệu chuẩn: cần ảnh LED tắt và LED sáng số 8 thật.")
    settings = dict(DEFAULTS, **section)
    # Kiem tra bang ham cua led_counter: vung doc + muc sang hop le trong he toa do anh goc.
    validate_config({"version": 1, "segment_order": "abcdefg", "rotation_cw": 0,
                     "frame_size": [int(reference_shape[1]), int(reference_shape[0])],
                     "roi": [int(v) for v in settings["roi"]], "off_levels": settings["off_levels"],
                     "on_levels": settings["on_levels"], "min_gap": settings["min_gap"]})
    if not 0 < settings["tolerance"] < 1 or settings["max_gap"] >= settings["period"]:
        raise ValueError("Cần 0 < tolerance < 1 và max_gap < period để không bỏ sót một số.")
    return settings


def digit_transform(H, roi, margin=0):
    """Anh da xoay -> o chu so (w x h, noi rong margin moi phia) trong he toa do anh goc."""
    x, y, w, h = (int(v) for v in roi)
    shift = np.array([[1, 0, -(x - margin)], [0, 1, -(y - margin)], [0, 0, 1]], dtype=float)
    return shift @ np.asarray(H, dtype=float), (w + 2 * margin, h + 2 * margin)


def decode(levels, calib):
    """decode_levels nhung thanh SANG HON muc hieu chuan van tinh la sang (cat ve muc "sang"):
    30/11/2026 bo LED loi sang hon bo hieu chuan (thanh c = 2,0 lan) -> bi loai "ngoai hieu chuan"."""
    return decode_levels(np.minimum(np.asarray(levels, dtype=float), calib["on_levels"]), calib)


def _clarity(patch, offset, size, margin, calib, slant, mode="digit"):
    """mode "light": tong muc sang (0..1) 7 thanh - chon vi tri (cach chinh).
    mode "crisp": min |gia tri chuan hoa - 0,5| (thanh sang han/tat han) - kiem tra khung dung duoc.
    mode "digit": nhu "crisp" +1 neu ra so hop le (cach cu; voi LED hong nhay lung tung, 30/11/2026)."""
    dx, dy = offset
    w, h = size
    window = patch[margin + dy:margin + dy + h, margin + dx:margin + dx + w]
    digit, _, values = decode(segment_levels(window, (0, 0, w, h), slant), calib)
    if mode == "light":
        return float(np.sum(np.clip(values, 0.0, 1.0)))
    if mode == "crisp":
        return float(np.min(np.abs(np.asarray(values) - 0.5)))
    return float(np.min(np.abs(np.asarray(values) - 0.5))) + (1.0 if digit is not None else 0.0)


def refine_offset(patches, size, margin, step, calib, slant, mode="light"):
    """Do lai vi tri o chu so o phoi sang LED (so do tren nen den): thu dich +-margin px, chon cho 7 o do
    thu duoc nhieu thanh sang nhat tren cac khung dau. 30/11/2026: phep can lay tu buoc linh kien luc bo bi
    kep nguon che lech ~15 px. "light" cho vi tri on dinh ca voi bo dung (doc dung so) lan LED hong (hinh
    khong phai so); "digit" (uu tien so hop le) chon sai cho voi LED hong. Hoa nhau thi uu tien dich it."""
    def search(candidates, best, best_score):
        for offset in sorted(candidates, key=lambda o: abs(o[0]) + abs(o[1])):
            score = float(np.mean([_clarity(p, offset, size, margin, calib, slant, mode) for p in patches]))
            if score > best_score + 1e-6:
                best, best_score = offset, score
        return best, best_score

    # Do tho (buoc 2*step) roi do min quanh diem tot nhat: tren Pi do het luoi 1 px qua cham.
    coarse = range(-margin, margin + 1, 2 * step)
    best, best_score = search([(dx, dy) for dy in coarse for dx in coarse], (0, 0), -1.0)
    fine = [(best[0] + dx, best[1] + dy) for dy in range(-2 * step, 2 * step + 1) for dx in range(-2 * step, 2 * step + 1)
            if abs(best[0] + dx) <= margin and abs(best[1] + dy) <= margin]
    return search(fine, best, best_score)


def refine_crisp(patches, start, size, margin, calib, slant, radius=6):
    """Do tinh +-radius px quanh vi tri "light": chon cho do ro (crisp) cao nhat. Hoa thi giu gan start."""
    best, best_score = start, -1.0
    candidates = [(start[0] + dx, start[1] + dy) for dy in range(-radius, radius + 1) for dx in range(-radius, radius + 1)
                  if abs(start[0] + dx) <= margin and abs(start[1] + dy) <= margin]
    for offset in sorted(candidates, key=lambda o: abs(o[0] - start[0]) + abs(o[1] - start[1])):
        score = float(np.mean([_clarity(p, offset, size, margin, calib, slant, "crisp") for p in patches]))
        if score > best_score + 1e-6:
            best, best_score = offset, score
    return best, best_score


def digit_patch(frame, transform):
    M, size = transform
    return cv2.warpPerspective(frame, M, size, flags=cv2.INTER_LINEAR)


def align_frame(reference, frame, config, min_score):
    """Homography anh(da xoay) -> anh goc, dung cung kieu tach bo voi kiem tra linh kien."""
    # Moc ROI chi dung IC (nhu kiem tra linh kien nhung bo DS1: luc cap nguon LED sang, khac anh goc).
    anchors = [c for c in config.get("components", []) if c.get("type") == "ic"]
    with board_segmentation(config.get("board_segmentation")):
        _, H, info = align_to_reference(reference, frame, components=anchors or None)
    score = info.get("score") or 0.0
    if H is None or score < min_score:
        raise ValueError(f"căn chỉnh khung đầu thất bại (score {score})")
    return H, info


def run_function_test(frames: Iterable[tuple[float, Any]], reference, config,
                      after_align=None, H=None) -> dict[str, Any]:
    """frames: (thoi_gian_giay_tang_dan, anh_BGR_tho_tu_camera). Tra ve bao cao, khong ghi file.

    after_align: goi ngay sau khi can xong khung dau (server dung de ha phoi sang cho LED: o phoi sang
    cua profile LED do bi loang trang, con o phoi sang thap thi bo qua toi de can chinh - 30/11/2026).
    Sau do bo settle_after_switch giay khung dang chuyen phoi sang.
    H: phep can (anh da xoay -> anh goc) lay tu buoc kiem tra linh kien ngay truoc (bo chua bi dau kim/
    kep nguon che, LED tat). Co H thi KHONG can lai khung dau: luc cap nguon, kep/dau kim che mep duoi bo
    lam tach bo that bai va phep can du phong khong on dinh (30/11/2026: Pi va laptop cho H khac nhau).
    """
    s = led_settings(config, reference.shape)
    rotation = config.get("capture_rotation", DEFAULT_ROTATION)
    calib = {"off_levels": s["off_levels"], "on_levels": s["on_levels"]}
    # Bat dau tu so bat ky (30/11/2026): PLC cap nguon truoc, Pi xem giua chung; can du 1 vong 10 so.
    tracker = SequenceTracker(period=s["period"], tolerance=s["tolerance"], max_gap=s["max_gap"],
                              start_timeout=s["start_timeout"], any_start=True)
    transform = align_info = first = last = None
    skip, rows, frames_read, settle_until = 0, [], 0, None
    margin, size = int(s["refine_margin"]), (int(s["roi"][2]), int(s["roi"][3]))
    pending, offset, refine, attempts = [], None, None, []
    invalid = {"bits": None, "start": 0.0, "count": 0}
    shots, cand, collect_until = [], {"digit": None, "count": 0, "time": 0.0}, None
    collect_s = s["collect_after_fail"]
    collect_s = 10 * s["period"] + 0.5 if collect_s is None else float(collect_s)

    def shot_patch(big):
        dx, dy = offset
        pad = min(margin, 10)
        return big[max(0, margin + dy - pad):margin + dy + size[1] + pad,
                   max(0, margin + dx - pad):margin + dx + size[0] + pad].copy()

    def collect(timestamp, big):
        """Sau FAIL (08/12/2026): ket luan giu nguyen, chi doc tiep de chup o cac so con hien dung (anh ghep).
        So moi on dinh 3 khung lien tiep, chua co anh -> them. Khong doi last (khung luc bao loi)."""
        dx, dy = offset
        patch = big[margin + dy:margin + dy + size[1], margin + dx:margin + dx + size[0]]
        digit = decode(segment_levels(patch, (0, 0, size[0], size[1]), s["slant"]), calib)[0]
        if digit is None or digit != cand["digit"]:
            cand.update(digit=digit, count=1, time=timestamp)
            return
        cand["count"] += 1
        if cand["count"] == 3 and all(sh["digit"] != digit for sh in shots):
            shots.append({"digit": digit, "time": cand["time"], "patch": shot_patch(big)})

    def observe(timestamp, frame, big):
        nonlocal last
        dx, dy = offset
        patch = big[margin + dy:margin + dy + size[1], margin + dx:margin + dx + size[0]]
        levels = segment_levels(patch, (0, 0, size[0], size[1]), s["slant"])
        digit, reason, values = decode(levels, calib)
        # Luat FAIL2 (nguoi dung duyet 30/11/2026): hinh KHONG phai so, moi thanh ro rang (khong mo), dung yen
        # >= invalid_hold giay va >= invalid_frames khung -> LED hien thi sai (dut chan, thanh khong sang).
        # Khung mo (ambiguous) khong cat chuoi; so hop le hoac LED tat thi cat. Chuyen so chi lan 1 khung.
        if reason == "invalid_pattern":
            bits = tuple(int(v >= 0.5) for v in values)
            if invalid["bits"] != bits:
                invalid.update(bits=bits, start=timestamp, count=0)
            invalid["count"] += 1
            if invalid["count"] >= s["invalid_frames"] and timestamp - invalid["start"] >= s["invalid_hold"]:
                tracker.finish("FAIL", "invalid_pattern_" + "".join(map(str, bits)))
        elif reason != "ambiguous_segments":
            invalid["bits"] = None
        seen = len(tracker.events)
        tracker.update(timestamp, digit)
        if len(tracker.events) > seen:     # so moi on dinh: giu o chu so (noi rong 1 chut) de ghep anh 0..9
            shots.append({"digit": tracker.events[-1]["digit"], "time": tracker.events[-1]["time"],
                          "patch": shot_patch(big)})
        rows.append({"time": round(timestamp, 3), "digit": digit, "reason": reason,
                     "normalized_segments": [round(v, 3) for v in values]})
        last = (frame, patch)
        return tracker.status in TERMINAL

    def flush(feed):
        """Do lai vi tri tu cac khung da gom. feed=False (binh thuong): cac khung nay CHI de do, bo dem bat
        dau tu khung moi sau do (bat dau tu so bat ky) - neu dua vao bo dem thi thoi gian do (~1 s tren Pi)
        tao khe giua khung cuoi da gom va khung moi -> capture_gap_too_long (30/11/2026)."""
        nonlocal offset, refine
        if offset is None and pending:
            patches = [b for _, _, b in pending]
            found, light = refine_offset(patches, size, margin, int(s["refine_step"]), calib, s["slant"])
            crisp = float(np.mean([_clarity(p, found, size, margin, calib, s["slant"], "crisp") for p in patches]))
            # 30/11/2026 toi (bo 5): "light" bao hoa (thanh sang cat ve 1) -> dung o cho thanh d moi lot nua o
            # (d 0,6 = mo). Do tinh quanh do theo do ro: chon cho cac thanh sang han/tat han nhat.
            polished, polished_crisp = refine_crisp(patches, found, size, margin, calib, s["slant"])
            if polished_crisp > crisp:
                found, crisp = polished, polished_crisp
            attempts.append({"dx": found[0], "dy": found[1], "light": round(light, 3), "crisp": round(crisp, 3),
                             "frames": len(pending), "time": round(pending[0][0], 3)})
            # Thanh mo (vd camera dang chuyen phoi sang, 30/11/2026 hai lan TCP chon sai vi tri) -> bo, do lai
            # bang khung tiep theo. LED tat: moi thanh tat han -> van "ro" -> doc ra tat -> UNKNOWN.
            if crisp >= s["refine_min_crisp"] or feed:
                offset = found
                refine = dict(attempts[-1], attempts=len(attempts))
        while feed and pending:
            if observe(*pending.pop(0)):
                break
        pending.clear()

    if H is not None:
        transform, align_info = digit_transform(H, s["roi"], margin), {"source": "given"}
        if after_align is not None:
            after_align()
    for timestamp, raw in frames:
        frames_read += 1
        frame = rotate_capture(raw, rotation)
        if first is None and transform is not None:
            first = frame
        if transform is None:
            try:
                H, align_info = align_frame(reference, frame, config, s["min_align_score"])
            except ValueError as exc:
                tracker.finish("UNKNOWN", str(exc))
                first = frame
                break
            transform, first, skip = digit_transform(H, s["roi"], margin), frame, s["skip_after_align"]
            if after_align is not None:
                after_align()
            continue                      # khung dung de can khong dua vao bo dem
        if skip:                          # bo cac khung cu con nam trong bo dem camera luc dang can
            skip -= 1
            continue
        if settle_until is None:
            settle_until = timestamp + (s["settle_after_switch"] if after_align is not None else 0.0)
        if timestamp < settle_until:
            continue
        if timestamp > s["duration"]:
            tracker.finish("UNKNOWN", "observation_timeout")
            break
        big = digit_patch(frame, transform)
        if offset is None and timestamp - settle_until > s["start_timeout"]:
            # LED tat hoac khong khung nao doc ra so o bat ky vi tri nao (chi tiet: roi_refine_attempts).
            tracker.finish("UNKNOWN", "no_stable_digit_in_start_window")
            break
        if offset is None:                # gom vai khung dau de do lai vi tri o chu so
            pending.append((timestamp, frame, big))
            if len(pending) >= s["refine_frames"]:
                flush(feed=False)
            continue
        if collect_until is not None:
            if timestamp > collect_until:
                break
            collect(timestamp, big)
            continue
        if observe(timestamp, frame, big):
            if tracker.status == "FAIL" and collect_s > 0:
                collect_until = timestamp + collect_s
                continue
            break
    if tracker.status not in TERMINAL and pending:
        flush(feed=True)              # video het truoc khi gom du khung: van doc nhung khung da co
    if tracker.status not in TERMINAL:
        tracker.finish("UNKNOWN", "video_ended_before_complete_cycle")
    status, reason = tracker.status, tracker.reason
    if status == "UNKNOWN" and reason == "no_stable_digit_in_start_window" and _led_is_off(rows, refine, last, H, s):
        # 03/12/2026 (nhom chot): PLC da bao cap nguon ma LED TAT HAN suot thoi gian cho -> FAIL2 "LED khong sang".
        # Chi khi co bang chung LED tat: phep can co, du khung doc duoc ma moi thanh deu tat, ca vung +-32 px
        # lan vung rong +-100 px quanh o chu so deu toi. Mo/chap chon/khay trong/can loi van la UNKNOWN.
        status, reason = "FAIL", "led_off"
    return {"status": status, "reason": reason, "events": tracker.events,
            "sequence": [e["digit"] for e in tracker.events], "observations": rows,
            "frames_read": frames_read, "alignment": align_info, "roi_refine": refine,
            "roi_refine_attempts": attempts, "settings": s,
            "first_frame": first, "last_frame": last[0] if last else None,
            "last_patch": last[1] if last else None, "digit_shots": shots}


def digit_montage(status: str, sequence: list[int], shots: list[dict[str, Any]], note: str = "",
                  tile_h: int = 220, fail_patch: np.ndarray | None = None) -> np.ndarray | None:
    """Anh ghep 2 hang x 5 o (so 0..9) tu o chu so luc moi so vua on dinh. Moi so lay lan thay dau tien;
    so chua thay -> o xam vien do. Khong PASS: them o lon vien do ben phai = LED luc bao loi (fail_patch).
    Chu ASCII (putText khong co dau tieng Viet). Khong co o nao va khong co anh loi -> None."""
    ok = status == "PASS"
    if not ok and fail_patch is not None and fail_patch.size == 0:
        fail_patch = None
    if not shots and (ok or fail_patch is None):
        return None
    first = {}
    for s in shots:
        first.setdefault(s["digit"], s)
    t0 = shots[0]["time"] if shots else 0.0
    ph, pw = (shots[0]["patch"] if shots else fail_patch).shape[:2]
    tw = max(120, round(pw * tile_h / ph))
    label_h, head_h, gap = 36, 70, 8
    grid_h = 2 * (tile_h + label_h) + gap
    fw = 0 if ok else max(tw, round(fail_patch.shape[1] * (grid_h - label_h) / fail_patch.shape[0])
                          if fail_patch is not None else 2 * tw)
    W = 5 * tw + 6 * gap + (fw + 2 * gap if fw else 0)
    H = head_h + grid_h + 2 * gap
    out = np.full((H, W, 3), 30, np.uint8)
    if fw:                                # o loi: LED dung luc he thong ket luan loi
        x, y, fh = 5 * tw + 8 * gap, head_h + gap, grid_h - label_h
        if fail_patch is not None:
            out[y:y + fh, x:x + fw] = cv2.resize(fail_patch, (fw, fh), interpolation=cv2.INTER_AREA)
        else:
            out[y:y + fh, x:x + fw] = 70
        cv2.rectangle(out, (x, y), (x + fw - 1, y + fh - 1), (60, 60, 230), 3)
        cv2.putText(out, "LED luc bao loi" if fail_patch is not None else "khong co anh", (x + 4, y + fh + 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (60, 60, 230), 1, cv2.LINE_AA)
    color = (60, 200, 60) if ok else (60, 60, 230)
    cv2.putText(out, ("PASS" if ok else "LOI 2" if status == "FAIL" else status) + " - LED 7 doan", (gap, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2, cv2.LINE_AA)
    seq = " > ".join(str(d) for d in sequence) or "-"
    cv2.putText(out, (seq + ("   " + note if note else ""))[:110], (gap, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                (230, 230, 230), 1, cv2.LINE_AA)
    for d in range(10):
        x = gap + (d % 5) * (tw + gap)
        y = head_h + gap + (d // 5) * (tile_h + label_h + gap)
        if d in first:
            out[y:y + tile_h, x:x + tw] = cv2.resize(first[d]["patch"], (tw, tile_h), interpolation=cv2.INTER_AREA)
            text, border = f"{d}: t={first[d]['time'] - t0:.2f}s", (60, 200, 60)
        else:
            out[y:y + tile_h, x:x + tw] = 70
            text, border = f"{d}: khong thay", (60, 60, 230)
        cv2.rectangle(out, (x, y), (x + tw - 1, y + tile_h - 1), border, 2)
        cv2.putText(out, text, (x + 4, y + tile_h + 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (230, 230, 230), 1, cv2.LINE_AA)
    return out


def _led_is_off(rows, refine, last, H, s) -> bool:
    """Bang chung LED tat han (xem run_function_test). Thieu bat ky dieu kien nao -> False (giu UNKNOWN)."""
    if H is None or refine is None or last is None or len(rows) < s["led_off_frames"]:
        return False
    if any(r["reason"] != "blank" for r in rows) or refine["light"] >= s["led_off_max_light"]:
        return False
    wide = digit_patch(last[0], digit_transform(H, s["roi"], int(s["led_off_wide_margin"])))
    gray = cv2.cvtColor(wide, cv2.COLOR_BGR2GRAY)
    off = float(np.mean(s["off_levels"])); on = float(np.min(s["on_levels"]))
    lit = float(np.mean(gray > off + 0.5 * (on - off)))
    return lit < s["led_off_max_lit_frac"]


def describe_led(report: dict[str, Any]) -> str:
    """Ly do de doc cho app master."""
    reason = report["reason"]
    seq = " → ".join(str(d) for d in report["sequence"])
    m = re.fullmatch(r"wrong_order_expected_(\d)_got_(\d)", reason)
    if (bits := re.fullmatch(r"invalid_pattern_([01]{7})", reason)):
        seen = tuple(int(b) for b in bits[1])
        # So gan nhat; hoa thi uu tien giai thich "thieu thanh" (dut chan LED lam thanh tat, khong tu sang).
        digit, pattern = min(((d, p) for p, d in PATTERNS.items()),
                             key=lambda dp: (sum(a != b for a, b in zip(dp[1], seen)),
                                             sum(b and not a for a, b in zip(dp[1], seen)), dp[0]))
        missing = [SEGMENTS[i] for i in range(7) if pattern[i] and not seen[i]]
        extra = [SEGMENTS[i] for i in range(7) if seen[i] and not pattern[i]]
        parts = ([f"thiếu thanh {', '.join(missing)}"] if missing else []) +                 ([f"thừa thanh {', '.join(extra)}"] if extra else [])
        text = f"hiển thị sai: giống số {digit}" + (f" nhưng {' và '.join(parts)}" if parts else "")
        return f"{text}; đã thấy {seq}" if seq else text
    if m:
        text = f"đếm sai thứ tự (chờ {m[1]}, thấy {m[2]})"
    elif (m := re.fullmatch(r"wrong_duration_digit_(\d)_([\d.]+)s", reason)):
        text = f"số {m[1]} giữ {m[2]} s, ngoài dung sai"
    elif (m := re.fullmatch(r"digit_(\d)_held_too_long", reason)):
        text = f"đứng ở số {m[1]} quá lâu"   # server them "LED " o truoc (03/12: het lap "LED LED")
    elif reason == "observed_0_to_9_to_0" or reason.startswith("observed_full_cycle_from_"):
        return f"đếm đủ 1 vòng: {seq}"
    elif reason == "led_off":
        text = "không sáng (đã cấp nguồn nhưng không thanh nào sáng)"
    elif reason == "no_stable_digit_in_start_window":
        text = "không đọc được số nào lúc bắt đầu"
    else:
        text = reason
    return f"{text}; đã thấy {seq}" if seq else text
