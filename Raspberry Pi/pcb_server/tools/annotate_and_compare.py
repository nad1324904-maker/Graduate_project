"""
Khoanh vung thu cong (ground truth) + doi chieu voi ket qua tu dong.

  1) Khoanh tay:     python annotate_and_compare.py annotate board.png
                     (them --start rois.json de nap san ket qua tu dong roi sua lai)
  2) Doi chieu:      python annotate_and_compare.py compare board.png
                     (mac dinh: truth.json  vs  rois.json; doi bang --truth / --auto / --iou)

Dieu khien cua so annotate:
  - Keo chuot trai         : ve khung moi, roi bam phim chon loai NGAY TREN CUA SO ANH:
                             0=resistor 1=ic 2=led7 3=button 4=cap 5=trimpot 6=terminal 7=other 8=notch(khe IC)
                             (x = huy khung dang ve). Ten tu dat: R1,R2.. U1.. DS1.. SW1.. C1.. RV1.. J1..
  - Click chuot phai       : xoa khung nam duoi con tro
  - Phim u                 : hoan tac khung cuoi
  - Phim s                 : luu truth.json
  - Phim q / ESC           : luu roi thoat
  - Phim + / -             : phong to / thu nho anh hien thi; f = vua khit man hinh
"""
import sys, json, argparse
import cv2
import numpy as np

TYPES = ["resistor", "ic", "led7", "button", "cap", "trimpot", "terminal", "other", "notch"]
COL = {"resistor": (0, 165, 255), "ic": (255, 0, 255), "led7": (0, 0, 255),
       "terminal": (0, 255, 0), "trimpot": (255, 0, 0), "button": (0, 255, 255),
       "cap": (255, 255, 0), "other": (200, 200, 200), "notch": (0, 255, 0)}


# ======================= ANNOTATE =======================
class Annotator:
    def __init__(self, img, items, out):
        self.img, self.items, self.out = img, items, out
        self.scale = self.fit_scale()
        self.drag = None          # (x0, y0, x1, y1) theo toa do hien thi
        self.pending = None       # khung vua ve, dang cho chon loai
        self.dirty = True

    def fit_scale(self):
        """Chon ty le sao cho ca anh nam tron trong man hinh (tru thanh tieu de + taskbar)."""
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()          # tranh Windows tu phong to (DPI)
            sw = ctypes.windll.user32.GetSystemMetrics(0)
            sh = ctypes.windll.user32.GetSystemMetrics(1)
        except Exception:
            sw, sh = 1366, 768                                 # an toan cho man hinh nho
        h, w = self.img.shape[:2]
        return min(1.0, (sh - 180) / h, (sw - 60) / w)

    def to_img(self, v):
        return int(v / self.scale)

    def render(self):
        view = cv2.resize(self.img, None, fx=self.scale, fy=self.scale)
        for it in self.items:
            x, y, w, h = [int(v * self.scale) for v in it["roi"]]
            c = COL.get(it["type"], (255, 255, 255))
            cv2.rectangle(view, (x, y), (x + w, y + h), c, 2)
            cv2.putText(view, f'{it["name"]}:{it["type"]}', (x, max(15, y - 5)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, c, 1, cv2.LINE_AA)
        if self.drag:
            x0, y0, x1, y1 = self.drag
            cv2.rectangle(view, (x0, y0), (x1, y1), (255, 255, 255), 1)
        if self.pending:
            x, y, w, h = [int(v * self.scale) for v in self.pending]
            cv2.rectangle(view, (x, y), (x + w, y + h), (0, 255, 255), 2)
            msg = "Chon loai: 0=resistor 1=ic 2=led7 3=button 4=cap 5=trimpot 6=terminal 7=other 8=khe-IC (x=huy)"
            cv2.rectangle(view, (0, 30), (view.shape[1], 58), (0, 0, 0), -1)
            cv2.putText(view, msg, (10, 50), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(view, f"{len(self.items)} khung | s=luu u=undo f=vua man hinh q=thoat | chuot phai=xoa",
                    (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
        return view

    def on_mouse(self, ev, x, y, flags, _):
        if ev == cv2.EVENT_LBUTTONDOWN:
            self.drag = (x, y, x, y)
        elif ev == cv2.EVENT_MOUSEMOVE and self.drag and flags & cv2.EVENT_FLAG_LBUTTON:
            self.drag = (self.drag[0], self.drag[1], x, y)
        elif ev == cv2.EVENT_LBUTTONUP and self.drag:
            x0, y0 = self.drag[:2]
            self.drag = None
            xa, xb, ya, yb = min(x0, x), max(x0, x), min(y0, y), max(y0, y)
            if xb - xa > 5 and yb - ya > 5:
                self.pending = [self.to_img(xa), self.to_img(ya),
                                self.to_img(xb - xa), self.to_img(yb - ya)]
        elif ev == cv2.EVENT_RBUTTONDOWN:
            ix, iy = self.to_img(x), self.to_img(y)
            hit = [i for i, it in enumerate(self.items)
                   if it["roi"][0] <= ix <= it["roi"][0] + it["roi"][2]
                   and it["roi"][1] <= iy <= it["roi"][1] + it["roi"][3]]
            if hit:      # xoa khung nho nhat dang chua con tro
                i = min(hit, key=lambda k: self.items[k]["roi"][2] * self.items[k]["roi"][3])
                print("Da xoa:", self.items.pop(i)["name"])

    PREFIX = {"resistor": "R", "ic": "U", "led7": "DS", "button": "SW", "cap": "C",
              "trimpot": "RV", "terminal": "J", "other": "X", "notch": "N"}

    def add_item(self, roi, typ):
        pre = self.PREFIX.get(typ, "X")
        n = sum(1 for it in self.items if it["type"] == typ) + 1
        names = {it["name"] for it in self.items}
        while f"{pre}{n}" in names:
            n += 1
        self.items.append({"name": f"{pre}{n}", "type": typ, "roi": roi})
        print(f"Them {pre}{n} ({typ})")

    def save(self):
        json.dump(self.items, open(self.out, "w"), indent=2, ensure_ascii=False)
        print(f"Da luu {len(self.items)} khung -> {self.out}")

    def run(self):
        win = "Annotate"
        cv2.namedWindow(win)
        cv2.moveWindow(win, 0, 0)                              # dat goc tren trai de khong bi taskbar che
        cv2.setMouseCallback(win, self.on_mouse)
        while True:
            cv2.imshow(win, self.render())
            k = cv2.waitKey(30) & 0xFF
            if self.pending and ord("0") <= k <= ord("8"):
                self.add_item(self.pending, TYPES[k - ord("0")])
                self.pending = None
            elif self.pending and k == ord("x"):
                self.pending = None
            elif k == ord("s"):
                self.save()
            elif k == ord("u") and self.items:
                print("Hoan tac:", self.items.pop()["name"])
            elif k == ord("f"):                                # vua khit man hinh
                self.scale = self.fit_scale()
            elif k in (ord("+"), ord("=")):
                self.scale = min(2.0, self.scale * 1.15)
            elif k == ord("-"):
                self.scale = max(0.1, self.scale / 1.15)
            elif k in (ord("q"), 27):
                break
        self.save()
        cv2.destroyAllWindows()


# ======================= COMPARE =======================
def iou(a, b):
    ax2, ay2, bx2, by2 = a[0] + a[2], a[1] + a[3], b[0] + b[2], b[1] + b[3]
    iw = max(0, min(ax2, bx2) - max(a[0], b[0]))
    ih = max(0, min(ay2, by2) - max(a[1], b[1]))
    inter = iw * ih
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union else 0.0


def match(truth, auto, thr):
    """Ghep tham lam theo IoU giam dan. Tra ve (cap ghep, truth thieu, auto thua)."""
    pairs = sorted(((iou(t["roi"], a["roi"]), i, j)
                    for i, t in enumerate(truth) for j, a in enumerate(auto)), reverse=True)
    used_t, used_a, matched = set(), set(), []
    for v, i, j in pairs:
        if v < thr:
            break
        if i in used_t or j in used_a:
            continue
        used_t.add(i), used_a.add(j)
        matched.append((i, j, v))
    missed = [i for i in range(len(truth)) if i not in used_t]
    extra = [j for j in range(len(auto)) if j not in used_a]
    return matched, missed, extra


def compare(img, truth, auto, thr, out_img="compare.png", out_json="compare_report.json"):
    matched, missed, extra = match(truth, auto, thr)
    type_ok = sum(truth[i]["type"] == auto[j]["type"] for i, j, _ in matched)
    ious = [v for *_, v in matched]

    P = len(matched) / len(auto) if auto else 0
    R = len(matched) / len(truth) if truth else 0
    print("=" * 52)
    print(f"Truth: {len(truth)} | Auto: {len(auto)} | Nguong IoU: {thr}")
    print(f"Khop dung vi tri : {len(matched)}")
    print(f"Bi bo sot (FN)   : {len(missed)}")
    print(f"Phat hien thua(FP): {len(extra)}")
    print(f"Precision {P:.2%} | Recall {R:.2%} | IoU trung binh {np.mean(ious) if ious else 0:.3f}")
    print(f"Dung loai        : {type_ok}/{len(matched)}")
    print("-" * 52)
    for i in missed:
        print(f"  THIEU  {truth[i]['name']:<6} ({truth[i]['type']})")
    for j in extra:
        print(f"  THUA   {auto[j]['name']:<6} ({auto[j]['type']})")
    for i, j, v in matched:
        if truth[i]["type"] != auto[j]["type"]:
            print(f"  SAI LOAI {truth[i]['name']:<6} that={truth[i]['type']} auto={auto[j]['type']}")
        if v < 0.7:
            print(f"  LECH KHUNG {truth[i]['name']:<6} IoU={v:.2f}")

    # thong ke theo loai
    print("-" * 52)
    print(f"{'Loai':<10}{'Truth':>6}{'Khop':>6}{'Thieu':>7}")
    for t in sorted({x['type'] for x in truth}):
        n = sum(x["type"] == t for x in truth)
        ok = sum(truth[i]["type"] == t for i, _, _ in matched)
        print(f"{t:<10}{n:>6}{ok:>6}{n - ok:>7}")

    # ve anh: xanh la = truth, do = auto, vang = thieu, tim = thua
    vis = img.copy()
    thick = max(2, img.shape[1] // 500)
    fs = img.shape[1] / 1800

    def box(r, c, label, up=True):
        x, y, w, h = r
        cv2.rectangle(vis, (x, y), (x + w, y + h), c, thick)
        cv2.putText(vis, label, (x, y - 8 if up else y + h + int(30 * fs)),
                    cv2.FONT_HERSHEY_SIMPLEX, fs, c, max(1, thick - 1), cv2.LINE_AA)

    for i, j, v in matched:
        box(truth[i]["roi"], (0, 200, 0), truth[i]["name"])
        box(auto[j]["roi"], (0, 0, 255), f"{v:.2f}", up=False)
    for i in missed:
        box(truth[i]["roi"], (0, 255, 255), "THIEU " + truth[i]["name"])
    for j in extra:
        box(auto[j]["roi"], (255, 0, 255), "THUA " + auto[j]["name"], up=False)
    cv2.imwrite(out_img, vis)

    json.dump({"iou_threshold": thr, "precision": P, "recall": R,
               "mean_iou": float(np.mean(ious)) if ious else 0,
               "matched": [{"truth": truth[i]["name"], "auto": auto[j]["name"], "iou": round(v, 3),
                            "type_ok": truth[i]["type"] == auto[j]["type"]} for i, j, v in matched],
               "missed": [truth[i]["name"] for i in missed],
               "extra": [auto[j]["name"] for j in extra]},
              open(out_json, "w"), indent=2, ensure_ascii=False)
    print(f"\nXanh la=truth, Do=auto, Vang=thieu, Tim=thua -> {out_img}, {out_json}")


# ======================= MAIN =======================
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["annotate", "compare"])
    ap.add_argument("image")
    ap.add_argument("--truth", default="ffi/legacy/configs/truth.json")
    ap.add_argument("--auto", default="ffi/legacy/configs/rois.json")
    ap.add_argument("--start", help="nap san file json de sua tiep (vd rois.json)")
    ap.add_argument("--iou", type=float, default=0.5)
    a = ap.parse_args()

    img = cv2.imread(a.image)
    if img is None:
        sys.exit(f"Khong doc duoc anh: {a.image}")

    if a.mode == "annotate":
        import os
        src = a.start or (a.truth if os.path.exists(a.truth) else None)
        items = json.load(open(src)) if src else []
        Annotator(img, items, a.truth).run()
    else:
        truth = [t for t in json.load(open(a.truth)) if t["type"] != "notch"]   # khe IC khong tinh vao doi chieu
        compare(img, truth, json.load(open(a.auto)), a.iou)
