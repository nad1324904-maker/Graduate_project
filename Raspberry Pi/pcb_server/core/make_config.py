"""
Chuyen truth.json (ban khoanh tay) -> config.json: file cau hinh CHINH THUC cua board chuan.
Moi buoc kiem tra sau nay (co/thieu, doc dien tro, chieu IC/LED) deu doc file nay.

  python make_config.py board.jpg                 -> config.json + config_preview.png
  python make_config.py board.jpg --truth truth.json --out config.json

Quy uoc khoanh (trong annotate): khe IC ve bang khung loai "notch" (phim 8), nam NGAY TREN khe
ban nguyet cua IC. Script tu gan khe vao IC chua no. IC nao chua co khung notch thi duoc uoc luong
theo ty le (co danh dau "notch_source": "estimated" de ban biet ma ve lai cho chinh xac).
"""
import sys, json, argparse
import cv2
import numpy as np



def add_notch_roi(it):
    """Uoc luong khung khe IC theo ty le khung IC (chi dung khi ban chua ve khe bang phim 8)."""
    x, y, w, h = it["roi"]
    if h > 1.2 * w:                                   # IC 8 chan (dung): khe o phia tren
        nw, nh = 0.32 * w, 0.14 * h
        it["notch_roi"] = [int(x + w / 2 - nw / 2), int(y + 0.18 * h), int(nw), int(nh)]
        it["notch_side"] = "top"
    elif w > 1.5 * h:                                 # IC 16 chan (ngang): khe o dau trai
        nw, nh = 0.15 * w, 0.28 * h
        it["notch_roi"] = [int(x + 0.02 * w), int(y + 0.35 * h), int(nw), int(nh)]
        it["notch_side"] = "left"


def iou(a, b):
    iw = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    ih = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    inter = iw * ih
    return inter / (a[2] * a[3] + b[2] * b[3] - inter or 1)


def center_inside(inner, outer):
    cx, cy = inner[0] + inner[2] / 2, inner[1] + inner[3] / 2
    return outer[0] <= cx <= outer[0] + outer[2] and outer[1] <= cy <= outer[1] + outer[3]


def side_of(notch, ic):
    """Khe nam sat canh nao cua khung IC (top/bottom/left/right), tinh theo ty le."""
    x, y, w, h = ic
    cx, cy = notch[0] + notch[2] / 2, notch[1] + notch[3] / 2
    d = {"left": (cx - x) / w, "right": (x + w - cx) / w,
         "top": (cy - y) / h, "bottom": (y + h - cy) / h}
    return min(d, key=d.get)


def build(truth, W, H):
    warnings = []
    notches = [t for t in truth if t["type"] == "notch"]
    comps = [t for t in truth if t["type"] != "notch"]
    used = set()
    out = []

    for c in comps:
        x, y, w, h = c["roi"]
        item = {"name": c["name"], "type": c["type"], "roi": [int(x), int(y), int(w), int(h)]}

        if x < 0 or y < 0 or x + w > W or y + h > H:
            warnings.append(f"{c['name']}: khung nam ngoai anh ({W}x{H})")
        if c["type"] == "resistor":
            item["expected_value"] = None        # dien vao sau, vd "330" (ohm)
            item["tolerance_side"] = None        # tuy chon: "left"/"right" neu can kiem tra chieu vach vang

        if c["type"] == "ic":
            cand = [i for i, n in enumerate(notches) if i not in used and center_inside(n["roi"], c["roi"])]
            if cand:
                i = cand[0]
                used.add(i)
                item["notch_roi"] = [int(v) for v in notches[i]["roi"]]
                item["notch_side"] = side_of(notches[i]["roi"], c["roi"])
                item["notch_source"] = "manual"
            else:
                add_notch_roi(item)               # uoc luong theo ty le khung IC
                if "notch_roi" in item:
                    item["notch_source"] = "estimated"
                    warnings.append(f"{c['name']} (IC): chua co khung notch, dang UOC LUONG - "
                                    f"nen ve lai bang phim 8 trong annotate")
        out.append(item)

    for i, n in enumerate(notches):
        if i not in used:
            warnings.append(f"Khung notch {n['name']} khong nam trong IC nao -> bo qua")

    # kiem tra chong lan / trung ten
    names = [c["name"] for c in out]
    for n in {n for n in names if names.count(n) > 1}:
        warnings.append(f"Ten bi trung: {n}")
    for i in range(len(out)):
        for j in range(i + 1, len(out)):
            v = iou(out[i]["roi"], out[j]["roi"])
            if v > 0.3:
                warnings.append(f"{out[i]['name']} va {out[j]['name']} chong lan nhieu (IoU={v:.2f})")
    return out, warnings


def preview(img, comps):
    vis = img.copy()
    th = max(2, img.shape[1] // 600)
    fs = img.shape[1] / 1800
    for c in comps:
        x, y, w, h = c["roi"]
        cv2.rectangle(vis, (x, y), (x + w, y + h), (0, 200, 0), th)
        cv2.putText(vis, f'{c["name"]}:{c["type"]}', (x, max(20, y - 6)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, (0, 200, 0), max(1, th - 1), cv2.LINE_AA)
        if "notch_roi" in c:
            nx, ny, nw, nh = c["notch_roi"]
            col = (255, 255, 0) if c.get("notch_source") == "manual" else (0, 165, 255)
            cv2.rectangle(vis, (nx, ny), (nx + nw, ny + nh), col, th)
            cv2.putText(vis, f'notch:{c["notch_side"]}', (nx, ny + nh + int(28 * fs)),
                        cv2.FONT_HERSHEY_SIMPLEX, fs * 0.8, col, max(1, th - 1), cv2.LINE_AA)
    return vis


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--truth", default="ffi/legacy/configs/truth.json")
    ap.add_argument("--out", default="ffi/legacy/configs/config.json")
    a = ap.parse_args()

    img = cv2.imread(a.image)
    if img is None:
        sys.exit(f"Khong doc duoc anh: {a.image}")
    H, W = img.shape[:2]
    comps, warns = build(json.load(open(a.truth)), W, H)

    cfg = {"image": a.image, "image_size": [W, H], "components": comps}
    json.dump(cfg, open(a.out, "w"), indent=2, ensure_ascii=False)
    cv2.imwrite("config_preview.png", preview(img, comps))

    from collections import Counter
    cnt = Counter(c["type"] for c in comps)
    print(f"Da tao {a.out}: {len(comps)} linh kien -> " + ", ".join(f"{k}={v}" for k, v in cnt.items()))
    for w_ in warns:
        print("  CANH BAO:", w_)
    print("Xem config_preview.png (khung xanh la = linh kien, vang = notch ve tay, cam = notch uoc luong)")
