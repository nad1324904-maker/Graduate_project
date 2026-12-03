"""
Buoc 1: Khoanh vung vi tri linh kien tren PCB.
Chay:  python locate_components.py board.png            -> tu dong tim + xuat rois.json + preview.png
       python locate_components.py board.png --manual   -> tu ve ROI bang chuot (chinh xac nhat)
"""
import sys, json
import cv2
import numpy as np

# ---------- 1. Tach board khoi nen ----------
def find_board(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    m = cv2.inRange(hsv, (5, 90, 90), (28, 255, 255))          # mau phip nau/cam
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
    cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cnts, key=cv2.contourArea) if cnts else None
    # Webcam voi saturation thap lam phip vang thanh vang/xam nhat.
    # Chi thu nguong rong hon khi cach cu khong tim duoc vung board du lon;
    # giu nguyen nhanh cu cho anh da hoat dong va van loai nen vai xanh/toi.
    min_board_area = 0.15 * img.shape[0] * img.shape[1]
    if c is None or cv2.contourArea(c) < min_board_area:
        pale = cv2.inRange(hsv, (0, 0, 100), (45, 255, 255))
        pale = cv2.morphologyEx(pale, cv2.MORPH_CLOSE, np.ones((41, 41), np.uint8))
        candidates, _ = cv2.findContours(pale, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if candidates:
            candidate = max(candidates, key=cv2.contourArea)
            if cv2.contourArea(candidate) >= min_board_area:
                c = candidate
    if c is None:
        raise ValueError("Khong tim thay board mau vang/cam trong anh.")
    c = cv2.convexHull(c)          # bao long: LED/IC khong phai mau phip nen contour bi lom
    return cv2.boundingRect(c), c


def _largest_inner_bright(raw_bright, k0, min_area_frac, H, W):
    """Vung sang lon nhat khong cham mep anh; tra (labels, chi so) hoac None."""
    best = None
    # 29/11/2026: khi khay sat mep anh, vung bo co the dinh vao dai sang ngoai khay qua mot
    # cau noi hep (anh TCP that: bo dich ~90 px, camera doi do cao). Chi khi lan dau that bai
    # moi mo manh hon de cat cau noi; anh da tach duoc o lan dau giu nguyen ket qua cu.
    # Anh thu nho (board_quad, rong 1000 px) can nhan lon hon: anh TCP 29/11 can >= 45 px.
    for k in (k0, 3 * k0 + 4, 5 * k0 + 6, 9 * k0 + 4, 13 * k0 + 4):
        bright = cv2.morphologyEx(raw_bright, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(bright)
        for i in range(1, n):
            x, y, w, h, area = stats[i]
            if area < min_area_frac * H * W or x == 0 or y == 0 or x + w >= W or y + h >= H:
                continue
            if best is None or area > stats[best][4]:
                best = i
        if best is not None:
            return labels, best
    return None


def find_board_dark_tray(img, min_area_frac=0.10, min_fill=0.90):
    """Tach bo theo DO SANG so voi khay den (P2, 23/11/2026), khong dua vao mau phip.

    Dung cho profile USB khay den: duoi den LED trang, phip nhat gan nhu xam nen loc
    theo hue (find_board) bi mat goc bo. Bo la vung sang lon nhat KHONG cham mep anh
    (nen bang tai/vat ngoai khay bi vien khay den tach ra). Lo do IC/LED toi duoc lap
    bang bao loi. Tu choi neu vung tim duoc khong giong hinh chu nhat.
    """
    v = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 2], (0, 0), 3)
    otsu, _ = cv2.threshold(v, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    # Nguong thap hon Otsu de giu mep bo bi bong; van cao hon khay den (~30-70).
    thr = float(np.clip(0.75 * otsu, 80, 130))
    H, W = v.shape
    k0 = max(3, int(round(img.shape[1] / 200))) | 1
    best = None
    # 30/11/2026 toi (bo 4 TCP): den hop sang hon -> vien khay tren vuot nguong, bo dinh nen sang o mep anh.
    # Chi khi nguong dau that bai moi thu nguong cao hon (toi da = Otsu); anh tach duoc o lan dau giu nguyen.
    for thr in (thr, max(thr, 0.9 * otsu), max(thr, float(otsu))):
        raw_bright = (v > thr).astype(np.uint8)
        best = _largest_inner_bright(raw_bright, k0, min_area_frac, H, W)
        if best is not None:
            labels, best = best
            break
    if best is None:
        raise ValueError("Khong tim thay vung bo sang tach khoi khay den.")
    cnts, _ = cv2.findContours((labels == best).astype(np.uint8), cv2.RETR_EXTERNAL,
                               cv2.CHAIN_APPROX_SIMPLE)
    c = cv2.convexHull(max(cnts, key=cv2.contourArea))
    (_, (rw, rh), _) = cv2.minAreaRect(c)
    fill = cv2.contourArea(c) / max(1.0, rw * rh)
    if fill < min_fill:
        raise ValueError(f"Vung bo khong giong hinh chu nhat (fill={fill:.2f}).")
    return cv2.boundingRect(c), c


# ---------- 2. Tim ung vien linh kien ----------
# Chia 4 nhom, moi nhom co mat na rieng de cac vat sat nhau khong dinh thanh 1 khoi:
#   (1) xanh la -> terminal   (2) xanh duong -> bien tro
#   (3) vat den/xam lon -> LED, IC, nut nhan   (4) vat nho khac nen cuc bo -> dien tro, tu
K = lambda n: np.ones((n, n), np.uint8)


def boxes_from(mask, min_area, pad=0):
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    res = []
    for c in cnts:
        x, y, w, h = cv2.boundingRect(c)
        if w * h >= min_area:
            res.append([x - pad, y - pad, w + 2 * pad, h + 2 * pad])
    return res


def overlap_frac(a, b):                      # giao / dien tich cua o NHO hon
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    return max(0, x2 - x1) * max(0, y2 - y1) / max(1, min(a[2] * a[3], b[2] * b[3]))


def find_candidates(img, board_box, board_cnt, work_w=860, thr=28):
    sc = work_w / img.shape[1]
    small = cv2.resize(img, None, fx=sc, fy=sc)
    Hb, Wb = small.shape[:2]
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    min_area = 0.0015 * Wb * Hb

    cnt_s = (board_cnt * sc).astype(np.int32)
    inside = np.zeros((Hb, Wb), np.uint8)
    cv2.drawContours(inside, [cnt_s], -1, 255, -1)
    inside_wide = cv2.erode(inside, K(5))
    inside_narrow = cv2.erode(inside, K(45))

    # (1) terminal - cho phep nho ra ngoai board
    green = cv2.inRange(hsv, (40, 80, 50), (85, 255, 255))
    green = cv2.morphologyEx(green, cv2.MORPH_CLOSE, K(15))
    term = boxes_from(green, min_area)

    # (2) bien tro
    blue = cv2.inRange(hsv, (100, 120, 60), (130, 255, 255))
    blue = cv2.morphologyEx(blue, cv2.MORPH_CLOSE, K(9))
    trim = boxes_from(blue, min_area, pad=3)

    # (3) vat den/xam lon: bao hoa thap hoac rat toi; tru vung xanh la
    dark = cv2.bitwise_or(cv2.inRange(hsv, (0, 0, 0), (180, 55, 180)),
                          cv2.inRange(hsv, (0, 0, 0), (180, 255, 80)))
    dark = cv2.bitwise_and(dark, inside_wide)
    dark[cv2.dilate(green, K(15)) > 0] = 0
    dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, K(15))     # bo dom nho
    dark = cv2.erode(dark, K(9))                             # tach cac vat sat nhau
    blk = boxes_from(dark, min_area, pad=12)                 # pad: bu erode + om ca chan IC (mau bac)
    # bo cac manh nam long trong o den lon hon (vd: cac doan sang cua LED)
    blk = [b for i, b in enumerate(blk)
           if not any(j != i and overlap_frac(b, o) > 0.4 and o[2] * o[3] > b[2] * b[3]
                      for j, o in enumerate(blk))]

    # (4) vat nho: khac biet so voi nen cuc bo
    lab = cv2.cvtColor(small, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg = cv2.medianBlur(small, int(0.12 * Wb) | 1)
    bg_lab = cv2.cvtColor(bg, cv2.COLOR_BGR2LAB).astype(np.float32)
    small_m = (np.linalg.norm(lab - bg_lab, axis=2) > thr).astype(np.uint8) * 255
    small_m = cv2.bitwise_and(small_m, inside_narrow)
    for (bx_, by_, bw_, bh_) in trim + term:                 # xoa han vung bien tro / terminal
        small_m[max(0, by_ - 6):by_ + bh_ + 6, max(0, bx_ - 6):bx_ + bw_ + 6] = 0
    small_m[cv2.dilate(dark, K(15)) > 0] = 0                 # bo vat den lon
    small_m[cv2.dilate(green, K(15)) > 0] = 0
    small_m = cv2.morphologyEx(small_m, cv2.MORPH_OPEN, K(3))
    small_m = cv2.morphologyEx(small_m, cv2.MORPH_CLOSE, K(9))
    small_m = cv2.dilate(small_m, K(5))
    cv2.imwrite("debug_mask.png", small_m)
    smalls = boxes_from(small_m, min_area)

    items = [(b, "terminal") for b in term] + [(b, "trimpot") for b in trim]
    big = term + trim + blk
    for b in blk:
        items.append((b, guess_type(b[2], b[3], Wb, Hb, dark_obj=True)))
    for b in smalls:
        if any(overlap_frac(b, o) > 0.25 for o in big):
            continue
        x, y, w, h = b
        typ = guess_type(w, h, Wb, Hb)
        if typ == "other":                                   # khong phai dien tro
            p = hsv[max(0, y):y + h, max(0, x):x + w]
            metal = cv2.inRange(p, (0, 0, 110), (180, 70, 255))   # anh kim (nap tu hoa)
            is_cap = (max(w, h) / max(1, min(w, h)) < 1.7 and w * h > 0.006 * Wb * Hb
                      and cv2.countNonZero(metal) > 0.12 * w * h)
            if not is_cap:
                continue                                     # bong do, vet but... -> bo
            typ = "cap"
        items.append((b, typ))

    out = [{"roi": [int(v / sc) for v in b], "type": t} for b, t in items]
    for it in out:
        if it["type"] == "ic":
            add_notch_roi(it)
    return out


def add_notch_roi(it):
    """Chi can xet phan ban nguyet (khe) cua IC de biet chieu:
    IC 8 chan (dung) khe o phia tren; IC 16 chan (ngang) khe o dau trai. Toa do khe tinh theo ty le cua khung IC nen phu thuoc khung IC phai on dinh."""
    x, y, w, h = it["roi"]
    if h > 1.2 * w:                                   # IC 8 chan
        nw, nh = 0.32 * w, 0.14 * h
        it["notch_roi"] = [int(x + w / 2 - nw / 2), int(y + 0.18 * h), int(nw), int(nh)]
        it["notch_side"] = "top"                      # huong ma khe phai nam khi lap dung
    elif w > 1.5 * h:                                 # IC 16 chan (nam ngang): khe o dau TRAI
        nw, nh = 0.15 * w, 0.28 * h
        it["notch_roi"] = [int(x + 0.02 * w), int(y + 0.35 * h), int(nw), int(nh)]
        it["notch_side"] = "left"


def merge_overlaps(boxes, pad=0):
    boxes = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if (a[0] - pad < b[0] + b[2] and b[0] - pad < a[0] + a[2] and
                        a[1] - pad < b[1] + b[3] and b[1] - pad < a[1] + a[3]):
                    x1, y1 = min(a[0], b[0]), min(a[1], b[1])
                    x2 = max(a[0] + a[2], b[0] + b[2])
                    y2 = max(a[1] + a[3], b[1] + b[3])
                    boxes[i] = [x1, y1, x2 - x1, y2 - y1]
                    boxes.pop(j)
                    changed = True
                    break
            if changed:
                break
    return boxes


# ---------- 3. Doan loai so bo (chi de gan nhan tam, ban se sua lai) ----------
def guess_type(w, h, W, H, dark_obj=False):
    area = w * h
    ratio = max(w, h) / max(1, min(w, h))
    if dark_obj:
        if area > 0.03 * W * H and ratio < 2.0:
            return "led7"
        if area > 0.009 * W * H:
            return "ic"
        return "button"
    if ratio > 2.2 and area < 0.05 * W * H:
        return "resistor"
    return "other"          # tu hoa...: ban tu gan nhan lai


# ---------- 4. Ve va xuat ket qua ----------
COLORS = {"resistor": (0, 165, 255), "ic": (255, 0, 255), "led7": (0, 0, 255),
          "terminal": (0, 255, 0), "trimpot": (255, 0, 0), "button": (0, 255, 255), "cap": (255, 255, 0), "other": (0, 255, 255)}


def draw(img, items):
    vis = img.copy()
    for i, it in enumerate(items, 1):
        x, y, w, h = it["roi"]
        col = COLORS.get(it["type"], (255, 255, 255))
        cv2.rectangle(vis, (x, y), (x + w, y + h), col, 4)
        cv2.putText(vis, f'{i}:{it["type"]}', (x, max(30, y - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.2, col, 3)
        if "notch_roi" in it:                          # ve khung khe (ban nguyet) cua IC
            nx, ny, nw, nh = it["notch_roi"]
            cv2.rectangle(vis, (nx, ny), (nx + nw, ny + nh), (0, 255, 0), 3)
    return vis


# ---------- 5. Che do thu cong ----------
def manual(img):
    items = []
    scale = 900 / img.shape[0]
    small = cv2.resize(img, None, fx=scale, fy=scale)
    while True:
        r = cv2.selectROI("Ve ROI (ENTER=xac nhan, ESC=ket thuc)", small, False)
        if r[2] == 0 or r[3] == 0:
            break
        name = input("Ten linh kien (vd R1, U1, DS1): ").strip() or f"C{len(items)+1}"
        typ = input("Loai (resistor/ic/led7/button/cap/trimpot/terminal): ").strip() or "other"
        x, y, w, h = [int(v / scale) for v in r]
        items.append({"name": name, "type": typ, "roi": [x, y, w, h]})
        cv2.rectangle(small, (r[0], r[1]), (r[0] + r[2], r[1] + r[3]), (0, 255, 0), 2)
    cv2.destroyAllWindows()
    return items


if __name__ == "__main__":
    path = sys.argv[1]
    img = cv2.imread(path)
    if img is None:
        sys.exit(f"Khong doc duoc anh: {path} (kiem tra ten file va thu muc hien tai)")
    if "--manual" in sys.argv:
        items = manual(img)
    else:
        box, cnt = find_board(img)
        items = find_candidates(img, box, cnt)
        items.sort(key=lambda d: (d["roi"][1] // 150, d["roi"][0]))   # tren->duoi, trai->phai
        for i, it in enumerate(items, 1):
            it["name"] = f"C{i}"
    json.dump(items, open("rois.json", "w"), indent=2)
    cv2.imwrite("preview.png", draw(img, items))
    print(f"Tim thay {len(items)} vung -> rois.json, preview.png")
