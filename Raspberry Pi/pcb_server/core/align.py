"""
Buoc 1: Can chinh anh moi ve khung cua anh chuan (golden board) de dung lai rois.json.

  python align.py board.jpg new.jpg                       -> aligned.png + align_check.png
  python align.py board.jpg new.jpg --rois rois.json      -> ve them cac ROI len anh da can chinh
  python align.py board.jpg new.jpg --out ket_qua.png

Dung trong code cua ban:
  from core.align import align_to_reference
  aligned, H, info = align_to_reference(ref_img, new_img)
  if info["ok"]: ...   # aligned co cung kich thuoc & toa do voi ref_img -> dung ROI truc tiep
"""
import sys, json, argparse
from contextlib import contextmanager
import cv2
import numpy as np

if __package__ in (None, ""):          # chay truc tiep: python core/<file>.py
    from pathlib import Path as _Path
    sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))
from core.locate_components import find_board, find_board_dark_tray   # dung lai ham tach board da co

# P2 (23/11/2026): cach tach bo chon theo config ("board_segmentation").
# Mac dinh "color" = find_board nhu cu, profile cu khong doi hanh vi.
BOARD_FINDERS = {"color": find_board, "dark_tray": find_board_dark_tray}
_board_finder = find_board


@contextmanager
def board_segmentation(mode):
    """Tam thoi doi cach tach bo cho moi ham trong module nay (board_mask, board_quad)."""
    global _board_finder
    previous = _board_finder
    _board_finder = BOARD_FINDERS[mode or "color"]
    try:
        yield
    finally:
        _board_finder = previous


# ---------------------------------------------------------------- tien xu ly
def board_mask(img, dilate=25):
    """Mat na vung board (bao loi cua mau phip) de KHONG lay dac trung tu nen vai den
    (nen vai co hoa van lap lai -> rat de khop nham)."""
    try:
        _, cnt = _board_finder(img)
        m = np.zeros(img.shape[:2], np.uint8)
        cv2.drawContours(m, [cnt], -1, 255, -1)
        return cv2.dilate(m, np.ones((dilate, dilate), np.uint8))
    except Exception:
        return None


def prep_gray(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)


def detect(img, work_w, use_mask=True, exclude_regions=None):
    sc = work_w / img.shape[1]
    small = cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    mask = board_mask(small, dilate=15) if use_mask else None
    if exclude_regions:
        if mask is None:
            mask = np.full(small.shape[:2], 255, np.uint8)
        for polygon in exclude_regions:
            cv2.fillPoly(mask, [np.rint(np.asarray(polygon) * sc).astype(np.int32)], 0)
    if hasattr(cv2, "SIFT_create"):
        det = cv2.SIFT_create(nfeatures=5000)
        norm = cv2.NORM_L2
    else:                                                    # du phong
        det = cv2.ORB_create(nfeatures=5000)
        norm = cv2.NORM_HAMMING
    kp, des = det.detectAndCompute(prep_gray(small), mask)
    return kp, des, sc, norm


# ---------------------------------------------------------------- can chinh
def _align_features_only(ref, img, work_w=1000, ratio=0.75, min_inliers=20,
                         exclude_ref_regions=None):
    """Cach cu: chi dung SIFT truc tiep. Tra ve (anh_da_can_chinh, H, info)."""
    kr, dr, sr, norm = detect(ref, work_w, exclude_regions=exclude_ref_regions)
    kn, dn, sn, _ = detect(img, work_w)
    info = {"ok": False, "keypoints_ref": len(kr), "keypoints_new": len(kn)}
    if dr is None or dn is None or len(kr) < 10 or len(kn) < 10:
        info["reason"] = "it dac trung (anh mo/toi/khong thay board?)"
        return None, None, info

    bf = cv2.BFMatcher(norm)
    good = []
    for pair in bf.knnMatch(dn, dr, k=2):                    # moi (anh moi) -> anh chuan
        if len(pair) == 2 and pair[0].distance < ratio * pair[1].distance:
            good.append(pair[0])
    info["matches"] = len(good)
    if len(good) < min_inliers:
        info["reason"] = f"it cap khop tot ({len(good)})"
        return None, None, info

    src = np.float32([kn[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kr[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    method = getattr(cv2, "USAC_MAGSAC", cv2.RANSAC)
    Hw, inl = cv2.findHomography(src, dst, method, 4.0)
    if Hw is None:
        info["reason"] = "khong tinh duoc homography"
        return None, None, info
    n_in = int(inl.sum())
    info["inliers"] = n_in
    info["inlier_ratio"] = round(n_in / len(good), 3)
    selected = dst.reshape(-1, 2)[inl.ravel() > 0] / sr
    info["inlier_span"] = [round(float(v), 3) for v in
                           np.ptp(selected, axis=0) / np.array([ref.shape[1], ref.shape[0]])]

    # doi ve toa do anh goc (ca hai anh deu da thu nho khi tim dac trung)
    S_n = np.diag([sn, sn, 1.0])
    S_r_inv = np.diag([1 / sr, 1 / sr, 1.0])
    H = S_r_inv @ Hw @ S_n

    # kiem tra hop ly: khong bi lat guong / meo qua muc
    h, w = img.shape[:2]
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    quad = cv2.perspectiveTransform(corners, H).reshape(-1, 2)
    area = cv2.contourArea(quad.astype(np.float32))
    info["scale"] = round(float(np.sqrt(abs(np.linalg.det(H[:2, :2])))), 3)
    if n_in < min_inliers or not cv2.isContourConvex(quad.astype(np.float32)) or area < 1e4:
        info["reason"] = "homography khong dang tin"
        return None, H, info

    aligned = cv2.warpPerspective(img, H, (ref.shape[1], ref.shape[0]),
                                  flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    info["score"] = alignment_score(ref, aligned)
    info["ok"] = info["score"] > 0.4
    if not info["ok"]:
        info["reason"] = f"can chinh kem (score={info['score']})"
    return aligned, H, info


def alignment_score(ref, aligned, sigma=2, norm_w=700):
    """Do khop giua anh chuan va anh da can chinh: tuong quan chuan hoa cua do lon gradient,
    chi trong vung board, tinh o be rong co dinh 700px nen khong phu thuoc do phan giai.
    ~1.0 = rat khop (anh mo phong). Anh that khac anh chuan ve anh sang/chi tiet nen toi da thuong ~0.6-0.8."""
    sc = norm_w / ref.shape[1]
    ref = cv2.resize(ref, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    aligned = cv2.resize(aligned, (ref.shape[1], ref.shape[0]), interpolation=cv2.INTER_AREA)
    m = board_mask(ref, dilate=1)
    def grad(x):
        g = cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), sigma)
        return np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    a, b = grad(ref), grad(aligned)
    sel = (m > 0) if m is not None else np.ones(a.shape, bool)
    a, b = a[sel], b[sel]
    a, b = a - a.mean(), b - b.mean()
    d = np.linalg.norm(a) * np.linalg.norm(b)
    return round(float((a * b).sum() / d), 3) if d else 0.0


# ---------------------------------------------------------------- can tho theo 4 goc board
def board_quad(img, work_w=1000):
    """4 goc cua board (thu tu: tren-trai, tren-phai, duoi-phai, duoi-trai) theo toa do anh goc."""
    sc = work_w / img.shape[1]
    small = cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
    _, cnt = _board_finder(small)
    box = cv2.boxPoints(cv2.minAreaRect(cnt)).astype(np.float32)
    c = box.mean(0)
    box = box[np.argsort(np.arctan2(box[:, 1] - c[1], box[:, 0] - c[0]))]   # xep theo goc
    start = int(np.argmin(box.sum(1)))                                       # bat dau tu goc tren-trai
    box = np.roll(box, -start, axis=0)
    return box / sc


def coarse_candidates(ref, img):
    """4 phep bien doi tho (4 huong xoay 0/90/180/270) dua tren 4 goc board."""
    qr, qn = board_quad(ref), board_quad(img)
    cands = []
    for k in range(4):
        H = cv2.getPerspectiveTransform(np.roll(qn, -k, axis=0).astype(np.float32), qr.astype(np.float32))
        cands.append(H)
    return cands


def warp_small(img, H, size, work_w=700):
    """Warp ve khung anh chuan roi thu nho (de cham diem nhanh)."""
    sc = work_w / size[0]
    S = np.diag([sc, sc, 1.0])
    return cv2.warpPerspective(img, S @ H, (int(size[0] * sc), int(size[1] * sc)))


def refine_with_features(ref, img, H0, ratio=0.8):
    """Sau khi da can tho, tim them diem dac trung giua anh chuan va anh da can tho
    (cung ty le/huong nen khop duoc nhieu hon) de tinh chinh phan lech con lai."""
    h, w = ref.shape[:2]
    coarse = cv2.warpPerspective(img, H0, (w, h))
    kr, dr, sr, norm = detect(ref, 1400)
    kc, dc, sc_, _ = detect(coarse, 1400)
    if dr is None or dc is None or len(kr) < 10 or len(kc) < 10:
        return None
    good = [p[0] for p in cv2.BFMatcher(norm).knnMatch(dc, dr, k=2)
            if len(p) == 2 and p[0].distance < ratio * p[1].distance]
    if len(good) < 12:
        return None
    src = np.float32([kc[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
    dst = np.float32([kr[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
    Hr, inl = cv2.findHomography(src, dst, getattr(cv2, "USAC_MAGSAC", cv2.RANSAC), 3.0)
    if Hr is None or inl is None or int(inl.sum()) < 12:
        return None
    S_c = np.diag([sc_, sc_, 1.0])
    S_r_inv = np.diag([1 / sr, 1 / sr, 1.0])
    return S_r_inv @ Hr @ S_c @ H0, int(inl.sum())



def refine_ecc(ref, img, H0, work_w=500, iters=40):
    """Tinh chinh dong thoi tren toan anh bang ECC (tuong quan chuan hoa, chiu duoc lech sang).
    Khoi dau tu phep can tho H0. Tra ve (H_moi, ecc_correlation) hoac None."""
    h, w = ref.shape[:2]
    sc = work_w / w
    S = np.diag([sc, sc, 1.0])
    size = (int(w * sc), int(h * sc))
    coarse = cv2.warpPerspective(img, S @ H0, size)
    ref_s = cv2.resize(ref, size, interpolation=cv2.INTER_AREA)
    prep = lambda x: cv2.GaussianBlur(cv2.cvtColor(x, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 2.0)
    mask = board_mask(ref_s, dilate=1)
    if mask is not None:
        mask = cv2.erode(mask, np.ones((9, 9), np.uint8))
    warp = np.eye(3, dtype=np.float32)
    try:
        cc, warp = cv2.findTransformECC(prep(ref_s), prep(coarse), warp, cv2.MOTION_HOMOGRAPHY,
                                        (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, iters, 1e-6),
                                        mask, 5)
    except cv2.error:
        return None
    # coarse(x) = img(S H0)^-1 ... : aligned(x) = coarse(warp x)  =>  tong: inv(warp) @ (S H0)
    Hs = np.linalg.inv(warp) @ (S @ H0)
    H = np.linalg.inv(S) @ Hs
    return H, float(cc)


def refine_with_rois(ref, img, H0, components):
    """Tinh chinh tu linh kien khong kiem tra chieu; loai khop sai bang RANSAC.

    Chi dung cac diem trai rong tren board. IC/LED bi xoay khong duoc lam moc,
    linh kien thieu khong du diem NCC nen khong anh huong den phep can chinh.
    """
    h, w = ref.shape[:2]
    coarse = cv2.warpPerspective(img, H0, (w, h))
    gray = lambda a: cv2.GaussianBlur(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), (0, 0), 1.2).astype(np.float32)
    rg, ng = gray(ref), gray(coarse)
    src, dst, names = [], [], []
    for c in components:
        if c.get("type") not in ("resistor", "button", "cap", "trimpot", "terminal"):
            continue
        x, y, bw, bh = c["roi"]
        if x < 0 or y < 0 or bw < 4 or bh < 4 or x + bw > w or y + bh > h:
            continue
        template = rg[y:y + bh, x:x + bw]
        if template.std() < 1:
            continue
        pad = max(12, int(.35 * max(bw, bh)))
        xa, ya, xb, yb = max(0, x - pad), max(0, y - pad), min(w, x + bw + pad), min(h, y + bh + pad)
        response = cv2.matchTemplate(ng[ya:yb, xa:xb], template, cv2.TM_CCOEFF_NORMED)
        _, score, _, loc = cv2.minMaxLoc(response)
        if not np.isfinite(score) or score < .35:
            continue
        # Dinh o bien cua cua so khong phai mot dinh vi cuc bo da xac nhan.
        if loc[0] in (0, response.shape[1] - 1) or loc[1] in (0, response.shape[0] - 1):
            continue
        dst.append([x + bw / 2, y + bh / 2])
        src.append([xa + loc[0] + bw / 2, ya + loc[1] + bh / 2])
        names.append(c["name"])
    if len(src) < 6:
        return None
    src, dst = np.float32(src), np.float32(dst)
    correction, mask = cv2.findHomography(src, dst, cv2.RANSAC, 18)
    if correction is None or mask is None or int(mask.sum()) < 6:
        return None
    selected = mask.ravel() > 0
    anchors = dst[selected]
    if np.ptp(anchors[:, 0]) < .25 * w or np.ptp(anchors[:, 1]) < .25 * h:
        return None
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    quad = cv2.perspectiveTransform(corners.reshape(-1, 1, 2), correction).reshape(-1, 2)
    area_ratio = cv2.contourArea(quad) / (w * h)
    if (not np.isfinite(quad).all() or not cv2.isContourConvex(quad)
            or not .7 < area_ratio < 1.4 or np.max(np.linalg.norm(quad - corners, axis=1)) > .2 * max(w, h)):
        return None
    return correction @ H0, {"roi_matches": len(src), "roi_inliers": int(mask.sum()),
                              "roi_anchors": [n for n, keep in zip(names, selected) if keep]}


def align_to_reference(ref, img, work_w=1000, ratio=0.75, min_inliers=20, ok_thr=0.4, components=None):
    """Can chinh, moi tang chi duoc giu neu lam diem khop TANG:
       (1) can tho theo 4 goc board (thu ca 4 huong xoay, chon huong khop nhat)
       (2) tinh chinh bang diem dac trung SIFT
       (3) tinh chinh toan anh bang ECC
       (4) neu co components: moc ROI cua linh kien tinh, loai khop sai bang RANSAC
    Du phong neu (1) that bai: SIFT truc tiep (cach cu)."""
    info = {"ok": False}
    h, w = ref.shape[:2]

    def score_of(H):
        # Cham cung anh warp/do phan giai voi ket qua cuoi; tranh chon phep bien doi
        # tot tren anh thu nho nhung lam lech ROI tren anh goc.
        warped = cv2.warpPerspective(img, H, (w, h), flags=cv2.INTER_LINEAR)
        return alignment_score(ref, warped)

    best = None
    try:
        cands = coarse_candidates(ref, img)
        sc0, k0, H0 = max(((score_of(H), k, H) for k, H in enumerate(cands)), key=lambda t: t[0])
        info.update({"method": "board_quad", "rotation_deg": 90 * k0, "coarse_score": sc0})
        best = (sc0, H0)

        r = refine_with_features(ref, img, H0)
        if r is not None:
            s1 = score_of(r[0])
            info["feature_inliers"] = r[1]
            if s1 > best[0]:
                best = (s1, r[0]); info["method"] = "board_quad+features"

        r = refine_ecc(ref, img, best[1])
        if r is not None:
            s2 = score_of(r[0])
            info["ecc_corr"] = round(r[1], 3)
            if s2 > best[0]:
                best = (s2, r[0]); info["method"] += "+ecc"
    except Exception as e:
        info["coarse_error"] = str(e)

    if best is None or best[0] < 0.35:                   # du phong: SIFT truc tiep (cach cu)
        old = _align_features_only(ref, img, work_w, ratio, min_inliers)
        # Chi ghi chan doan (P1, 13/11/2026): vi sao thu SIFT truc tiep. Khong doi lua chon.
        old[2]["fallback_from"] = {"coarse_method": info.get("method"),
                                   "coarse_score": None if best is None else best[0],
                                   "coarse_error": info.get("coarse_error"),
                                   "min_coarse_score": 0.35}
        info["fallback_attempt"] = {"ok": old[0] is not None, "score": old[2].get("score"),
                                    "reason": old[2].get("reason")}
        if old[0] is not None and (best is None or old[2].get("score", 0) > best[0]):
            old[2]["method"] = "features_only"
            old[2]["ok"] = old[2].get("score", 0) > ok_thr
            return old
        if best is None:
            return old

    if components:
        r = refine_with_rois(ref, img, best[1], components)
        if r is not None:
            s3 = score_of(r[0])
            info["roi_candidate_score"] = s3
            if s3 > best[0]:
                best = (s3, r[0])
                info.update(r[1])
                info["method"] += "+rois"
    H = best[1]
    aligned = cv2.warpPerspective(img, H, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    info["score"] = alignment_score(ref, aligned)
    info["ok"] = info["score"] > ok_thr
    if not info["ok"]:
        info["reason"] = f"can chinh kem (score={info['score']})"
    return aligned, H, info


# ---------------------------------------------------------------- du phong qua anh golden cung dieu kien chup
def align_with_golden(ref, img, golden, golden_H, golden_info, components=None):
    """Can truc tiep; neu that bai, khop linh kien tinh voi golden roi ghep hai homography.

    golden_H doi toa do golden -> ref. Chi chap nhan khi ca hai chang dat,
    diem khop trai rong va anh ghep cuoi khop ref tot hon can truc tiep.
    """
    direct = align_to_reference(ref, img, components=components)
    if direct[2].get("ok") or golden_H is None or not golden_info.get("ok"):
        return direct
    exclusions = []
    inverse = np.linalg.inv(golden_H)
    for c in components or []:
        if c.get("type") not in ("ic", "led7"):
            continue
        x, y, w, h = c["roi"]
        # Mo rong de bo ca socket/mép linh kien co parallax sau can chinh.
        px, py = .2 * w, .2 * h
        box = np.float32([[x-px, y-py], [x+w+px, y-py],
                          [x+w+px, y+h+py], [x-px, y+h+py]])
        exclusions.append(cv2.perspectiveTransform(box[None], inverse)[0])
    _, step_H, step_info = _align_features_only(
        golden, img, exclude_ref_regions=exclusions)
    info = dict(direct[2])
    info["golden_bridge_attempt"] = step_info
    if (step_H is None or not step_info.get("ok")
            or step_info.get("inlier_ratio", 0) < .4
            or min(step_info.get("inlier_span", [0, 0])) < .25):
        return direct[0], direct[1], info
    H = golden_H @ step_H
    aligned = cv2.warpPerspective(img, H, (ref.shape[1], ref.shape[0]))
    score = alignment_score(ref, aligned)
    info["golden_bridge_score"] = score
    if score <= .4 or score <= direct[2].get("score", 0):
        return direct[0], direct[1], info
    info.update({"ok": True, "method": "golden_bridge+static_features",
                 "direct_score": direct[2].get("score"), "score": score})
    info.pop("reason", None)
    return aligned, H, info


# ---------------------------------------------------------------- hien thi
def draw_check(ref, aligned, rois=None):
    """Ben trai: anh chuan (do) chong anh da can chinh (xanh) - trung nhau se ra mau xam/trang.
       Ben phai: anh da can chinh + cac ROI."""
    r = cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY)
    a = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
    overlay = cv2.merge([a, a, r])                          # B,G = aligned ; R = ref
    right = aligned.copy()
    th = max(2, ref.shape[1] // 600)
    for it in rois or []:
        x, y, w, h = it["roi"]
        cv2.rectangle(right, (x, y), (x + w, y + h), (0, 255, 0), th)
        cv2.putText(right, it.get("name", ""), (x, max(20, y - 6)), cv2.FONT_HERSHEY_SIMPLEX,
                    ref.shape[1] / 1800, (0, 255, 0), max(1, th - 1), cv2.LINE_AA)
        if "notch_roi" in it:
            nx, ny, nw, nh = it["notch_roi"]
            cv2.rectangle(right, (nx, ny), (nx + nw, ny + nh), (255, 255, 0), th)
    return np.hstack([overlay, right])


# ---------------------------------------------------------------- main
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ref", help="anh chuan (golden board)")
    ap.add_argument("img", help="anh moi can chinh")
    ap.add_argument("--rois", help="rois.json de ve len anh ket qua")
    ap.add_argument("--out", default="aligned.png")
    a = ap.parse_args()

    ref, img = cv2.imread(a.ref), cv2.imread(a.img)
    if ref is None or img is None:
        sys.exit("Khong doc duoc anh (kiem tra ten file / thu muc).")

    rois = json.load(open(a.rois)) if a.rois else None
    if isinstance(rois, dict):
        rois = rois["components"]
    if rois:
        rois = [r for r in rois if r.get("type") != "notch"]
    aligned, H, info = align_to_reference(ref, img, components=rois)
    print(json.dumps(info, indent=2, ensure_ascii=False))
    if aligned is None:
        sys.exit("CAN CHINH THAT BAI: " + info.get("reason", ""))

    cv2.imwrite(a.out, aligned)
    cv2.imwrite("align_check.png", draw_check(ref, aligned, rois))
    np.save("H.npy", H)
    print(("OK" if info["ok"] else "CANH BAO") + f" -> {a.out}, align_check.png, H.npy")
