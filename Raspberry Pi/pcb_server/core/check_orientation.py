"""
Buoc 3: Kiem tra CHIEU cua IC (8 chan, 16 chan) va LED 7 doan.

  .venv/Scripts/python.exe check_orientation.py ffi/board.jpg ffi/test.jpg
  .venv/Scripts/python.exe check_orientation.py ffi/board.jpg ffi/test.jpg --golden ffi/board_ok.jpg

- LED 7 doan: tim CHAM THAP PHAN (DP) bang HoughCircles, xem cham nam o goc nao so voi anh chuan
  (anh chuan: goc duoi-phai; lap nguoc se o goc tren-trai). Khong can --golden.
- Anh ref phai la board DA XAC NHAN lap dung chieu. board.jpg cua project nay da duoc xac nhan.
- Cau hinh orientation_marker="notch_gradient": so khe ban nguyet khoanh tay tren ref
  bang dao ham ngang (sau khi chuyen truc IC), khong de cham tron ghi de ket luan.
- IC dung: neu co --golden, dinh vi than o ca hai anh, so chi tiet giua than
  o hai huong 0/180 do. Mau duoc tim trong cua so rong hon, kiem tra them highpass.
  Neu khong co --golden, so khe khoanh tay tren ref tai hai dau.
- Cac IC khac: dinh vi lai than IC tu hang/cot chan sang. Sau do:
    * IC 16 chan (nam ngang): tim CHAM DEN TRON o mot dau than IC, so voi anh chuan. KHONG can --golden.
    * IC 8 chan (dung): so phan GIUA than IC voi mau tu --golden o hai huong (0 do va xoay 180 do).
      Golden can co chi tiet bat doi xung ro, cung loai IC voi anh kiem tra.
  Khong du dau hieu thi bao "KHONG CHAC" chu khong doan.
"""
import sys, json, argparse
from pathlib import Path
import cv2
import numpy as np

if __package__ in (None, ""):          # chay truc tiep: python core/<file>.py
    from pathlib import Path as _Path
    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from core.align import align_to_reference, align_with_golden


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
def _locate_body_h(img, roi, pad_frac=0.35, min_row=5, pin_value=140, allow_missing=False):
    """IC nam ngang (chan o hai hang tren/duoi). Tra ve (x0,y0,x1,y1) cua than IC, hoac None."""
    X, Y, W, H = roi
    px, py = int(pad_frac * W), int(pad_frac * H)
    x0, y0 = max(0, X - px), max(0, Y - py)
    x1, y1 = min(img.shape[1], X + W + px), min(img.shape[0], Y + H + py)
    hsv = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_BGR2HSV)
    pins = cv2.inRange(hsv, (0, 0, pin_value), (180, 90, 255))         # chan sang (trang/xam)
    pins = cv2.morphologyEx(pins, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, cen = cv2.connectedComponentsWithStats(pins)
    min_pin_area = max(60, .0005 * W * H)
    comps = [(st[i, 0], st[i, 1], st[i, 2], st[i, 3], cen[i]) for i in range(1, n)
             if min_pin_area < st[i, 4] < 4000 and 0.8 < st[i, 2] / max(1, st[i, 3]) < 3.5]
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
            # Mot chan bi toi/che tao khoang cach hai buoc chan, van cung mot hang.
            if gp <= (2.2 if allow_missing else 1.6) * g:
                cur.append(q)
            else:
                runs.append(cur)
                cur = [q]
        runs.append(cur)
        return max(runs, key=len)

    top, bot = chain(best[0]), chain(best[1])
    if allow_missing:
        # Chi giu chan co doi tac o hang doi dien; loai dom sang ngoai luoi chan.
        dense = max((top, bot), key=len)
        pitch = np.median(np.diff(sorted(cp[4][0] for cp in dense)))
        paired_top = [cp for cp in top if any(abs(cp[4][0] - q[4][0]) < .4 * pitch for q in bot)]
        paired_bot = [cp for cp in bot if any(abs(cp[4][0] - q[4][0]) < .4 * pitch for q in top)]
        if len(paired_top) < min_row or len(paired_bot) < min_row:
            return None
        bot = paired_bot
        # Giu chan giua hai dau da xac nhan, ke ca chan doi dien bi toi.
        top = [cp for cp in top if
               min(q[4][0] for q in paired_top) <= cp[4][0] <= max(q[4][0] for q in paired_top)]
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


def _locate_once(img, roi, pad, min_row, pin_value=140, allow_missing=False):
    """Thu ca hai kieu: IC nam ngang (hang chan tren/duoi) va IC dung (cot chan trai/phai). Khung ROI om sat than
    IC co the gan vuong nen KHONG dua vao ty le khung de doan. Uu tien kieu hop voi ty le khung roi thu kieu con lai."""
    x, y, w, h = roi
    t = None
    order = ("h", "v") if w >= h else ("v", "h")
    for kind in order:
        if kind == "h":
            b = _locate_body_h(img, roi, pad, min_row, pin_value, allow_missing)
            if b is not None:
                return b
        else:
            if t is None:
                t = cv2.transpose(img)
            b = _locate_body_h(t, (y, x, h, w), pad, 3, pin_value, allow_missing)  # IC 8 chan: 4 chan moi ben
            if b is not None:
                return (b[1], b[0], b[3], b[2])
    return None


def locate_body(img, roi):
    """Dinh vi than IC tu hang/cot chan. Khung ROI cua ban co the om sat than IC (khong gom chan),
    nen mo rong dan vung tim (35% -> 80% -> 140% kich thuoc khung) cho den khi thay. Ket qua phai
    nam gan tam khung ROI de khong nham sang linh kien khac."""
    x, y, w, h = roi
    cx, cy = x + w / 2, y + h / 2
    for allow_missing in (False, True):
        for pin_value in (140, 120):
            for pad in (0.35, 0.8, 1.4):
                b = _locate_once(img, roi, pad, 5, pin_value, allow_missing)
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


def check_body_template(template_img, aligned, bt, bn):
    """So chi tiet giua than IC voi golden da xac nhan, bu dich chuyen cua chu.

    Bo hai dau/socket khoi mau; mau ngan hon cua so tim de khong ep chu cua hai
    lo IC phai trung toa do. Highpass kiem tra cau truc chi tiet, tranh khop
    chi vi gradient anh sang. Hai cach cham phai cung ung ho mot huong.
    """
    vertical = bt[3] - bt[1] > bt[2] - bt[0]
    if vertical != (bn[3] - bn[1] > bn[2] - bn[0]):
        return {"state": "unsure", "method": "body_template", "detail": "than IC dinh vi khac truc voi golden"}
    size = (160, 280) if vertical else (280, 160)
    t_full = _body_patch(template_img, bt, size)
    n_full = _body_patch(aligned, bn, size)
    w, h = size
    # Cat doi xung de hai huong 0/180 duoc so tren cung vung vat ly.
    mx, my = (.10, .25) if vertical else (.25, .10)
    tx0, ty0, tx1, ty1 = int(mx*w), int(my*h), int((1-mx)*w), int((1-my)*h)
    if vertical:
        win = n_full[int(.10*h):int(.90*h), :]
        reference_win = t_full[int(.10*h):int(.90*h), :]
    else:
        win = n_full[:, int(.10*w):int(.90*w)]
        reference_win = t_full[:, int(.10*w):int(.90*w)]
    t = t_full[ty0:ty1, tx0:tx1]
    highpass = lambda a: a - cv2.GaussianBlur(a, (0, 0), 8)
    # Loc tren ca than truoc khi cat, de bien cat khong tao dac trung gia.
    hp_full_t, hp_full_n = highpass(t_full), highpass(n_full)
    hp_t = hp_full_t[ty0:ty1, tx0:tx1]
    hp_win = hp_full_n[int(.10*h):int(.90*h), :] if vertical else hp_full_n[:, int(.10*w):int(.90*w)]
    if t.std() < 3 or hp_t.std() < 1:
        return {"state": "unsure", "method": "body_template", "detail": "golden thieu chi tiet bat doi xung tren than IC"}
    if _best_ncc(reference_win, cv2.rotate(t, cv2.ROTATE_180)) > .8:
        return {"state": "unsure", "method": "body_template", "detail": "mau than IC gan doi xung 180 do"}
    scores, hp_scores = [], []
    for flipped in (False, True):
        template = cv2.rotate(t, cv2.ROTATE_180) if flipped else t
        hp_template = cv2.rotate(hp_t, cv2.ROTATE_180) if flipped else hp_t
        scores.append(max(_best_ncc(win, cv2.resize(template, None, fx=s, fy=s)) for s in (.9, 1., 1.1)))
        hp_scores.append(max(_best_ncc(hp_win, cv2.resize(hp_template, None, fx=s, fy=s)) for s in (.9, 1., 1.1)))
    s0, s180 = scores
    hp0, hp180 = hp_scores
    state = "unsure"
    if s0 >= .7 and s0 - s180 >= .2 and hp0 >= .55 and hp0 - hp180 >= .15:
        state = "ok"
    elif s180 >= .7 and s180 - s0 >= .2 and hp180 >= .55 and hp180 - hp0 >= .15:
        state = "reversed"
    detail = f"than IC 0 do {s0:.2f} | 180 do {s180:.2f}; chi tiet {hp0:.2f}/{hp180:.2f}"
    if state == "unsure":
        detail += " (chua du bang chung)"
    return {"state": state, "method": "body_template", "detail": detail,
            "s0": round(s0, 3), "s180": round(s180, 3), "hp0": round(hp0, 3), "hp180": round(hp180, 3),
            "template_body": list(bt), "body": list(bn)}


def _notch_scores(gray, template, c, derivative=False):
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
        if derivative and side != c["notch_side"]:
            # A signed spatial derivative changes sign under a 180-degree rotation.
            t = -t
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


def check_notch(template_img, aligned, c, min_score=0.8, min_gap=0.2, edge_mode=False):
    """So khe khoanh tay voi mau da xac nhan dung chieu (ho tro ca IC ngang).

    Cac nguong bao thu nay can duoc danh gia them bang anh U2 lap nguoc that.
    Khong thay khe ro thi tra unsure, khong suy ra nguoc chi tu viec thieu khe.
    """
    method = "notch_gradient" if edge_mode else "notch"
    unsure = {"state": "unsure", "method": method}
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
        result = check_notch(cv2.transpose(template_img), cv2.transpose(aligned), transposed, min_score, min_gap, edge_mode)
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
    new_gray = _prep(aligned)
    if edge_mode:
        # With IC ends at top/bottom, the x derivative suppresses straight socket
        # edges but retains the curved notch. Work before cropping to avoid seams.
        gray = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        new_gray = cv2.Sobel(new_gray, cv2.CV_32F, 1, 0, ksize=3)
    t = gray[ny:ny + nh, nx:nx + nw]
    if t.std() < 4:
        return {**unsure, "detail": "mau khe thieu tuong phan"}
    opposite = "bottom" if side == "top" else "top"
    rs, _ = _notch_scores(gray, t, c, derivative=edge_mode)
    if rs[side] - rs[opposite] < min_gap:
        return {**unsure, "detail": "mau khe khong phan biet ro hai dau IC"}
    scores, positions = _notch_scores(new_gray, t, c, derivative=edge_mode)
    s0, s180 = scores[side], scores[opposite]
    state = "unsure"
    if s0 >= min_score and s0 - s180 >= min_gap:
        state = "ok"
    elif s180 >= min_score and s180 - s0 >= min_gap:
        state = "reversed"
    result = {"state": state, "method": method, "s0": round(s0, 3), "s180": round(s180, 3),
              "detail": f"khe dung huong {s0:.2f} | khe xoay 180 {s180:.2f}"}
    if state == "unsure":
        result["detail"] += " (khe chua ro / hai dau chua du khac biet)"
    else:
        result["pos"] = positions[side if state == "ok" else opposite]
    return result


def _end_curvature(img, body):
    """Fit a notch arc against a straight socket edge at each end of a vertical IC.

    Pin rows locate the search area only. The middle 70% of the body width
    excludes pins; column-normalized edge strength reduces lighting differences.
    Curve-minus-line support suppresses the fixed, straight socket rim.
    """
    x0, y0, x1, y1 = body
    width, height = x1 - x0, y1 - y0
    if width < 40 or not 1.3 < height / width < 2.5:
        return None
    scale = width / 87.0
    half = int(round(30 * scale))
    band = int(round(40 * scale))
    xc = (x0 + x1) // 2
    if xc-half < 0 or xc+half > img.shape[1] or y0 < 0 or y1 > img.shape[0]:
        return None
    scores = {}
    for side in ('top', 'bottom'):
        patch = (img[y0:y0+band, xc-half:xc+half] if side == 'top' else
                 cv2.rotate(img[y1-band:y1, xc-half:xc+half], cv2.ROTATE_180))
        if patch.shape[:2] != (band, 2*half):
            return None
        gray = cv2.GaussianBlur(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY), (0, 0), max(.7, scale))
        edge = np.abs(cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3))
        peak = edge[3:-3].max(axis=0, keepdims=True)
        if float(np.median(peak)) < 8:
            return None
        edge /= np.maximum(peak, 8)
        curve, straight, location = -1.0, -1.0, None
        for cx in range(half-round(7*scale), half+round(7*scale)+1, max(1, round(2*scale))):
            for radius in (round(7*scale), round(10*scale), round(13*scale)):
                xx = np.arange(cx-int(1.5*radius), cx+int(1.5*radius)+1)
                if xx.min() < 0 or xx.max() >= edge.shape[1]:
                    continue
                arc = np.sqrt(np.maximum(0, 1-((xx-cx)/radius)**2))
                for base in range(max(3, round(4*scale)), round(27*scale)):
                    straight = max(straight, float(edge[base, xx].mean()))
                    for depth in (round(3*scale), round(5*scale), round(7*scale), round(9*scale)):
                        yy = np.rint(base+depth*arc).astype(int)
                        if yy.max() >= band-3:
                            continue
                        value = float(edge[yy, xx].mean())
                        if value > curve:
                            curve, location = value, (cx, base+depth)
        if location is None:
            return None
        px, py = location
        pos = ((xc-half+px, y0+py) if side == 'top' else
               (xc+half-1-px, y1-1-py))
        scores[side] = dict(curve=curve, straight=straight, evidence=curve-straight, pos=pos)
    return scores


def check_notch_curvature(ref, aligned, c):
    """Conservative paired-end fallback, calibrated on the confirmed reference.

    The reference must itself separate its notch from its straight end by 0.10.
    A new direction requires at least half that separation (and >=0.10), with
    >=0.80 normalized arc support. Missing contrast/ambiguous ends stay unsure.
    """
    unsure = dict(state='unsure', method='notch_curve')
    if c.get('notch_side') not in ('top', 'bottom'):
        return {**unsure, 'detail': 'kiem tra duong cong chi ap dung IC dung'}
    bt, bn = locate_body(ref, c['roi']), locate_body(aligned, c['roi'])
    if bt is None or bn is None:
        return {**unsure, 'detail': 'khong dinh vi duoc than U2 de loai chan/de'}
    rt, rn = _end_curvature(ref, bt), _end_curvature(aligned, bn)
    if rt is None or rn is None:
        return {**unsure, 'detail': 'dau IC thieu tuong phan / hinh hoc khong phu hop'}
    expected = c['notch_side']
    other = 'bottom' if expected == 'top' else 'top'
    ref_gap = rt[expected]['evidence'] - rt[other]['evidence']
    if ref_gap < .10 or rt[expected]['curve'] < .80:
        return {**unsure, 'detail': 'mau khe chua tach duoc khoi vien de thang'}
    gap = rn[expected]['evidence'] - rn[other]['evidence']
    winner = expected if gap >= 0 else other
    state = 'unsure'
    if abs(gap) >= max(.10, .5*ref_gap) and rn[winner]['curve'] >= .80:
        state = 'ok' if winner == expected else 'reversed'
    result = dict(state=state, method='notch_curve',
                  detail=f"duong cong khe {winner}; chenhlech {gap:.3f}, mau {ref_gap:.3f}",
                  winner=winner,
                  curvature={side: {key: round(value, 4) for key, value in values.items() if key != 'pos'}
                             for side, values in rn.items()}, reference_gap=round(ref_gap, 4))
    if state != 'unsure':
        result['pos'] = rn[winner]['pos']
    return result


def _notch_edge_scores(edge_image, template, c):
    """Match all reference notch edges within 1.5 pixels, checking both directions.

    Chamfer distance tolerates small contour displacement without needing pixel
    intensity agreement. Reverse coverage rejects an unrelated busy edge patch.
    Scores are geometric support, not NCC or probabilities.
    """
    x, y, w, h = c['roi']
    nx, _, nw, _ = c['notch_roi']
    pad = max(8, int(.15*w))
    xa, xb = max(0, nx-pad), min(edge_image.shape[1], nx+nw+pad)
    ranges = {'top': (y-int(.1*h), y+int(.45*h)),
              'bottom': (y+int(.55*h), y+h+int(.15*h))}
    scores = {}
    for side, (ya, yb) in ranges.items():
        ya, yb = max(0, ya), min(edge_image.shape[0], yb)
        win = edge_image[ya:yb, xa:xb]
        distance = cv2.distanceTransform((win == 0).astype(np.uint8), cv2.DIST_L2, 3)
        affinity = np.exp(-distance**2/(2*1.5**2)).astype(np.float32)
        best = dict(score=0.0, coverage=0.0, pos=None)
        for scale in (.9, 1., 1.1):
            ts = cv2.resize(template, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            if side != c['notch_side']:
                ts = cv2.rotate(ts, cv2.ROTATE_180)
            mask = (ts > 0).astype(np.float32)
            count = int(mask.sum())
            if count < 12 or win.shape[0] < ts.shape[0] or win.shape[1] < ts.shape[1]:
                continue
            response = cv2.matchTemplate(affinity, mask, cv2.TM_CCORR)/count
            _, score, _, loc = cv2.minMaxLoc(response)
            if not np.isfinite(score) or score <= best['score']:
                continue
            patch = win[loc[1]:loc[1]+ts.shape[0], loc[0]:loc[0]+ts.shape[1]] > 0
            if not .5*count <= np.count_nonzero(patch) <= 2*count:
                continue
            back_dist = cv2.distanceTransform((mask == 0).astype(np.uint8), cv2.DIST_L2, 3)
            coverage = float(np.exp(-back_dist[patch]**2/(2*1.5**2)).mean())
            best = dict(score=float(np.clip(score, 0, 1)), coverage=coverage,
                        pos=(xa+loc[0]+ts.shape[1]//2, ya+loc[1]+ts.shape[0]//2))
        scores[side] = best
    return scores


def check_normalized_notch_edges(ref, aligned, c):
    """Body-normalized fallback for an explicitly selected manual notch."""
    unsure = dict(state='unsure', method='notch_edges')
    if c.get('notch_side') in ('left', 'right'):
        transposed = dict(c)
        for key in ('roi', 'notch_roi'):
            x, y, w, h = c[key]
            transposed[key] = [y, x, h, w]
        transposed['notch_side'] = 'top' if c['notch_side'] == 'left' else 'bottom'
        result = check_normalized_notch_edges(cv2.transpose(ref), cv2.transpose(aligned), transposed)
        if result.get('pos') is not None:
            result['pos'] = (result['pos'][1], result['pos'][0])
        return result
    # Validate the manually selected marker before using its pixels as a template.
    if check_notch(ref, ref, c, edge_mode=True)['state'] != 'ok':
        return {**unsure, 'detail': 'mau khe chua du phan biet hai dau'}
    bt, bn = locate_body(ref, c['roi']), locate_body(aligned, c['roi'])
    if bt is None or bn is None:
        return {**unsure, 'detail': 'khong dinh vi duoc than IC de chuan hoa khe'}
    if min(bt[2]-bt[0], bn[2]-bn[0]) <= 0 or min(bt[3]-bt[1], bn[3]-bn[1]) <= 0:
        return {**unsure, 'detail': 'than IC khong hop le'}
    sx = (bt[2]-bt[0])/(bn[2]-bn[0])
    sy = (bt[3]-bt[1])/(bn[3]-bn[1])
    if not (.75 <= sx <= 1.33 and .75 <= sy <= 1.33):
        return {**unsure, 'detail': 'kich thuoc than IC lech qua nhieu so voi mau'}
    tx, ty = bt[0]-sx*bn[0], bt[1]-sy*bn[1]
    normalized = cv2.warpAffine(aligned, np.float32([[sx, 0, tx], [0, sy, ty]]),
                                (ref.shape[1], ref.shape[0]))
    def edges(im):
        gray = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), (0, 0), 1)
        return cv2.Canny(gray, 20, 60)
    er, en = edges(ref), edges(normalized)
    x, y, w, h = c['notch_roi']
    template = er[y:y+h, x:x+w]
    if np.count_nonzero(template) < 12:
        return {**unsure, 'detail': 'mau khe thieu duong bien'}
    expected = c['notch_side']
    other = 'bottom' if expected == 'top' else 'top'
    rs = _notch_edge_scores(er, template, c)
    if rs[expected]['score']-rs[other]['score'] < .2:
        return {**unsure, 'detail': 'duong bien mau khong phan biet duoc hai dau'}
    ns = _notch_edge_scores(en, template, c)
    s0, s180 = ns[expected]['score'], ns[other]['score']
    winner = expected if s0 >= s180 else other
    state = 'unsure'
    # The normalized-edge signal depends on package size and the camera
    # fixture.  Keep the conservative historic defaults, but let a component
    # with a verified labelled camera set supply its own calibration.  This is
    # intentionally independent of the generic notch-gradient thresholds.
    min_score = float(c.get('notch_edge_min_score', .8))
    min_gap = float(c.get('notch_edge_min_gap', .2))
    min_coverage = float(c.get('notch_edge_min_coverage', .7))
    if (ns[winner]['score'] >= min_score and abs(s0-s180) >= min_gap
            and ns[winner]['coverage'] >= min_coverage):
        state = 'ok' if winner == expected else 'reversed'
    result = dict(state=state, method='notch_edges', s0=round(s0, 3), s180=round(s180, 3),
                  edge_coverage=round(ns[winner]['coverage'], 3),
                  detail=f"bien khe sau chuan hoa: 0 do {s0:.3f} | 180 do {s180:.3f}; phu nguoc {ns[winner]['coverage']:.3f}")
    if state != 'unsure':
        px, py = ns[winner]['pos']
        result['pos'] = (int(round((px-tx)/sx)), int(round((py-ty)/sy)))
    return result


# ------------------------------------------------------------------ IC: vien khe o hai dau (P2, 23/11/2026)
# Profile USB khay den: khe ban nguyet chi la DUONG VIEN chu U mong, con dau kia cua U1
# co cham tron dac. So mau 0/180 do nham hai dau nay (deu la vet toi tron gan dau IC).
# Cach moi: do mat do duong toi MONG (black-tophat) o tung dau than IC, so hai dau.
# Than IC dinh vi tren ref (ro chan), anh kiem tra chi tinh chinh vi tri bang NCC.
# Nguong lay tu tap phat trien 23/11/2026 (anh USB dung chieu: 1, done, usb_done, raw,
# 111, 13, 123 -> ti le 2.1..>100; anh lap nguoc 2, led_oke -> 0.7..1.4). Chua co anh
# lap nguoc cung anh sang voi anh goc nen 'reversed' chua duoc kiem chung tren anh that.
END_MARK_RATIO = 2.0          # dau co khe phai manh gap >= 2 lan dau kia
END_MARK_MIN = 0.08           # mat do vien khe toi thieu o dau duoc chon
END_MARK_MIN_LOC = 0.30       # NCC toi thieu khi dinh vi lai than IC tren anh kiem tra


def _end_mark_gray(img):
    return cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 1.0).astype(np.float32)


def _end_mark_body(ref, roi, extend=0.06):
    """Than IC tren ref (tu hang chan), noi dai theo truc IC de trum ca hai dau."""
    b = locate_body(ref, roi)
    if b is None:
        return None
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0
    if h > w:
        return x0, y0 - int(extend * h), x1, y1 + int(extend * h)
    return x0 - int(extend * w), y0, x1 + int(extend * w), y1


def _end_mark_scores(gray, body):
    """Mat do duong toi mong o dau A (trai/tren) va dau B (phai/duoi) cua than IC."""
    x0, y0, x1, y1 = body
    p = gray[max(0, y0):y1, max(0, x0):x1]
    if (y1 - y0) > (x1 - x0):
        p = cv2.rotate(p, cv2.ROTATE_90_COUNTERCLOCKWISE)     # dau tren -> trai
    p = cv2.resize(p, (320, max(8, int(320 * p.shape[0] / p.shape[1]))), interpolation=cv2.INTER_AREA)
    h, w = p.shape
    med = float(np.median(p[int(.25 * h):int(.75 * h), int(.3 * w):int(.7 * w)]))
    out = []
    for a, b in ((0.0, 0.22), (0.78, 1.0)):
        win = p[int(.18 * h):int(.82 * h), int(a * w):int(b * w)]
        bh = cv2.morphologyEx(win, cv2.MORPH_BLACKHAT, np.ones((9, 9), np.uint8))
        out.append(float((bh > 0.12 * med).mean()))
    return out


def check_ic_end_marks(ref, aligned, c):
    body = _end_mark_body(ref, c["roi"])
    if body is None:
        return {"state": "unsure", "method": "end_marks", "detail": "khong dinh vi duoc than IC tren anh goc"}
    rg, ng = _end_mark_gray(ref), _end_mark_gray(aligned)
    x0, y0, x1, y1 = body
    pad = 12
    H, W = ng.shape
    if x0 - pad < 0 or y0 - pad < 0 or x1 + pad > W or y1 + pad > H:
        return {"state": "unsure", "method": "end_marks", "detail": "than IC sat mep anh"}
    res = cv2.matchTemplate(ng[y0 - pad:y1 + pad, x0 - pad:x1 + pad], rg[y0:y1, x0:x1], cv2.TM_CCOEFF_NORMED)
    _, loc_score, _, loc = cv2.minMaxLoc(res)
    dx, dy = loc[0] - pad, loc[1] - pad
    if not np.isfinite(loc_score) or loc_score < END_MARK_MIN_LOC:
        return {"state": "unsure", "method": "end_marks",
                "detail": f"khong dinh vi lai duoc than IC tren anh kiem tra (NCC {loc_score:.2f})"}
    ra, rb = _end_mark_scores(rg, body)
    ta, tb = _end_mark_scores(ng, (x0 + dx, y0 + dy, x1 + dx, y1 + dy))
    # Dau co khe tren anh goc da xac nhan dung chieu.
    if ra >= END_MARK_RATIO * rb and ra >= END_MARK_MIN:
        exp, opp = ta, tb
    elif rb >= END_MARK_RATIO * ra and rb >= END_MARK_MIN:
        exp, opp = tb, ta
    else:
        return {"state": "unsure", "method": "end_marks",
                "detail": f"anh goc khong co dau khe ro (A {ra:.3f} | B {rb:.3f})"}
    state = "unsure"
    if exp >= END_MARK_RATIO * opp and exp >= END_MARK_MIN:
        state = "ok"
    elif opp >= END_MARK_RATIO * exp and opp >= END_MARK_MIN:
        state = "reversed"
    detail = f"vien khe dau chuan {exp:.3f} | dau doi dien {opp:.3f} (goc {max(ra, rb):.3f}/{min(ra, rb):.3f})"
    if state == "unsure":
        detail += " -> chua du bang chung"
    return {"state": state, "method": "end_marks", "detail": detail,
            "expected_end": round(exp, 4), "opposite_end": round(opp, 4),
            "locate_ncc": round(float(loc_score), 3), "shift": [int(dx), int(dy)], "body": list(body)}


# ------------------------------------------------------------------ IC: cham trang danh dau (27/11/2026)
# U2 qua nho (khe ~10x7 px o 1920x1080) nen nguoi dung cham son trang len MOT dau than U2
# (dau khong co khe). Dau hieu: vet sang lon o dai giua than IC (tranh hai cot chan sang).
WHITE_MARK_MIN_LEVEL = 170       # muc xam toi thieu cua cham (than IC ~60-80)
WHITE_MARK_ABOVE_MEDIAN = 90     # cham phai sang hon trung vi dai giua it nhat chung nay
WHITE_MARK_MIN_AREA = 0.008      # dien tich toi thieu (ti le dien tich ROI)
# So vi tri cham voi vi tri cham tren anh goc (ti le chieu dai dai tim), khong can biet tam
# than IC (than U2 lien voi thanh socket toi nen kho do). Tap phat trien dataset_fixed_dot:
# bo dung lech 0.00-0.04; U2 nguoc lech ~0.40.
WHITE_MARK_OK_SHIFT = 0.15
WHITE_MARK_REVERSED_SHIFT = 0.25


def _white_mark(img, c):
    """Tra ve (vi tri 0..1 doc truc IC cua cham lon nhat, dien tich, mo ta) hoac (None, 0, mo ta)."""
    x, y, w, h = c["roi"]
    vertical = c.get("notch_side") in ("top", "bottom") if c.get("notch_side") else h >= w
    g = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), (0, 0), 1.5)
    if vertical:
        pad = int(0.08 * h)
        x0, x1, y0, y1 = x + int(0.3 * w), x + int(0.7 * w), max(0, y - pad), min(g.shape[0], y + h + pad)
    else:
        pad = int(0.08 * w)
        x0, x1, y0, y1 = max(0, x - pad), min(g.shape[1], x + w + pad), y + int(0.3 * h), y + int(0.7 * h)
    band = g[y0:y1, x0:x1]
    thr = max(WHITE_MARK_MIN_LEVEL, float(np.median(band)) + WHITE_MARK_ABOVE_MEDIAN)
    bright = cv2.morphologyEx((band > thr).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, _, stats, cents = cv2.connectedComponentsWithStats(bright)
    min_area = WHITE_MARK_MIN_AREA * w * h
    blobs = []
    for i in range(1, n):
        bx, by, bw, bh = stats[i, :4]
        # 29/11/2026: vet sang cham hai dau dai tim la mat bo ngoai socket bi choi (anh co hop
        # che), khong phai cham tren than IC -> bo qua.
        if (vertical and (by == 0 or by + bh >= band.shape[0])) or \
                (not vertical and (bx == 0 or bx + bw >= band.shape[1])):
            continue
        if stats[i, 4] >= min_area:
            t = (cents[i, 1] / band.shape[0]) if vertical else (cents[i, 0] / band.shape[1])
            blobs.append((int(stats[i, 4]), float(t)))
    if not blobs:
        return None, 0, "khong thay cham trang"
    blobs.sort(reverse=True)
    area, t = blobs[0]
    for a2, t2 in blobs[1:]:
        if a2 >= 0.5 * area and abs(t2 - t) >= WHITE_MARK_REVERSED_SHIFT:
            return None, area, "co vet sang lon o ca hai dau"
    return t, area, f"cham trang o vi tri {t:.2f} ({area} px)"


def check_ic_white_mark(ref, aligned, c):
    t_ref, _, d_ref = _white_mark(ref, c)
    if t_ref is None:
        return {"state": "unsure", "method": "white_mark", "detail": "anh goc: " + d_ref}
    t, area, d_new = _white_mark(aligned, c)
    if t is None:
        return {"state": "unsure", "method": "white_mark", "detail": d_new + " -> chua ket luan"}
    shift = abs(t - t_ref)
    # 30/11/2026: nguong rieng tung linh kien (config), mac dinh nhu cu.
    ok_shift = float(c.get("white_mark_ok_shift", WHITE_MARK_OK_SHIFT))
    reversed_shift = float(c.get("white_mark_reversed_shift", WHITE_MARK_REVERSED_SHIFT))
    state = "ok" if shift <= ok_shift else ("reversed" if shift >= reversed_shift else "unsure")
    detail = f"cham trang o {t:.2f} (chuan {t_ref:.2f}, lech {shift:.2f}; {area} px)"
    if state == "unsure":
        detail += " -> chua ket luan"
    return {"state": state, "method": "white_mark", "detail": detail,
            "mark_pos": round(t, 3), "mark_ref_pos": round(t_ref, 3), "mark_area": area}


def check_ic(ref, template_img, aligned, c, has_golden, golden_is_ref=False):
    """IC ngang: cham den; IC dung: than IC da dinh vi tren golden, hoac khe tren ref."""
    if c.get("orientation_marker") == "white_mark":
        return check_ic_white_mark(ref, aligned, c)
    if c.get("orientation_marker") == "end_marks":
        return check_ic_end_marks(ref, aligned, c)
    if c.get("orientation_marker") == "notch_template":
        # Profile co dinh (27/11/2026): so truc tiep mau khe khoanh tay tren ref o hai dau IC,
        # khong qua nhanh cham den. Tap phat trien dataset_fixed: U1 dung 0.96-0.99, U1 nguoc
        # -> reversed (0.88-0.89 o dau doi dien); U2 nguoc -> unsure.
        if c.get("notch_source") != "manual":
            return {"state": "unsure", "method": "notch", "detail": "can ROI khe khoanh tren ref dung chieu"}
        return check_notch(ref, aligned, c, min_score=float(c.get("notch_min_score", .8)),
                           min_gap=float(c.get("notch_min_gap", .2)), edge_mode=False)
    if c.get("orientation_marker") == "notch_gradient":
        # Explicit marker selection prevents the dot heuristic from overriding a
        # user-confirmed notch. Manual coordinates belong to ref, not a warped golden.
        if c.get("notch_source") != "manual":
            return {"state": "unsure", "method": "notch_gradient", "detail": "can ROI khe khoanh tren ref dung chieu"}
        # U2 is physically smaller than U1 in the raw-camera profile.  Its
        # confirmed notch can remain discriminative while its absolute NCC is
        # slightly below the general 0.80 default after full-board alignment.
        # Keep this calibration per component; never weaken U1 implicitly.
        min_score = float(c.get("notch_min_score", .8))
        min_gap = float(c.get("notch_min_gap", .2))
        result = check_notch(ref, aligned, c, min_score=min_score,
                             min_gap=min_gap, edge_mode=True)
        if result['state'] == 'unsure' and c.get('notch_edge_fallback'):
            fallback = check_normalized_notch_edges(ref, aligned, c)
            fallback['gradient_detail'] = result['detail']
            result = fallback
        if result['state'] == 'unsure' and c.get('notch_shape_fallback'):
            fallback = check_notch_curvature(ref, aligned, c)
            fallback['gradient_detail'] = result['detail']
            # Safety rule (13/11/2026, P0).  U2 is decided ONLY by positive
            # evidence from the notch template (check_notch above):
            #   ok       - clear notch at the expected end,
            #   reversed - clear notch at the opposite end,
            # each with the configured min_score / min_gap.  Reaching this
            # point means neither end showed a clear notch, so the answer is
            # 'unsure'.  The curvature fallback is diagnostic only and never
            # decides:
            #  * it called correct boards (normal_2/normal_3, 10/11/2026)
            #    'reversed';
            #  * it still called 9 of 27 correct boards 'ok' after their
            #    notch was erased in memory, so its 'ok' is not evidence of
            #    the half-moon notch.
            # The former 'notch_local_consensus' shortcut ("expected notch
            # weak => reversed") is removed; notch_reversed_max_score is
            # ignored.
            fallback.pop('pos', None)
            curve_state = fallback.get('state')
            fallback['curve_state'] = curve_state
            fallback['state'] = 'unsure'
            fallback['detail'] = ('khong thay mau khe ro o dau chuan lan dau doi dien'
                                  f' -> chua ket luan (tin hieu cong, chi tham khao: '
                                  f"{curve_state}; {fallback.get('detail', '')})")
            return fallback
        return result
    # Khe ve tay cua IC dung giu duoc dau hieu chieu ngay ca khi chan bi socket che.
    if c.get("notch_source") == "manual" and c.get("notch_side") in ("top", "bottom"):
        if has_golden:
            bt, bn = locate_body(template_img, c["roi"]), locate_body(aligned, c["roi"])
            if bt is not None and bn is not None:
                return check_body_template(template_img, aligned, bt, bn)
            # Toa do notch_roi chi duoc khoanh tren ref, khong duoc cat co dinh
            # tu golden khac anh roi goi chu/socket la mau khe.
            if not golden_is_ref:
                return {"state": "unsure", "method": "body_template",
                        "detail": "khong dinh vi duoc than IC tren golden/anh kiem tra"}
        return check_notch(template_img, aligned, c)
    bn = locate_body(aligned, c["roi"])
    if bn is None:
        if c.get("notch_source") == "manual" and (not has_golden or golden_is_ref):
            return check_notch(template_img, aligned, c)
        return {"state": "unsure", "method": "-",
                "detail": "khong dinh vi duoc than IC tren anh kiem tra (thay du hang/cot chan chua? anh co ro khong?)"}
    vertical = (bn[3] - bn[1]) > (bn[2] - bn[0])

    # ---- 1) cham den (chi IC nam ngang) ----
    if not vertical:
        exp, d0 = _dot_side(template_img, c["roi"])
        marker_source = "golden" if has_golden else "ref"
        if exp is None and has_golden:
            # Ref va golden deu da duoc xac nhan dung chieu. Neu cham tren golden
            # thieu tuong phan, dung dau hieu ro tren ref thay vi mau chu yeu.
            exp, d0 = _dot_side(ref, c["roi"])
            marker_source = "ref"
        got, d1 = _dot_side(aligned, c["roi"])
        if exp is not None and got is not None:
            return {"state": "ok" if got == exp else "reversed",
                    "detail": f"{d1} (chuan: {exp}, mau {marker_source})", "method": "dot",
                    "marker_source": marker_source}
        if c.get("notch_source") == "manual" and (not has_golden or golden_is_ref):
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
    return check_body_template(template_img, aligned, bt, bn)


# ------------------------------------------------------------------ main
LABEL = {"ok": "DUNG CHIEU", "reversed": "NGUOC CHIEU  <<<", "unsure": "KHONG CHAC"}
COLOR = {"ok": (0, 200, 0), "reversed": (0, 0, 255), "unsure": (0, 200, 255)}


def load_components(path, orientation_only=True):
    cfg = json.load(open(path))
    comps = cfg["components"] if isinstance(cfg, dict) else cfg
    return [c for c in comps if c["type"] in ("ic", "led7")] if orientation_only else comps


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


def orientation_summary(results):
    bad = [r["name"] for r in results if r["state"] == "reversed"]
    uncertain = [r["name"] for r in results if r["state"] == "unsure"]
    lines = []
    if bad:
        lines.append("NGUOC CHIEU: " + ", ".join(bad))
    if uncertain:
        lines.append("CHUA KET LUAN: " + ", ".join(uncertain))
        lines.append("CHUA THE XAC NHAN TOAN BOARD DUNG CHIEU.")
    elif results and not bad:
        lines.append("DAT: tat ca linh kien duoc kiem tra deu dung chieu.")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", help="anh mau da xac nhan du linh kien va dung chieu")
    ap.add_argument("img")
    ap.add_argument("--golden", help="anh board lap DUNG chieu, chup cung dieu kien voi anh kiem tra")
    ap.add_argument("--config", default="ffi/legacy/configs/config.json")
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
    all_comps = load_components(a.config, orientation_only=False)

    template = ref
    ginfo = None
    if a.golden:
        g = cv2.imread(a.golden)
        if g is None:
            sys.exit(f"Khong doc duoc anh golden: {a.golden}")
        galigned, gH, ginfo = align_to_reference(ref, g, components=all_comps)
        if galigned is None:
            sys.exit("Can chinh anh golden that bai: " + ginfo.get("reason", ""))
        template = galigned
        print(f"Can chinh anh golden:   {ginfo.get('method')}, score={ginfo.get('score')}"
              + ("  <-- KHONG DAT, dung ket luan IC" if not ginfo.get("ok") else ""))
        aligned, _, info = align_with_golden(ref, img, g, gH, ginfo, all_comps)
    else:
        aligned, _, info = align_to_reference(ref, img, components=all_comps)
    if aligned is None:
        sys.exit("CAN CHINH THAT BAI: " + info.get("reason", ""))
    print(f"Can chinh anh kiem tra: {info.get('method')}, score={info.get('score')}"
          + ("  <-- KHONG DAT, dung ket luan chieu" if not info.get("ok") else ""))

    results = inspect_orientation(ref, aligned, comps, info, template if a.golden else None, ginfo)

    print(f"{'Ten':<6}{'Loai':<6}  Ket qua")
    for r in results:
        print(f"{r['name']:<6}{r['type']:<6}  {LABEL[r['state']]:<18} {r['detail']}")
    if not a.golden:
        print("\nAnh ref duoc dung lam mau DUNG CHIEU; IC dung uu tien khe khoanh tay.")
    print("-" * 50)
    print(orientation_summary(results))

    vis = aligned.copy()
    th = max(3, vis.shape[1] // 450)
    fs = vis.shape[1] / 1500
    if not info.get("ok"):
        cv2.rectangle(vis, (0, 0), (vis.shape[1], int(65 * fs)), (0, 0, 0), -1)
        cv2.putText(vis, "CAN CHINH KHONG DAT - CHUA KET LUAN", (12, int(43 * fs)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, COLOR["unsure"], 2, cv2.LINE_AA)
    for r in results:
        if not info.get("ok"):
            continue
        x, y, w, h = r["roi"]
        col = COLOR[r["state"]]
        cv2.rectangle(vis, (x, y), (x + w, y + h), col, th)
        cv2.putText(vis, f"{r['name']} {LABEL[r['state']].replace('  <<<', '')}", (x, max(24, y - 8)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, col, max(2, th - 1), cv2.LINE_AA)
        if "pos" in r:
            cv2.circle(vis, tuple(r["pos"]), int(0.03 * h) + 6, col, th)
        if "body" in r:
            bx0, by0, bx1, by1 = r["body"]
            cv2.rectangle(vis, (bx0, by0), (bx1, by1), (255, 255, 0), max(1, th - 1))
    cv2.imwrite(str(out_path), vis)

    # anh gop loi: cho thay chinh xac script dang so cai gi
    rows = []
    for r in results:
        if r["type"] != "ic" or r.get("method") == "alignment":
            continue
        x, y, w, h = r["roi"]
        crop_t = template[y:y + h, x:x + w]
        crop_n = aligned[y:y + h, x:x + w]
        if r.get("method") == "body_template" and "template_body" in r:
            bt, bn = r["template_body"], r["body"]
            vertical = bt[3] - bt[1] > bt[2] - bt[0]
            def patch_region(img, b, mx, my):
                x0, y0, x1, y1 = b
                bw, bh = x1 - x0, y1 - y0
                return img[int(y0 + my*bh):int(y1 - my*bh), int(x0 + mx*bw):int(x1 - mx*bw)]
            crop_t = patch_region(template, bt, .10 if vertical else .25, .25 if vertical else .10)
            crop_n = patch_region(aligned, bn, 0 if vertical else .10, .10 if vertical else 0)
        tile = [crop_t, cv2.rotate(crop_t, cv2.ROTATE_180), crop_n]
        names = ["MAU (0 do)", "MAU xoay 180", "ANH KIEM TRA"]
        th_ = 380
        parts = []
        for im, nm in zip(tile, names):
            im = cv2.resize(im, (int(im.shape[1] * th_ / im.shape[0]), th_))
            cv2.putText(im, nm, (6, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2, cv2.LINE_AA)
            parts.append(im)
        row = np.hstack(parts)
        if "s0" in r:
            cv2.putText(row, f"0: {r['s0']:.2f} | 180: {r['s180']:.2f}", (6, th_ - 45),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, COLOR[r["state"]], 2, cv2.LINE_AA)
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
