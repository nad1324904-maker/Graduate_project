"""
Buoc 2: Kiem tra tung linh kiem CO hay THIEU.

  python check_presence.py board.jpg new.jpg                  -> in bang ket qua + result.png + result.json
  python check_presence.py board.jpg new.jpg --thr 0.3        -> doi nguong ty le (mac dinh 0.3)
  python check_presence.py board.jpg new.jpg --config config.json

Y tuong: da can chinh anh moi ve khung anh chuan (align.py), roi voi MOI ROI trong config.json
do "ty le phan khong phai phip" (non-board) trong ROI cua anh moi so voi anh chuan:
 - Linh kien con: ROI van co vat the khac mau phip  -> ty le ~ 0.6-1.2
 - Linh kien thieu: ROI lo phip tron                -> ty le ~ 0.0-0.1
Mau phip duoc hieu chinh RIENG cho tung anh (lay tu chinh anh do) nen khong phu thuoc anh sang/may anh.
Cac pixel nam trong ROI cua linh kien KHAC bi loai ra, de linh kien ke ben khong lam sai ket qua.
Them diem NCC (giong anh chuan) chi de tham khao.
"""
import sys, json, argparse
from pathlib import Path
import cv2
import numpy as np

if __package__ in (None, ""):          # chay truc tiep: python core/<file>.py
    from pathlib import Path as _Path
    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from core.align import align_to_reference, align_with_golden, board_mask


# Hieu chinh tren bo anh webcam raw_matched_orientation ngay 10/11/2026:
# tro dung: NCC 0.727--0.942; thao toan bo tro: -0.134--0.273.
# Giua 0.50 va 0.60 giu UNKNOWN thay vi ket luan vo i.
RESISTOR_NCC_THRESHOLD = 0.50
RESISTOR_NCC_WARN = 0.60


def roi_score(ref_gray, new_gray, roi, pad_frac=0.10, min_pad=8):
    """NCC lon nhat khi truot khung anh chuan trong cua so rong hon mot chut tren anh moi."""
    H, W = ref_gray.shape
    x, y, w, h = roi
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(W, x + w), min(H, y + h)
    if x1 - x0 < 4 or y1 - y0 < 4:
        return 0.0, (0, 0)
    tmpl = ref_gray[y0:y1, x0:x1]
    if tmpl.std() < 1e-3:
        return 0.0, (0, 0)
    pad = int(max(min_pad, pad_frac * max(w, h)))
    wx0, wy0 = max(0, x0 - pad), max(0, y0 - pad)
    wx1, wy1 = min(W, x1 + pad), min(H, y1 + pad)
    win = new_gray[wy0:wy1, wx0:wx1]
    res = cv2.matchTemplate(win, tmpl, cv2.TM_CCOEFF_NORMED)
    _, mx, _, loc = cv2.minMaxLoc(res)
    if not np.isfinite(mx):
        mx = 0.0
    dx, dy = (wx0 + loc[0]) - x0, (wy0 + loc[1]) - y0
    return float(mx), (dx, dy)


def prep(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return cv2.GaussianBlur(g, (0, 0), 1.2).astype(np.float32)


def board_color_stats(img, mask, T=12):
    """Uoc luong mau phip tu chinh vung PCB, khong phu thuoc nguong HSV co dinh.

    Phan lon pixel trong board mask la phip; median Lab a,b vi vay khang duoc
    linh kien den/trang va bong nho. ``background_samples`` la so pixel gan mau
    phip theo nguong T, dung de workflow tu choi anh that su khong phan tach duoc.
    """
    valid = mask > 0
    board_pixels = int(valid.sum())
    if board_pixels < 100:
        return {"board_pixels": board_pixels, "background_samples": 0,
                "median_ab": None}
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)
    ab = lab[:, :, 1:]
    median_ab = np.median(ab[valid], axis=0)
    distance = np.linalg.norm(ab - median_ab, axis=2)
    background_samples = int(((distance <= T) & valid).sum())
    return {"board_pixels": board_pixels, "background_samples": background_samples,
            "median_ab": median_ab.tolist()}


def nonboard_map(img, mask, T=12):
    """Mat na pixel KHONG phai phip, voi mau phip Lab tu chinh anh dang kiem tra."""
    stats = board_color_stats(img, mask, T)
    if stats["median_ab"] is None:
        return np.zeros(img.shape[:2], np.uint8)
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)
    ab = lab[:, :, 1:]
    med = np.asarray(stats["median_ab"], dtype=np.float32)
    nb = (np.linalg.norm(ab - med, axis=2) > T).astype(np.uint8)
    return cv2.morphologyEx(nb, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


def valid_masks(comps, shape):
    """Moi ROI tru phan giao voi ROI cua linh kien khac (de khong tinh nham vat ke ben)."""
    H, W = shape
    out = []
    for c in comps:
        x, y, w, h = c["roi"]
        v = np.zeros((H, W), np.uint8)
        v[max(0, y):y + h, max(0, x):x + w] = 1
        for o in comps:
            if o is c:
                continue
            ox, oy, ow, oh = o["roi"]
            x0, y0, x1, y1 = max(x, ox), max(y, oy), min(x + w, ox + ow), min(y + h, oy + oh)
            if x1 > x0 and y1 > y0:
                v[max(0, y0):y1, max(0, x0):x1] = 0
        out.append(v)
    return out


def check_presence(ref, aligned, comps, thr=0.3, warn=0.45):
    """thr: ty le non-board (moi/chuan) duoi nguong nay => THIEU. warn: duoi nguong nay => nghi ngo."""
    mask = board_mask(ref, dilate=1)
    if mask is None:
        mask = np.full(ref.shape[:2], 255, np.uint8)
    nb_ref, nb_new = nonboard_map(ref, mask), nonboard_map(aligned, mask)
    rg, ng = prep(ref), prep(aligned)
    out = []
    for c, v in zip(comps, valid_masks(comps, ref.shape[:2])):
        n = int(v.sum())
        f_ref = nb_ref[v > 0].sum() / n if n else 0.0
        f_new = nb_new[v > 0].sum() / n if n else 0.0
        ratio = f_new / f_ref if f_ref > 0.05 else 1.0          # ROI chuan gan nhu rong -> khong ket luan duoc
        ncc, shift = roi_score(rg, ng, c["roi"])
        r = {"name": c["name"], "type": c["type"], "roi": c["roi"],
             "score": round(float(ratio), 3), "ncc": round(ncc, 3),
             "present": bool(ratio >= thr), "uncertain": bool(thr <= ratio < warn),
             "presence_method": "nonboard_ratio"}
        if f_ref <= 0.05:
            # Tro trang/nhat mau gan phip nen ti le non-board khong du thong tin.
            # NCC giua ROI mau va ROI moi tach ro tro con/bi thao tren anh webcam
            # da kiem chung. Chi ap dung fallback nay cho resistor; linh kien khac
            # giu UNKNOWN neu mat thong tin mau de tranh mo rong ket luan chua test.
            if c["type"] == "resistor":
                r.update({"score": round(ncc, 3), "present": bool(ncc >= RESISTOR_NCC_THRESHOLD),
                          "uncertain": bool(RESISTOR_NCC_THRESHOLD <= ncc < RESISTOR_NCC_WARN),
                          "presence_method": "resistor_ncc",
                          "nonboard_ratio": round(float(ratio), 3),
                          "ncc_threshold": RESISTOR_NCC_THRESHOLD,
                          "ncc_warn": RESISTOR_NCC_WARN})
            else:
                r["note"] = "ROI chuan it vat the, khong du co so ket luan"
        if c["type"] == "ic" and "notch_roi" in c:
            ns, _ = roi_score(rg, ng, c["notch_roi"], pad_frac=0.25, min_pad=6)
            r["notch_score"] = round(ns, 3)
        out.append(r)
    return out


# P2 (23/11/2026): co/thieu theo MAT DO CANH, cho profile USB den LED trang (phip nhat,
# mau khong con tach duoc tro). Moi anh tu chuan hoa: p90 do lon gradient trong ROI chia
# median gradient tren mat bo cua chinh anh do; roi lay ti le anh moi / anh chuan.
# Kiem chung 23/11/2026:
#  - Anh that thao het dien tro (ffi/legacy/new_background_20261110/missing, 3 anh): 0.05-0.19.
#  - Anh du linh kien cung anh sang (raw_matched_orientation): 0.73-1.09.
#  - Anh USB du linh kien nhung KHAC anh sang voi anh goc 111.jpg: 0.38-1.74.
# Chi dien tro co du lieu thao that; loai khac duoi nguong chi bao nghi ngo (UNKNOWN).
EDGE_MISSING_THR = 0.25
EDGE_PRESENT_THR = 0.40


def _edge_density(img, mask, masks):
    g = prep(img)
    e = cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    base = float(np.median(e[mask > 0])) + 1e-3
    return [float(np.percentile(e[v > 0], 90)) / base if v.any() else 0.0 for v in masks], base


def check_presence_edges(ref, aligned, comps, mask=None,
                         missing_thr=EDGE_MISSING_THR, present_thr=EDGE_PRESENT_THR):
    if mask is None:
        mask = board_mask(ref, dilate=1)
    if mask is None:
        mask = np.full(ref.shape[:2], 255, np.uint8)
    vm = valid_masks(comps, ref.shape[:2])
    d_ref, base_ref = _edge_density(ref, mask, vm)
    d_new, base_new = _edge_density(aligned, mask, vm)
    rg, ng = prep(ref), prep(aligned)
    out = []
    for c, a, b in zip(comps, d_ref, d_new):
        ratio = b / a if a > 1e-6 else 0.0
        ncc, _ = roi_score(rg, ng, c["roi"])
        r = {"name": c["name"], "type": c["type"], "roi": c["roi"],
             "score": round(ratio, 3), "ncc": round(ncc, 3),
             "edge_ref": round(a, 3), "edge_new": round(b, 3),
             "present": bool(ratio >= missing_thr),
             "uncertain": bool(missing_thr <= ratio < present_thr),
             "presence_method": "edge_density"}
        if a < 1.5:
            # ROI chuan gan nhu khong co canh hon mat bo: khong du co so ket luan.
            r["note"] = "ROI chuan it chi tiet, khong du co so ket luan"
        elif ratio < missing_thr and c["type"] != "resistor":
            r["note"] = "mat do canh rat thap nhung chua co anh that thao loai linh kien nay"
        out.append(r)
    return out, dict(edge_base_ref=round(base_ref, 3), edge_base_inspection=round(base_new, 3))


def draw_result(img, results, thr):
    vis = img.copy()
    th = max(3, img.shape[1] // 450)
    fs = img.shape[1] / 1500
    for r in results:
        x, y, w, h = r["roi"]
        col = (0, 0, 255) if not r["present"] else ((0, 200, 255) if r.get("uncertain") else (0, 200, 0))
        cv2.rectangle(vis, (x, y), (x + w, y + h), col, th)
        label = f'{r["name"]} {r["score"]:.2f}' + ("" if r["present"] else " THIEU") + (" ?" if r.get("uncertain") else "")
        cv2.putText(vis, label, (x, max(24, y - 8)), cv2.FONT_HERSHEY_SIMPLEX, fs, col,
                    max(2, th - 1), cv2.LINE_AA)
    n_miss = sum(not r["present"] for r in results)
    banner = f"{len(results) - n_miss}/{len(results)} CO MAT" + (f" | THIEU {n_miss}" if n_miss else " | DAT")
    cv2.rectangle(vis, (0, 0), (vis.shape[1], int(70 * fs)), (0, 0, 0), -1)
    cv2.putText(vis, banner, (20, int(50 * fs)), cv2.FONT_HERSHEY_SIMPLEX, fs * 1.3,
                (0, 0, 255) if n_miss else (0, 255, 0), max(2, th), cv2.LINE_AA)
    return vis


def load_components(path):
    cfg = json.load(open(path))
    comps = cfg["components"] if isinstance(cfg, dict) else cfg
    return [c for c in comps if c.get("type") != "notch"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ref")
    ap.add_argument("img")
    ap.add_argument("--config", default="ffi/legacy/configs/config.json")
    ap.add_argument("--golden", help="anh cung dieu kien chup de can du phong khi can truc tiep khong dat")
    ap.add_argument("--thr", type=float, default=0.3, help="ty le non-board (moi/chuan) duoi nguong nay => THIEU")
    ap.add_argument("--out", default="result.png")
    a = ap.parse_args()
    out_path = Path(a.out)
    json_path = out_path.with_suffix(".json")
    inputs = {Path(p).resolve() for p in (a.ref, a.img, a.config, a.golden) if p}
    if any(p.resolve() in inputs for p in (out_path, json_path)):
        sys.exit("Duong dan ket qua trung file dau vao; hay chon --out khac.")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ref, img = cv2.imread(a.ref), cv2.imread(a.img)
    if ref is None or img is None:
        sys.exit("Khong doc duoc anh (kiem tra ten file / thu muc).")
    comps = load_components(a.config)

    if a.golden:
        golden = cv2.imread(a.golden)
        if golden is None:
            sys.exit("Khong doc duoc anh golden: " + a.golden)
        _, golden_H, golden_info = align_to_reference(ref, golden, components=comps)
        aligned, H, info = align_with_golden(ref, img, golden, golden_H, golden_info, comps)
    else:
        aligned, H, info = align_to_reference(ref, img, components=comps)
    if aligned is None:
        sys.exit("CAN CHINH THAT BAI: " + info.get("reason", "") + "  -> chup lai anh ro hon, thay du board.")
    if not info["ok"]:
        sys.exit(f"CHUA KET LUAN: can chinh khong dat (score={info['score']}); khong xuat ket qua thieu/co linh kien.")

    results = check_presence(ref, aligned, comps, a.thr)
    print(f"{'Ten':<8}{'Loai':<10}{'TyLe':>6}{'NCC':>6}  Ket qua")
    for r in results:
        extra = f"   (khe: {r['notch_score']:.2f})" if "notch_score" in r else ""
        tag = "THIEU  <<<" if not r["present"] else ("CO (nghi ngo?)" if r.get("uncertain") else "CO")
        print(f"{r['name']:<8}{r['type']:<10}{r['score']:>6.2f}{r['ncc']:>6.2f}  {tag}{extra}")
    miss = [r["name"] for r in results if not r["present"]]
    print("-" * 40)
    print("DAT: du linh kien" if not miss else f"THIEU {len(miss)}: {', '.join(miss)}")

    cv2.imwrite(str(out_path), draw_result(aligned, results, a.thr))
    json.dump({"align": info, "threshold": a.thr, "results": results},
              open(json_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"-> {out_path}, {json_path}")
