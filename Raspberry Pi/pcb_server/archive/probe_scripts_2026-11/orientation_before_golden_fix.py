"""
Buoc 3: Kiem tra CHIEU cua IC (8 chan, 16 chan) va LED 7 doan.

  .venv/Scripts/python.exe check_orientation.py ffi/board.jpg ffi/test.jpg
  .venv/Scripts/python.exe check_orientation.py ffi/board.jpg ffi/test.jpg --golden ffi/board_ok.jpg

- LED 7 doan: tim CHAM THAP PHAN (DP) bang HoughCircles, xem cham nam o goc nao so voi anh chuan
  (anh chuan: goc duoi-phai; lap nguoc se o goc tren-trai). Khong can --golden.
- Anh ref phai la board DA XAC NHAN lap dung chieu. board.jpg cua project nay da duoc xac nhan.
- IC dung co notch_roi khoanh tay: so mau khe tai hai dau, cho phep dich chuyen cuc bo.
  Khong phu thuoc vao viec nhin thay du cac chan IC. Mau doi dien duoc xoay 180 do.
- Cac IC khac: dinh vi lai than IC tu hang/cot chan sang. Sau do:
    * IC 16 chan (nam ngang): tim CHAM DEN TRON o mot dau than IC, so voi anh chuan. KHONG can --golden.
    * IC 8 chan (dung): so phan GIUA than IC voi mau tu --golden o hai huong (0 do va xoay 180 do).
      Chi can --golden khi khong co khe khoanh tay de so sanh.
  Khong du dau hieu thi bao "KHONG CHAC" chu khong doan.
"""
import sys, json, argparse
from pathlib import Path
import cv2
import numpy as np

from align import align_to_reference


# ------------------------------------------------------------------ LED
def find_dp(img, roi):
    """Tim cham DP: duong tron sang o mot trong hai goc cheo (tren-trai / duoi-phai) cua khung LED."""
    x, y, w, h = roi
    g = cv2.GaussianBlur(cv2.cvtColor(img[y:y + h, x:x + w], cv2.COLOR_BGR2GRAY), (5, 5), 1.5)
    rmin, rmax = int(0.02 * h), int(0.045 * h)
    for p2 in (18, 14, 10):                                  # tu chat den long
        cs = cv2.HoughCircles(g, cv2.HOUGH_GRADIENT, dp=1, minDist=20, param1=80, param2=p2,
                              minRadius=max(5, rmin), maxRadius=max(8, rmax))
        if cs is None:
            continue
        for cx, cy, _ in cs[0]:                               # theo thu tu manh -> yeu
            if cx < 0.4 * w and cy < 0.4 * h:
                return "tren-trai", (int(cx) + x, int(cy) + y)
            if cx > 0.6 * w and cy > 0.6 * h:
                return "duoi-phai", (int(cx) + x, int(cy) + y)
    return None, None


def check_led(ref, aligned, c):
    exp, _ = find_dp(ref, c["roi"])
    got, pos = find_dp(aligned, c["roi"])
    if exp is None:
        return {"state": "unsure", "detail": "khong tim thay cham DP tren anh chuan"}
    if got is None:
        return {"state": "unsure", "detail": "khong tim thay cham DP tren anh moi (che/mo/chu)"}
    ok = got == exp
    return {"state": "ok" if ok else "reversed", "detail": f"cham DP o {got} (chuan: {exp})", "pos": pos}


# ------------------------------------------------------------------ IC
# Buoc lech cua can chinh anh that co the len toi vai chuc pixel nen KHONG so theo khung ROI co dinh.
# Thay vao do dinh vi lai THAN IC tu hai hang (hoac hai cot) chan sang, roi moi tim dau hieu chieu.
def _locate_body_h(img, roi, pad_frac=0.35, min_row=5):
    """IC nam ngang (chan o hai hang tren/duoi). Tra ve (x0,y0,x1,y1) cua than IC, hoac None."""
    X, Y, W, H = roi
    px, py = int(pad_frac * W), int(pad_frac * H)
    x0, y0 = max(0, X - px), max(0, Y - py)
    x1, y1 = min(img.shape[1], X + W + px), min(img.shape[0], Y + H + py)
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    pins = cv2.inRange(hsv, (0, 0, 140), (180, 90, 255))                # chan sang (trang/xam)
    pins = cv2.morphologyEx(pins, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(pins)
    comps = [(st[i, 0], st[i, 1], st[i, 2], st[i, 3], cen[i]) for i in range(1, n)
             if 150 < st[i, 4] < 4000 and 0.8 < st[i, 2] / max(1, st[i, 3]) < 3.5]
    if len(comps) < 2 * min_row - 2:
        return None
    # gom cac chan thanh tung HANG (cung y, cung kich thuoc); cac vat sang khac (oc vit terminal...) se tu rot ra
    comps.sort(key=lambda cp: cp[4][1])
    hmed = np.median([cp[3] for cp in comps])
    groups, cur = [], [comps[0]]
    for cp in comps[1:]:
        if cp[4][1] - np.mean([q[4][1] for q in cur]) < 0.8 * hmed:
            cur.append(cp)
        else:
            groups.append(cur)
            cur = [cp]
    groups.append(cur)

    def clean(row):                                                    # cung kich thuoc
        if not row:
            return []
        am = np.median([cp[2] * cp[3] for cp in row])
        return [cp for cp in row if 0.5 < cp[2] * cp[3] / am < 1.7]

    rows = [clean(g) for g in groups]
    rows = [r for r in rows if len(r) >= min_row]
    if len(rows) < 2:
        return None
    cxr, cyr = (X - x0) + W / 2, (Y - y0) + H / 2                       # tam khung ROI trong anh cat
    best, best_d = None, 1e18
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            yi, yj = np.mean([q[4][1] for q in rows[i]]), np.mean([q[4][1] for q in rows[j]])
            if yj - yi < 2.0 * hmed:
                continue
            xs_ = [q[4][0] for q in rows[i] + rows[j]]
            d = abs((yi + yj) / 2 - cyr) + abs(np.mean(xs_) - cxr)      # hai hang gan tam ROI nhat
            if d < best_d:
                best, best_d = (rows[i], rows[j]), d
    if best is None:
        return None
    def chain(row):                                                    # giu chuoi chan cach deu nhau dai nhat
        row = sorted(row, key=lambda q: q[4][0])
        if len(row) < 3:
            return row
        gaps = np.diff([q[4][0] for q in row])
        g = np.median(gaps)
        runs, cur = [], [row[0]]
        for q, gp in zip(row[1:], gaps):
            if gp <= 1.6 * g:
                cur.append(q)
            else:
                runs.append(cur)
                cur = [q]
        runs.append(cur)
        return max(runs, key=len)

    top, bot = chain(best[0]), chain(best[1])
    if len(top) < min_row or len(bot) < min_row:
        return None
    yt = np.median([cp[1] + cp[3] for cp in top])
    yb = np.median([cp[1] for cp in bot])
    xs = [cp[4][0] for cp in top] + [cp[4][0] for cp in bot]
    pitch = np.median(np.diff(sorted(cp[4][0] for cp in top)))
    bx0, bx1 = min(xs) - 0.75 * pitch, max(xs) + 0.75 * pitch
    if yb - yt < 20 or bx1 - bx0 < 40:
        return None
    return int(bx0 + x0), int(yt + y0), int(bx1 + x0), int(yb + y0)


def _locate_once(img, roi, pad, min_row):
    """Thu ca hai kieu: IC nam ngang (hang chan tren/duoi) va IC dung (cot chan trai/phai). Khung ROI om sat than
    IC co the gan vuong nen KHONG dua vao ty le khung de doan. Uu tien kieu hop voi ty le khung roi thu kieu con lai."""
    x, y, w, h = roi
    t = None
    order = ("h", "v") if w >= h else ("v", "h")
    for kind in order:
        if kind == "h":
            b = _locate_body_h(img, roi, pad, min_row)
            if b is not None:
                return b
        else:
            if t is None:
                t = cv2.transpose(img)
            b = _locate_body_h(t, (y, x, h, w), pad, 3)             # IC 8 chan: 4 chan moi ben
            if b is not None:
                return (b[1], b[0], b[3], b[2])
    return None


def locate_body(img, roi):
    """Dinh vi than IC tu hang/cot chan. Khung ROI cua ban co the om sat than IC (khong gom chan),
    nen mo rong dan vung tim (35% -> 80% -> 140% kich thuoc khung) cho den khi thay. Ket qua phai
    nam gan tam khung ROI de khong nham sang linh kien khac."""
    x, y, w, h = roi
    cx, cy = x + w / 2, y + h / 2
    for pad in (0.35, 0.8, 1.4):
        b = _locate_once(img, roi, pad, 5)
        if b is None:
            continue
        bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        # Vung tim rong co the gom nham chan cua linh kien khac thanh mot than IC rat lon.
        if (b[2] - b[0] <= 1.35 * w and b[3] - b[1] <= 1.35 * h
                and abs(bx - cx) <= 0.6 * w + 20 and abs(by - cy) <= 0.6 * h + 20):
            return b
    return None


def _dot_blob(img, body, f=0.65, end=0.22):
    """Dien tich (ty le than IC) cua cham den tron o moi dau than IC (IC nam ngang)."""
    x0, y0, x1, y1 = body
    bw, bh = x1 - x0, y1 - y0
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32)
    ys0, ys1 = y0 + int(0.2 * bh), y0 + int(0.8 * bh)
    med = np.median(g[ys0:ys1, x0 + int(0.25 * bw):x0 + int(0.75 * bw)])
    out = {}
    for side, (a, b) in {"trai": (0.0, end), "phai": (1 - end, 1.0)}.items():
        win = g[ys0:ys1, x0 + int(a * bw):x0 + int(b * bw)]
        m = cv2.morphologyEx((win < f * med).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        best = 0.0
        for k in cs:
            ar, pr = cv2.contourArea(k), cv2.arcLength(k, True)
            if pr > 0 and 4 * np.pi * ar / (pr * pr) > 0.6:             # tron
                best = max(best, ar)
        out[side] = best / (bw * bh)
    return out


def _dot_side(img, roi):
    body = locate_body(img, roi)
    if body is None:
        return None, "khong dinh vi duoc than IC (chan khong ro?)"
    if (body[3] - body[1]) > (body[2] - body[0]):
        return None, "IC dung: khong dung phuong phap cham den"
    d = _dot_blob(img, body)
    big, small = max(d, key=d.get), min(d, key=d.get)
    if d[big] < 0.004 or d[small] > 0.35 * d[big]:
        return None, f"khong thay cham den tron ro rang (trai={d['trai']*1e3:.1f}, phai={d['phai']*1e3:.1f})"
    return big, f"cham den o dau {big} (trai={d['trai']*1e3:.1f}, phai={d['phai']*1e3:.1f})"


def body_interior(body, vertical):
    """Chi lay phan GIUA than IC. Cac chan va mep socket doi xung qua phep xoay 180 do nen khong giup phan biet
    chieu, con lam chenh lech giua hai huong nho di -> bo chung ra."""
    x0, y0, x1, y1 = body
    w, h = x1 - x0, y1 - y0
    mx, my = (0.24, 0.12) if vertical else (0.06, 0.12)
    return int(x0 + mx * w), int(y0 + my * h), int(x1 - mx * w), int(y1 - my * h)


def _prep(img):
    return cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 2.0).astype(np.float32)


def _body_patch(img, body, size):
    x0, y0, x1, y1 = body
    return cv2.resize(_prep(img)[y0:y1, x0:x1], size, interpolation=cv2.INTER_AREA)


def _best_ncc(win, tmpl):
    if win.shape[0] < tmpl.shape[0] or win.shape[1] < tmpl.shape[1] or tmpl.std() < 1e-3:
        return 0.0
    return float(np.nanmax(cv2.matchTemplate(win, tmpl, cv2.TM_CCOEFF_NORMED)))


def _notch_scores(gray, template, c):
    """Tim khe trong hai dai dau IC, khong dung tam ROI de suy ra vi tri khe doi dien.

    ROI co the lech tam than IC do gom ca socket. Moi dau duoc tim cuc bo rieng,
    gioi han theo truc giua khe de tranh khop nham voi cac chan o hai ben.
    """
    x, y, w, h = c["roi"]
    nx, _, nw, _ = c["notch_roi"]
    px = max(8, int(0.15 * w))
    xa, xb = max(0, nx - px), min(gray.shape[1], nx + nw + px)
    ranges = {"top": (y - int(0.1 * h), y + int(0.45 * h)),
              "bottom": (y + int(0.55 * h), y + h + int(0.15 * h))}
    scores, positions = {}, {}
    for side, (ya, yb) in ranges.items():
        ya, yb = max(0, ya), min(gray.shape[0], yb)
        win = gray[ya:yb, xa:xb]
        t = template if side == c["notch_side"] else cv2.rotate(template, cv2.ROTATE_180)
        best, pos = -1.0, None
        for scale in (0.9, 1.0, 1.1):
            ts = cv2.resize(t, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
            if min(ts.shape) < 4 or win.shape[0] < ts.shape[0] or win.shape[1] < ts.shape[1]:
                continue
            response = cv2.matchTemplate(win, ts, cv2.TM_CCOEFF_NORMED)
            _, score, _, loc = cv2.minMaxLoc(response)
            if np.isfinite(score) and score > best:
                best, pos = float(score), (xa + loc[0] + ts.shape[1] // 2,
                                          ya + loc[1] + ts.shape[0] // 2)
        scores[side], positions[side] = best, pos
    return scores, positions


def check_notch(template_img, aligned, c, min_score=0.8, min_gap=0.2):
    """So khe khoanh tay voi mau da xac nhan dung chieu (ho tro ca IC ngang).

    Cac nguong bao thu nay can duoc danh gia them bang anh U2 lap nguoc that.
    Khong thay khe ro thi tra unsure, khong suy ra nguoc chi tu viec thieu khe.
    """
    unsure = {"state": "unsure", "method": "notch"}
    if aligned.shape != template_img.shape:
        return {**unsure, "detail": "anh chua cung khung toa do voi mau"}
    if c.get("notch_side") in ("left", "right"):
        # Chuyen IC ngang ve cung he toa do voi IC dung; khong thay doi cau hinh.
        transposed = dict(c)
        for key in ("roi", "notch_roi"):
            box = c.get(key)
            if not isinstance(box, (list, tuple)) or len(box) != 4:
                return {**unsure, "detail": "ROI hoac notch_roi khong hop le"}
            transposed[key] = [box[1], box[0], box[3], box[2]]
        transposed["notch_side"] = "top" if c["notch_side"] == "left" else "bottom"
        result = check_notch(cv2.transpose(template_img), cv2.transpose(aligned), transposed, min_score, min_gap)
        if "pos" in result:
            result["pos"] = (result["pos"][1], result["pos"][0])
        return result
    roi, notch = c.get("roi"), c.get("notch_roi")
    for box in (roi, notch):
        if not isinstance(box, (list, tuple)) or len(box) != 4 or not all(isinstance(v, int) for v in box):
            return {**unsure, "detail": "ROI hoac notch_roi khong hop le"}
        x, y, w, h = box
        if x < 0 or y < 0 or w < 4 or h < 4 or x + w > template_img.shape[1] or y + h > template_img.shape[0]:
            return {**unsure, "detail": "ROI hoac notch_roi nam ngoai anh / qua nho"}
    x, y, w, h = roi
    nx, ny, nw, nh = notch
    side = c.get("notch_side")
    if (side not in ("top", "bottom") or nx < x or ny < y or nx + nw > x + w or ny + nh > y + h
            or (side == "top" and ny + nh > y + 0.45 * h)
            or (side == "bottom" and ny < y + 0.55 * h)):
        return {**unsure, "detail": "khe khoanh tay khong nam tai dau IC dung da khai bao"}
    gray = _prep(template_img)
    t = gray[ny:ny + nh, nx:nx + nw]
    if t.std() < 4:
        return {**unsure, "detail": "mau khe thieu tuong phan"}
    opposite = "bottom" if side == "top" else "top"
    rs, _ = _notch_scores(gray, t, c)
    if rs[side] - rs[opposite] < min_gap:
        return {**unsure, "detail": "mau khe khong phan biet ro hai dau IC"}
    scores, positions = _notch_scores(_prep(aligned), t, c)
    s0, s180 = scores[side], scores[opposite]
    state = "unsure"
    if s0 >= min_score and s0 - s180 >= min_gap:
        state = "ok"
    elif s180 >= min_score and s180 - s0 >= min_gap:
        state = "reversed"
    result = {"state": state, "method": "notch", "s0": round(s0, 3), "s180": round(s180, 3),
              "detail": f"khe dung huong {s0:.2f} | khe xoay 180 {s180:.2f}"}
    if state == "unsure":
        result["detail"] += " (khe chua ro / hai dau chua du khac biet)"
    else:
        result["pos"] = positions[side if state == "ok" else opposite]
    return result


def check_ic(ref, template_img, aligned, c, has_golden, golden_is_ref=False):
    """IC 16 chan (nam ngang): tim cham den tron o mot dau than IC, so voi anh chuan (khong can golden).
       IC 8 chan (dung): so THAN IC (da dinh vi lai) voi mau tu --golden o hai huong 0/180 do."""
    # Khe ve tay cua IC dung giu duoc dau hieu chieu ngay ca khi chan bi socket che.
    if c.get("notch_source") == "manual" and c.get("notch_side") in ("top", "bottom"):
        return check_notch(template_img, aligned, c)
    bn = locate_body(aligned, c["roi"])
    if bn is None:
        if c.get("notch_source") == "manual":
            return check_notch(template_img, aligned, c)
        return {"state": "unsure", "method": "-",
                "detail": "khong dinh vi duoc than IC tren anh kiem tra (thay du hang/cot chan chua? anh co ro khong?)"}
    vertical = (bn[3] - bn[1]) > (bn[2] - bn[0])

    # ---- 1) cham den (chi IC nam ngang) ----
    if not vertical:
        exp, d0 = _dot_side(template_img, c["roi"])
        got, d1 = _dot_side(aligned, c["roi"])
        if exp is not None and got is not None:
            return {"state": "ok" if got == exp else "reversed",
                    "detail": f"{d1} (chuan: {exp})", "method": "dot"}
        if c.get("notch_source") == "manual":
            return check_notch(template_img, aligned, c)
        if not has_golden:
            return {"state": "unsure", "detail": "dau hieu cham den: " + (d1 if got is None else d0),
                    "method": "dot"}
    elif not has_golden:
        return {"state": "unsure", "method": "template",
                "detail": "IC dung can khe khoanh tay hoac --golden voi than IC dinh vi duoc"}

    # ---- 2) so than IC voi mau golden o hai huong ----
    bt = locate_body(template_img, c["roi"])
    if bt is None:
        msg = "khong dinh vi duoc than IC tren anh golden"
        if golden_is_ref:
            msg += " (chan bi che; can khe khoanh tay hoac anh mau thay ro chan IC)"
        return {"state": "unsure", "method": "template", "detail": msg}
    bt, bn = body_interior(bt, vertical), body_interior(bn, vertical)
    size = (160, 90) if not vertical else (80, 160)
    T = _body_patch(template_img, bt, size)
    # cua so tim: than IC cua anh kiem tra, mo rong 6% moi phia de bu sai so dinh vi
    bw, bh = bn[2] - bn[0], bn[3] - bn[1]
    ex, ey = int(0.06 * bw), int(0.06 * bh)
    xa, ya, xb, yb = max(0, bn[0] - ex), max(0, bn[1] - ey), bn[2] + ex, bn[3] + ey
    scale = (size[0] / max(1, bw), size[1] / max(1, bh))
    win = cv2.resize(_prep(aligned)[ya:yb, xa:xb], None, fx=scale[0], fy=scale[1], interpolation=cv2.INTER_AREA)
    s0, s180 = _best_ncc(win, T), _best_ncc(win, cv2.rotate(T, cv2.ROTATE_180))
    detail = f"giong mau {s0:.2f} | giong mau xoay 180: {s180:.2f}"
    if s0 >= 0.3 and s0 - s180 >= 0.12:
        st = "ok"
    elif s180 >= 0.3 and s180 - s0 >= 0.12:
        st = "reversed"
    else:
        st, detail = "unsure", detail + "  (khong du chenh lech de ket luan)"
    return {"state": st, "detail": detail, "s0": round(s0, 3), "s180": round(s180, 3), "method": "template"}


# ------------------------------------------------------------------ main
LABEL = {"ok": "DUNG CHIEU", "reversed": "NGUOC CHIEU  <<<", "unsure": "KHONG CHAC"}
COLOR = {"ok": (0, 200, 0), "reversed": (0, 0, 255), "unsure": (0, 200, 255)}


def load_components(path):
    cfg = json.load(open(path))
    comps = cfg["components"] if isinstance(cfg, dict) else cfg
    return [c for c in comps if c["type"] in ("ic", "led7")]


def inspect_orientation(ref, aligned, comps, info, template_img=None, golden_info=None):
    """Chi phan loai khi can chinh dat; anh ref phai da xac nhan dung chieu."""
    template = ref if template_img is None else template_img
    results = []
    for c in comps:
        if aligned is None or not info.get("ok") or aligned.shape != ref.shape:
            r = {"state": "unsure", "method": "alignment", "detail": "can chinh khong dat; khong ket luan chieu"}
        elif c["type"] == "ic" and (template.shape != ref.shape or
                                     (golden_info is not None and not golden_info.get("ok"))):
            r = {"state": "unsure", "method": "alignment", "detail": "can chinh anh golden khong dat"}
        else:
            r = check_led(ref, aligned, c) if c["type"] == "led7" else check_ic(
                ref, template, aligned, c, template_img is not None, template_img is ref)
        r.update({"name": c["name"], "type": c["type"], "roi": c["roi"]})
        results.append(r)
    return results


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", help="anh mau da xac nhan du linh kien va dung chieu")
    ap.add_argument("img")
    ap.add_argument("--golden", help="anh board lap DUNG chieu, chup cung dieu kien voi anh kiem tra")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--out", default="ffi/result_orientation.png")
    a = ap.parse_args()
    out_path = Path(a.out)
    json_path = out_path.with_suffix(".json")
    debug_path = out_path.with_name(out_path.stem + "_debug.png")
    inputs = {Path(p).resolve() for p in (a.ref, a.img, a.golden, a.config) if p}
    if any(p.resolve() in inputs for p in (out_path, json_path, debug_path)):
        sys.exit("Duong dan ket qua trung file dau vao; hay chon --out khac.")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    ref, img = cv2.imread(a.ref), cv2.imread(a.img)
    if ref is None or img is None:
        sys.exit("Khong doc duoc anh (kiem tra ten file / thu muc).")
    comps = load_components(a.config)

    aligned, _, info = align_to_reference(ref, img)
    if aligned is None:
        sys.exit("CAN CHINH THAT BAI: " + info.get("reason", ""))
    print(f"Can chinh anh kiem tra: {info.get('method')}, score={info.get('score')}"
          + ("  <-- THAP, ket qua IC co the sai" if info.get("score", 1) < 0.4 else ""))
    template = ref
    ginfo = None
    if a.golden:
        g = cv2.imread(a.golden)
        if g is None:
            sys.exit(f"Khong doc duoc anh golden: {a.golden}")
        galigned, _, ginfo = align_to_reference(ref, g)
        if galigned is None:
            sys.exit("Can chinh anh golden that bai: " + ginfo.get("reason", ""))
        template = galigned
        print(f"Can chinh anh golden:   {ginfo.get('method')}, score={ginfo.get('score')}"
              + ("  <-- THAP, ket qua IC co the sai" if ginfo.get("score", 1) < 0.4 else ""))

    results = inspect_orientation(ref, aligned, comps, info, template if a.golden else None, ginfo)

    print(f"{'Ten':<6}{'Loai':<6}  Ket qua")
    for r in results:
        print(f"{r['name']:<6}{r['type']:<6}  {LABEL[r['state']]:<18} {r['detail']}")
    if not a.golden:
        print("\nAnh ref duoc dung lam mau DUNG CHIEU; IC dung uu tien khe khoanh tay.")
    bad = [r["name"] for r in results if r["state"] == "reversed"]
    print("-" * 50)
    print("NGUOC CHIEU: " + ", ".join(bad) if bad else "Khong phat hien linh kien nguoc chieu")
    uncertain = [r["name"] for r in results if r["state"] == "unsure"]
    if uncertain:
        print("CHUA KET LUAN: " + ", ".join(uncertain))

    vis = aligned.copy()
    th = max(3, vis.shape[1] // 450)
    fs = vis.shape[1] / 1500
    for r in results:
        x, y, w, h = r["roi"]
        col = COLOR[r["state"]]
        cv2.rectangle(vis, (x, y), (x + w, y + h), col, th)
        cv2.putText(vis, f"{r['name']} {LABEL[r['state']].replace('  <<<', '')}", (x, max(24, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, col, max(2, th - 1), cv2.LINE_AA)
        if "pos" in r:
            cv2.circle(vis, tuple(r["pos"]), int(0.03 * h) + 6, col, th)
    cv2.imwrite(str(out_path), vis)

    # anh gop loi: cho thay chinh xac script dang so cai gi
    rows = []
    for r in results:
        if r["type"] != "ic":
            continue
        x, y, w, h = r["roi"]
        crop_t = template[y:y + h, x:x + w]
        crop_n = aligned[y:y + h, x:x + w]
        tile = [crop_t, cv2.rotate(crop_t, cv2.ROTATE_180), crop_n]
        names = ["MAU (0 do)", "MAU xoay 180", "ANH KIEM TRA"]
        th_ = 380
        parts = []
        for im, nm in zip(tile, names):
            im = cv2.resize(im, (int(im.shape[1] * th_ / im.shape[0]), th_))
            cv2.putText(im, nm, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
            parts.append(im)
        row = np.hstack(parts)
        cv2.putText(row, f"{r['name']}: {LABEL[r['state']].replace('  <<<', '')}", (6, th_ - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.9, COLOR[r["state"]], 2, cv2.LINE_AA)
        rows.append(row)
    if rows:
        wmax = max(r_.shape[1] for r_ in rows)
        rows = [cv2.copyMakeBorder(r_, 0, 8, 0, wmax - r_.shape[1], cv2.BORDER_CONSTANT) for r_ in rows]
        cv2.imwrite(str(debug_path), np.vstack(rows))
        print(f"Anh gop loi (de kiem tra IC): {debug_path}")
    json_path.write_text(json.dumps({"align": info, "golden_align": ginfo, "results": results},
                                    indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"-> {out_path}, {json_path}")
