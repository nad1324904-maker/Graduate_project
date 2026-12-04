"""
history_store.py — LỊCH SỬ PCB: mỗi PCB đã kiểm tra là 1 dòng, lưu CSV theo ngày.
-------------------------------------------------------------------------------
    data/history/2026-12-03.csv          lịch sử ngày 03/12/2026 (mở thẳng bằng Excel: UTF-8 có BOM)
    data/history/images/2026-12-03/0001.jpg            ảnh NGOẠI QUAN của PCB #0001 ngày đó (cột image)
    data/history/images/2026-12-03/0001_chucnang.jpg   ảnh CHỨC NĂNG của PCB đó (cột image_func; Pi gửi gì lưu nấy)

Một dòng được TẠO khi Raspberry Pi trả kết quả kiểm tra (PASS / FAIL1 / FAIL2), rồi được CẬP NHẬT cột robot khi
robot xếp xong (hoặc lỗi). Mã PCB đánh số lại từ #0001 mỗi ngày.

Module không phụ thuộc GUI/backend; GUI đăng ký add_listener() để vẽ lại khi có thay đổi.
"""

import csv
import os
import re
from datetime import datetime

from core.paths import DATA_DIR

DEFAULT_HISTORY_DIR = os.path.join(DATA_DIR, "history")

# Cột của file CSV (giữ nguyên thứ tự để file cũ vẫn đọc được; thêm cột mới thì thêm vào CUỐI)
FIELDS = ("id", "date", "time", "source", "pi_result", "result", "visual", "function",
          "pi_ms", "total_ms", "cycle_s", "robot", "image", "note", "image_func")
IMAGE_KINDS = (("image", "ngoại quan", ""), ("image_func", "chức năng", "_chucnang"))   # (cột, tên, đuôi tên file)

RESULT_OF = {"PASS": "ĐẠT", "FAIL1": "LỖI 1", "FAIL2": "LỖI 2"}
# Ngoại quan / chức năng suy ra từ kết quả Pi: FAIL1 = lỗi ngoại quan (không test chức năng nữa),
# FAIL2 = ngoại quan đạt nhưng lỗi chức năng
VISUAL_OF = {"PASS": "ĐẠT", "FAIL1": "LỖI", "FAIL2": "ĐẠT"}
FUNCTION_OF = {"PASS": "ĐẠT", "FAIL1": "—", "FAIL2": "LỖI"}

_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class HistoryError(Exception):
    """Lỗi đọc / ghi lịch sử — GUI bắt và báo Log."""


def _today():
    return datetime.now().strftime("%Y-%m-%d")


class HistoryStore:
    def __init__(self, folder=DEFAULT_HISTORY_DIR):
        self.folder = folder
        self.day = _today()
        self.load_error = None                     # file hôm nay đọc lỗi: GUI báo Log; lần ghi đầu đổi tên file hỏng
        self.rows = self._read_today()             # lịch sử NGÀY HÔM NAY (list dict, cũ → mới)
        self._listeners = []

    def _read_today(self):
        try:
            return self._read_day(self.day)
        except HistoryError as e:
            path = self.day_file(self.day)
            bad = path + f".hong-{datetime.now():%H%M%S}"
            try:
                os.replace(path, bad)              # giữ lại file hỏng để xem, không ghi đè mất dữ liệu
                self.load_error = f"{e} — đã đổi tên thành {os.path.basename(bad)}, bắt đầu file mới."
            except OSError:
                self.load_error = str(e)
            return []

    # ---------------- đường dẫn ----------------
    def day_file(self, day):
        return os.path.join(self.folder, f"{day}.csv")

    def image_path(self, row, col="image"):
        """Đường dẫn tuyệt đối của 1 ảnh của dòng ('' nếu không có). col: "image" (ngoại quan) / "image_func"."""
        return os.path.join(self.folder, row[col]) if row.get(col) else ""

    def image_paths(self, row):
        """Mọi ảnh của 1 dòng còn trên đĩa: [(tên, đường dẫn)], ngoại quan trước rồi chức năng."""
        out = []
        for col, name, _ in IMAGE_KINDS:
            p = self.image_path(row, col)
            if p and os.path.exists(p):
                out.append((name, p))
        return out

    def days(self):
        """Các ngày có lịch sử (mới nhất trước), luôn có hôm nay."""
        found = set()
        if os.path.isdir(self.folder):
            for name in os.listdir(self.folder):
                stem, ext = os.path.splitext(name)
                if ext.lower() == ".csv" and _DAY_RE.match(stem):
                    found.add(stem)
        found.add(_today())
        return sorted(found, reverse=True)

    # ---------------- đọc / ghi ----------------
    def _read_day(self, day):
        path = self.day_file(day)
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8-sig", newline="") as f:
                return [{k: (r.get(k) or "") for k in FIELDS} for r in csv.DictReader(f)]
        except (OSError, csv.Error, ValueError) as e:     # ValueError: sai mã hóa (lưu lại bằng Excel kiểu ANSI)
            raise HistoryError(f"Không đọc được {path}: {e}") from e

    def load_day(self, day):
        """Lịch sử 1 ngày bất kỳ (để xem lại); hôm nay thì trả bản đang giữ trong bộ nhớ."""
        self._roll_day()
        return list(self.rows) if day == self.day else self._read_day(day)

    def _write_all(self):
        os.makedirs(self.folder, exist_ok=True)
        path = self.day_file(self.day)
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(self.rows)
            os.replace(tmp, path)
        except OSError as e:
            raise HistoryError(f"Không ghi được {path}: {e} (file đang mở bằng Excel?)") from e

    def _roll_day(self):
        """Qua ngày mới (app chạy qua 0h): bắt đầu file mới, đánh số lại từ #0001."""
        if _today() != self.day:
            self.day = _today()
            self.rows = self._read_today()

    # ---------------- thêm / sửa ----------------
    def add(self, pi_result, *, source="MANUAL", pi_ms=None, total_ms=None, cycle_s=None, image=None,
            image_func=None, note=""):
        """Thêm 1 PCB vừa kiểm tra. pi_result: PASS / FAIL1 / FAIL2; image / image_func: bytes JPEG ảnh ngoại quan /
        chức năng (hoặc None). Trả về dòng vừa thêm (dict)."""
        if pi_result not in RESULT_OF:
            raise HistoryError(f"Kết quả Pi không hợp lệ: {pi_result!r}")
        self._roll_day()
        num = max((int(r["id"]) for r in self.rows if r["id"].isdigit()), default=0) + 1
        row = {k: "" for k in FIELDS}
        row.update(id=f"{num:04d}", date=self.day, time=datetime.now().strftime("%H:%M:%S"), source=source,
                   pi_result=pi_result, result=RESULT_OF[pi_result], visual=VISUAL_OF[pi_result],
                   function=FUNCTION_OF[pi_result], note=note)
        if pi_ms is not None:
            row["pi_ms"] = f"{pi_ms:.0f}"
        if total_ms is not None:
            row["total_ms"] = f"{total_ms:.0f}"
        if cycle_s is not None:
            row["cycle_s"] = f"{cycle_s:.1f}"
        self._save_image(row, "image", image)
        self._save_image(row, "image_func", image_func)
        self.rows.append(row)
        self._write_all()
        self._notify()
        return row

    def _save_image(self, row, col, image):
        """Ghi ảnh JPEG của dòng vào images/<ngày>/<mã><đuôi>.jpg và điền cột col; lỗi thì ghi vào cột note."""
        if not image:
            return
        suffix = next(s for c, _, s in IMAGE_KINDS if c == col)
        rel = os.path.join("images", row["date"], f"{row['id']}{suffix}.jpg")
        try:
            os.makedirs(os.path.dirname(os.path.join(self.folder, rel)), exist_ok=True)
            with open(os.path.join(self.folder, rel), "wb") as f:
                f.write(image)
            row[col] = rel.replace(os.sep, "/")
        except OSError as e:
            row["note"] = (row["note"] + " · " if row["note"] else "") + f"không lưu được ảnh: {e}"

    def set_image(self, pcb_id, col, image):
        """Thêm ảnh cho 1 dòng hôm nay đã có (vd ảnh chức năng của PCB đã kiểm ngoại quan). Trả dòng (None nếu không có)."""
        for r in self.rows:
            if r["id"] == pcb_id:
                self._save_image(r, col, image)
                self._write_all()
                self._notify()
                return r
        return None

    def update(self, pcb_id, **fields):
        """Sửa vài cột của 1 dòng hôm nay (vd robot="Khay Đạt"). Dòng đã sang ngày cũ thì bỏ qua."""
        bad = set(fields) - set(FIELDS)
        if bad:
            raise HistoryError(f"Cột không tồn tại: {', '.join(sorted(bad))}")
        for r in self.rows:
            if r["id"] == pcb_id:
                r.update({k: "" if v is None else str(v) for k, v in fields.items()})
                self._write_all()
                self._notify()
                return r
        return None

    # ---------------- thống kê / xuất ----------------
    def stats(self):
        """Thống kê hôm nay: tổng, số ĐẠT / LỖI 1 / LỖI 2, % đạt, giờ dòng đầu, chu kỳ & thời gian Pi trung bình."""
        self._roll_day()
        counts = {"ĐẠT": 0, "LỖI 1": 0, "LỖI 2": 0}
        for r in self.rows:
            if r["result"] in counts:
                counts[r["result"]] += 1
        total = sum(counts.values())

        def avg(key):
            vals = [float(r[key]) for r in self.rows if _is_num(r[key])]
            return sum(vals) / len(vals) if vals else None
        return {"total": total, "counts": counts, "pass_pct": 100.0 * counts["ĐẠT"] / total if total else None,
                "first_time": self.rows[0]["time"] if self.rows else None,
                "avg_cycle_s": avg("cycle_s"), "avg_pi_ms": avg("total_ms")}

    @staticmethod
    def export(path, rows):
        """Ghi các dòng (vd đang lọc trên màn hình) ra 1 file CSV khác, mở được bằng Excel."""
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(rows)
        except OSError as e:
            raise HistoryError(f"Không ghi được {path}: {e}") from e

    # ---------------- listener ----------------
    def add_listener(self, fn):
        self._listeners.append(fn)

    def _notify(self):
        for fn in self._listeners:
            fn()


def _is_num(s):
    try:
        float(s)
        return True
    except (TypeError, ValueError):
        return False
