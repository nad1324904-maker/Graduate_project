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
import cv2
import numpy as np

from align import align_to_reference, board_mask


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


def nonboard_map(img, mask, T=12):
    """Mat na pixel KHONG phai phip. Mau phip (a,b trong LAB) lay tu chinh anh nay."""
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)
    ab = lab[:, :, 1:]
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    cu = (cv2.inRange(hsv, (5, 80, 80), (28, 255, 255)) > 0) & (mask > 0)
    med = np.median(ab[cu], axis=0) if cu.sum() > 100 else np.array([144.0, 172.0])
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
             "present": bool(ratio >= thr), "uncertain": bool(thr <= ratio < warn)}
        if f_ref <= 0.05:
            r["note"] = "ROI chuan it vat the, khong du co so ket luan"
        if c["type"] == "ic" and "notch_roi" in c:
            ns, _ = roi_score(rg, ng, c["notch_roi"], pad_frac=0.25, min_pad=6)
            r["notch_score"] = round(ns, 3)
        out.append(r)
    return out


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
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--thr", type=float, default=0.3, help="ty le non-board (moi/chuan) duoi nguong nay => THIEU")
    ap.add_argument("--out", default="result.png")
    a = ap.parse_args()

    ref, img = cv2.imread(a.ref), cv2.imread(a.img)
    if ref is None or img is None:
        sys.exit("Khong doc duoc anh (kiem tra ten file / thu muc).")
    comps = load_components(a.config)

    aligned, H, info = align_to_reference(ref, img)
    if aligned is None:
        sys.exit("CAN CHINH THAT BAI: " + info.get("reason", "") + "  -> chup lai anh ro hon, thay du board.")
    if not info["ok"]:
        print(f"CANH BAO: can chinh kem (score={info['score']}), ket qua co the khong dang tin.\n")

    results = check_presence(ref, aligned, comps, a.thr)
    print(f"{'Ten':<8}{'Loai':<10}{'TyLe':>6}{'NCC':>6}  Ket qua")
    for r in results:
        extra = f"   (khe: {r['notch_score']:.2f})" if "notch_score" in r else ""
        tag = "THIEU  <<<" if not r["present"] else ("CO (nghi ngo?)" if r.get("uncertain") else "CO")
        print(f"{r['name']:<8}{r['type']:<10}{r['score']:>6.2f}{r['ncc']:>6.2f}  {tag}{extra}")
    miss = [r["name"] for r in results if not r["present"]]
    print("-" * 40)
    print("DAT: du linh kien" if not miss else f"THIEU {len(miss)}: {', '.join(miss)}")

    cv2.imwrite(a.out, draw_result(aligned, results, a.thr))
    json.dump({"align": info, "threshold": a.thr, "results": results},
              open("result.json", "w"), indent=2, ensure_ascii=False)
    print(f"-> {a.out}, result.json")
