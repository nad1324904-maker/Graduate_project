"""
plc_tool.py — Tool THỬ PLC (Mitsubishi FX0N) cho người viết chương trình ladder: xem đèn ngõ vào / ngõ ra / bit trạng
thái và bấm lệnh giống như PC (app master) sẽ ra lệnh, qua cáp RS422 vào cổng lập trình.

    Chạy: bấm đúp chay_tool.bat   (hoặc: py -m pip install customtkinter pyserial  rồi  py plc_tool.py)

Địa chỉ X / Y / M của từng tín hiệu do người làm PLC tự chọn: bấm "Sửa địa chỉ", điền, bấm "Lưu" -> ghi vào
plc_io.json cùng thư mục (gửi lại file này cho nhóm phần mềm). Xem HUONG_DAN.md.
"""

import json
import os
import queue
import threading
import time
from datetime import datetime

import customtkinter as ctk
import serial.tools.list_ports

from fx_link import FxError, FxLink, device_name, parse_device

HERE = os.path.dirname(os.path.abspath(__file__))
IO_FILE = os.path.join(HERE, "plc_io.json")

# Danh sách tín hiệu hệ thống cần (khóa cố định — địa chỉ do người làm PLC điền).
#   kind: "in"  = ngõ vào X (PLC đọc)          "out" = ngõ ra Y (PLC điều khiển)
#         "hold"= lệnh PC giữ ON/OFF (bit M)   "pulse" = lệnh PC bật ON ~0.3 s rồi tắt (ladder bắt cạnh lên)
#         "stat"= trạng thái PLC báo cho PC (bit M, ladder ghi, PC chỉ đọc)
SIGNALS = [
    ("in", "cb1", "CB1 · PCB tì sát thanh chặn (trạm kiểm tra)"),
    ("in", "cb2", "CB2 · PCB tới vị trí robot gắp"),
    ("in", "estop", "Nút E-Stop (tiếp điểm NC: sáng = bình thường)"),
    ("in", "btn_start", "Nút START trên tủ"),
    ("in", "btn_stop", "Nút STOP trên tủ"),
    ("in", "btn_reset", "Nút RESET trên tủ"),
    ("out", "stepper", "Động cơ bước cấp PCB"),
    ("out", "belt", "Động cơ băng tải"),
    ("out", "valve1", "Van xi lanh 1 (thanh chặn)"),
    ("out", "valve2", "Van xi lanh 2 (2 đầu kim cấp nguồn PCB)"),
    ("out", "lamp_green", "Đèn xanh"),
    ("out", "lamp_amber", "Đèn vàng"),
    ("out", "lamp_red", "Đèn đỏ"),
    ("out", "buzzer", "Còi"),
    ("hold", "cmd_belt", "Băng tải chạy (PLC tự dừng khi CB1 / CB2 tác động)"),
    ("pulse", "cmd_feed", "Cấp 1 PCB (động cơ bước quay đúng 1 vòng)"),
    ("hold", "cmd_cyl1", "Hạ xi lanh 1 (thanh chặn)"),
    ("hold", "cmd_cyl2", "Hạ xi lanh 2 (cấp nguồn PCB)"),
    ("pulse", "cmd_start", "START (từ phần mềm)"),
    ("pulse", "cmd_stop", "STOP (từ phần mềm)"),
    ("pulse", "cmd_reset", "RESET (từ phần mềm)"),
    ("stat", "st_estop", "E-Stop đang chốt"),
    ("stat", "st_error", "Có lỗi"),
    ("stat", "st_feeding", "Đang cấp PCB (tắt khi động cơ bước quay xong 1 vòng)"),
    ("stat", "st_ready", "Sẵn sàng"),
    ("stat", "st_cyl1_dn", "Xi lanh 1 đã hạ (hết timer hành trình)"),
    ("stat", "st_cyl1_up", "Xi lanh 1 đã thu (hết timer hành trình)"),
    ("stat", "st_cyl2_dn", "Xi lanh 2 đã hạ (hết timer hành trình)"),
    ("stat", "st_cyl2_up", "Xi lanh 2 đã thu (hết timer hành trình)"),
]
GROUPS = (("in", "NGÕ VÀO X — PLC đọc", "X0, X1 … X7, X10 … (bát phân)"),
          ("out", "NGÕ RA Y — PLC điều khiển", "Y0, Y1 … Y7, Y10 …"),
          ("cmd", "LỆNH PC → PLC — bấm thử", "bit M, vd M100"),
          ("stat", "TRẠNG THÁI PLC → PC — ladder ghi", "bit M, vd M200"))
ALLOWED_DEV = {"in": ("X",), "out": ("Y",), "hold": ("M",), "pulse": ("M",), "stat": ("M",)}

PULSE_S = 0.3          # độ dài xung cho lệnh "pulse"
POLL_S = 0.3           # chu kỳ đọc đèn


def load_addresses():
    try:
        with open(IO_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return {k: str(v) for k, v in data.get("addresses", {}).items()}
    except (OSError, ValueError):
        return {}


def save_addresses(addrs):
    data = {"_ghi_chu": "Địa chỉ PLC cho từng tín hiệu (do người làm PLC điền bằng plc_tool.py). Gửi lại file này "
                        "cho nhóm phần mềm.",
            "addresses": {key: addrs.get(key, "") for _, key, _ in SIGNALS},
            "ten_tin_hieu": {key: name for _, key, name in SIGNALS}}
    with open(IO_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read_many(link, devices):
    """Đọc nhiều bit, gom các bit cùng loại nằm gần nhau thành 1 lần đọc (9600 baud chậm, đọc lẻ từng bit sẽ ì)."""
    out = {}
    by_dev = {}
    for dev, idx in devices:
        by_dev.setdefault(dev, set()).add(idx)
    for dev, idxs in by_dev.items():
        idxs = sorted(idxs)
        start = prev = idxs[0]
        for i in idxs[1:] + [None]:
            if i is not None and i - prev <= 48 and (i < 8000) == (start < 8000):
                prev = i
                continue
            for k, v in enumerate(link.read_bits(dev, start, prev - start + 1)):
                out[(dev, start + k)] = v
            if i is not None:
                start = prev = i
    return out


class Worker(threading.Thread):
    """Giữ cổng COM, chạy lệnh tuần tự; rảnh thì đọc đèn. Kết quả trả về hàng đợi để giao diện xử lý."""

    def __init__(self, link, results):
        super().__init__(daemon=True)
        self.link, self.results = link, results
        self.jobs = queue.Queue()
        self.stop_evt = threading.Event()
        self.watch = []                       # [(dev, idx)] cần đọc

    def submit(self, fn, label):
        self.jobs.put((fn, label))

    def run(self):
        while not self.stop_evt.is_set():
            try:
                fn, label = self.jobs.get(timeout=POLL_S)
            except queue.Empty:
                if self.watch:
                    self._do(lambda link, w=list(self.watch): read_many(link, w), "poll")
                continue
            self._do(fn, label)
        self.link.close()

    def _do(self, fn, label):
        try:
            self.results.put(("ok", label, fn(self.link)))
        except FxError as e:
            self.results.put(("err", label, str(e)))
        except Exception as e:                       # lỗi lạ: báo ra Log, không làm chết luồng
            self.results.put(("err", label, f"{type(e).__name__}: {e}"))


# ============================================================
# Giao diện
# ============================================================
BG, PANEL, BORDER, INPUT = "#eef2f7", "#ffffff", "#dbe3ee", "#f1f5f9"
TEXT, DIM, DISABLED = "#1e293b", "#64748b", "#94a3b8"
ACCENT, ACCENT_HOVER, SOFT, SOFT_HOVER = "#2563eb", "#1d4ed8", "#e8eef6", "#d9e2ee"
GREEN, AMBER, RED = "#16a34a", "#d97706", "#dc2626"
LAMP_ON = {"in": GREEN, "out": AMBER, "hold": ACCENT, "pulse": ACCENT, "stat": GREEN}
F, FB = "Segoe UI", "Segoe UI Semibold"
ctk.set_appearance_mode("light")


class PlcTool(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=BG)
        self.title("Thử PLC FX0N — đèn I/O + lệnh")
        self.geometry("1180x760")
        self.minsize(980, 620)
        self.worker = None
        self.results = queue.Queue()
        self.addrs = load_addresses()
        self.parsed = {}                       # key -> (dev, idx) hợp lệ
        self.rows = {}                         # key -> dict(lamp, entry, button)
        self.editing = False
        self._build()
        self._apply_addresses(log=False)
        self.after(100, self._drain)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- dựng giao diện ----------------
    def _build(self):
        top = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
        top.pack(fill="x", padx=12, pady=(12, 6))
        ctk.CTkLabel(top, text="Cổng COM", font=(FB, 12), text_color=TEXT).pack(side="left", padx=(14, 6), pady=10)
        self.port_menu = ctk.CTkOptionMenu(top, values=self._ports(), width=120, fg_color=INPUT, text_color=TEXT,
                                           button_color=SOFT, button_hover_color=SOFT_HOVER, font=(F, 12))
        self.port_menu.pack(side="left")
        ctk.CTkButton(top, text="Làm mới", width=80, fg_color=SOFT, hover_color=SOFT_HOVER, text_color=TEXT,
                      font=(F, 12), command=self._refresh_ports).pack(side="left", padx=6)
        self.conn_btn = ctk.CTkButton(top, text="Kết nối", width=110, fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                      font=(FB, 12), command=self._toggle_connect)
        self.conn_btn.pack(side="left", padx=6)
        self.conn_label = ctk.CTkLabel(top, text="● Chưa kết nối", font=(FB, 12), text_color=DISABLED)
        self.conn_label.pack(side="left", padx=10)
        ctk.CTkLabel(top, text="9600 baud · 7E1 · cổng lập trình", font=(F, 11), text_color=DIM).pack(side="left")
        self.save_btn = ctk.CTkButton(top, text="Lưu địa chỉ", width=110, fg_color=GREEN, hover_color="#15803d",
                                      font=(FB, 12), command=self._save)
        self.edit_btn = ctk.CTkButton(top, text="Sửa địa chỉ", width=110, fg_color=SOFT, hover_color=SOFT_HOVER,
                                      text_color=TEXT, font=(FB, 12), command=self._toggle_edit)
        self.edit_btn.pack(side="right", padx=(6, 14))

        grid = ctk.CTkFrame(self, fg_color="transparent")
        grid.pack(fill="both", expand=True, padx=6)
        grid.grid_columnconfigure((0, 1), weight=1, uniform="c")
        grid.grid_rowconfigure((0, 1), weight=1)
        for n, (gkey, title, hint) in enumerate(GROUPS):
            card = ctk.CTkFrame(grid, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
            card.grid(row=n // 2, column=n % 2, sticky="nsew", padx=6, pady=6)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=14, pady=(10, 4))
            ctk.CTkLabel(head, text=title, font=(FB, 13), text_color=TEXT).pack(side="left")
            ctk.CTkLabel(head, text=hint, font=(F, 11), text_color=DIM).pack(side="right")
            body = ctk.CTkScrollableFrame(card, fg_color="transparent")
            body.pack(fill="both", expand=True, padx=8, pady=(0, 8))
            for kind, key, name in SIGNALS:
                if (kind in ("hold", "pulse")) != (gkey == "cmd") or (gkey != "cmd" and kind != gkey):
                    continue
                self._build_row(body, kind, key, name)

        logcard = ctk.CTkFrame(self, fg_color=PANEL, corner_radius=12, border_width=1, border_color=BORDER)
        logcard.pack(fill="x", padx=12, pady=(6, 12))
        self.log_box = ctk.CTkTextbox(logcard, height=110, fg_color=INPUT, text_color=TEXT, font=("Consolas", 11))
        self.log_box.pack(fill="x", padx=10, pady=10)
        for tag, col in (("OK", GREEN), ("WARN", AMBER), ("ERROR", RED), ("INFO", ACCENT)):
            self.log_box.tag_config(tag, foreground=col)
        self.log_box.configure(state="disabled")
        self.log("Chọn cổng COM rồi bấm Kết nối. Chưa có địa chỉ thì bấm 'Sửa địa chỉ' để điền.")

    def _build_row(self, parent, kind, key, name):
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(fill="x", pady=3)
        lamp = ctk.CTkFrame(r, width=16, height=16, corner_radius=8, fg_color="#e2e8f0", border_width=1,
                            border_color="#cbd5e1")
        lamp.pack(side="left", padx=(4, 8))
        lamp.pack_propagate(False)
        addr = ctk.CTkLabel(r, text="", width=60, font=("Consolas", 12, "bold"), text_color=TEXT, anchor="w")
        addr.pack(side="left")
        entry = ctk.CTkEntry(r, width=70, height=26, font=("Consolas", 12), placeholder_text="—")
        label = ctk.CTkLabel(r, text=name, font=(F, 12), text_color=TEXT, anchor="w")
        label.pack(side="left", fill="x", expand=True)
        btn = None
        if kind == "hold":
            btn = ctk.CTkButton(r, text="BẬT", width=64, height=26, font=(FB, 11), fg_color=SOFT,
                                hover_color=SOFT_HOVER, text_color=TEXT, command=lambda k=key: self._hold(k))
        elif kind == "pulse":
            btn = ctk.CTkButton(r, text="NHẤN", width=64, height=26, font=(FB, 11), fg_color=ACCENT,
                                hover_color=ACCENT_HOVER, command=lambda k=key: self._pulse(k))
        if btn:
            btn.pack(side="right", padx=4)
        self.rows[key] = {"kind": kind, "name": name, "lamp": lamp, "addr": addr, "entry": entry, "btn": btn,
                          "label": label, "on": None}

    # ---------------- địa chỉ ----------------
    def _toggle_edit(self):
        self.editing = not self.editing
        for key, row in self.rows.items():
            if self.editing:
                row["addr"].pack_forget()
                row["entry"].delete(0, "end")
                if self.addrs.get(key):
                    row["entry"].insert(0, self.addrs[key])
                row["entry"].pack(side="left", padx=(0, 8), before=row["label"])
            else:
                row["entry"].pack_forget()
                row["addr"].pack(side="left", before=row["label"])
        if self.editing:
            self.edit_btn.configure(text="Hủy")
            self.save_btn.pack(side="right", padx=6, before=self.edit_btn)
            self.log("Điền địa chỉ cho từng tín hiệu (để trống nếu chưa dùng), rồi bấm 'Lưu địa chỉ'.")
        else:
            self.edit_btn.configure(text="Sửa địa chỉ")
            self.save_btn.pack_forget()

    def _save(self):
        new, errors, used = {}, [], {}
        for key, row in self.rows.items():
            text = row["entry"].get().strip().upper()
            if not text:
                continue
            try:
                dev, idx = parse_device(text)
            except FxError as e:
                errors.append(f"{row['name']}: {e}")
                continue
            if dev not in ALLOWED_DEV[row["kind"]]:
                errors.append(f"{row['name']}: phải là {' / '.join(ALLOWED_DEV[row['kind']])} (đang điền {text})")
                continue
            name = device_name(dev, idx)
            if name in used:
                errors.append(f"{name} bị dùng 2 lần: '{used[name]}' và '{row['name']}'")
                continue
            used[name] = row["name"]
            new[key] = name
        if errors:
            for e in errors:
                self.log(e, "ERROR")
            self.log("Chưa lưu — sửa các ô báo lỗi rồi bấm Lưu lại.", "WARN")
            return
        self.addrs = new
        try:
            save_addresses(new)
        except OSError as e:
            self.log(f"Không ghi được {os.path.basename(IO_FILE)}: {e}", "ERROR")
            return
        self._toggle_edit()
        self._apply_addresses()
        self.log(f"Đã lưu {len(new)} địa chỉ vào {os.path.basename(IO_FILE)}.", "OK")

    def _apply_addresses(self, log=True):
        self.parsed = {}
        for key, row in self.rows.items():
            a = self.addrs.get(key, "")
            try:
                if a:
                    self.parsed[key] = parse_device(a)
            except FxError:
                a = ""
            row["addr"].configure(text=a or "—", text_color=TEXT if a else DISABLED)
            row["on"] = None
            self._paint(key, None)
        if self.worker:
            self.worker.watch = list(set(self.parsed.values()))
        missing = [r["name"] for k, r in self.rows.items() if k not in self.parsed]
        if log and missing:
            self.log(f"{len(missing)} tín hiệu chưa có địa chỉ (đèn xám, nút không bấm được).", "WARN")

    # ---------------- kết nối ----------------
    @staticmethod
    def _ports():
        return [p.device for p in serial.tools.list_ports.comports()] or ["(không có cổng)"]

    def _refresh_ports(self):
        ports = self._ports()
        self.port_menu.configure(values=ports)
        self.port_menu.set(ports[0])

    def _toggle_connect(self):
        if self.worker:
            self._disconnect("Đã ngắt kết nối.")
            return
        port = self.port_menu.get()
        if port.startswith("("):
            self.log("Không thấy cổng COM nào — cắm cáp USB-RS422 rồi bấm Làm mới.", "WARN")
            return
        try:
            link = FxLink(port)
        except FxError as e:
            self.log(str(e), "ERROR")
            return
        self.worker = Worker(link, self.results)
        self.worker.watch = list(set(self.parsed.values()))
        self.worker.start()
        self.worker.submit(lambda l: l.enq(), "enq")
        self.conn_btn.configure(text="Ngắt", fg_color=RED, hover_color="#b91c1c")
        self.conn_label.configure(text=f"● Đang thử {port}…", text_color=AMBER)

    def _disconnect(self, msg, level="INFO"):
        if self.worker:
            self.worker.stop_evt.set()
            self.worker = None
        self.conn_btn.configure(text="Kết nối", fg_color=ACCENT, hover_color=ACCENT_HOVER)
        self.conn_label.configure(text="● Chưa kết nối", text_color=DISABLED)
        for key in self.rows:
            self.rows[key]["on"] = None
            self._paint(key, None)
        self.log(msg, level)

    # ---------------- lệnh ----------------
    def _check_cmd(self, key):
        row = self.rows[key]
        if not self.worker:
            self.log("Chưa kết nối PLC.", "WARN")
            return None
        if key not in self.parsed:
            self.log(f"'{row['name']}' chưa có địa chỉ — bấm 'Sửa địa chỉ'.", "WARN")
            return None
        return self.parsed[key]

    def _hold(self, key):
        dev_idx = self._check_cmd(key)
        if not dev_idx:
            return
        on = not self.rows[key]["on"]
        dev, idx = dev_idx
        self.worker.submit(lambda l: l.force(dev, idx, on), f"cmd:{self.rows[key]['name']} → {'ON' if on else 'OFF'}")

    def _pulse(self, key):
        dev_idx = self._check_cmd(key)
        if not dev_idx:
            return
        dev, idx = dev_idx

        def job(link):
            link.force(dev, idx, True)
            time.sleep(PULSE_S)
            link.force(dev, idx, False)
        self.worker.submit(job, f"cmd:{self.rows[key]['name']} (xung {PULSE_S} s)")

    # ---------------- nhận kết quả từ luồng Worker ----------------
    def _drain(self):
        try:
            while True:
                status, label, value = self.results.get_nowait()
                self._handle(status, label, value)
        except queue.Empty:
            pass
        self.after(100, self._drain)

    def _handle(self, status, label, value):
        if not self.worker:
            return
        if label == "enq":
            if status == "ok":
                self.conn_label.configure(text=f"● Đã kết nối {self.port_menu.get()}", text_color=GREEN)
                self.log("PLC trả lời ACK — kết nối OK.", "OK")
            else:
                self._disconnect(value, "ERROR")
            return
        if label == "poll":
            if status == "ok":
                for key, dev_idx in self.parsed.items():
                    if dev_idx in value:
                        self._paint(key, value[dev_idx])
            else:
                self._disconnect(f"Mất liên lạc với PLC: {value}", "ERROR")
            return
        if label.startswith("cmd:"):
            self.log(label[4:], "OK") if status == "ok" else self.log(f"{label[4:]}: {value}", "ERROR")

    def _paint(self, key, on):
        row = self.rows[key]
        row["on"] = on
        col = LAMP_ON[row["kind"]] if on else ("#e2e8f0" if on is None else "#cbd5e1")
        if row["kind"] == "in" and key == "estop" and on == 0:
            col = RED                                     # NC: mất tín hiệu = đang nhấn E-Stop
        row["lamp"].configure(fg_color=col)
        if row["kind"] == "hold" and row["btn"]:
            row["btn"].configure(text="TẮT" if on else "BẬT", fg_color=ACCENT if on else SOFT,
                                 text_color="#ffffff" if on else TEXT,
                                 hover_color=ACCENT_HOVER if on else SOFT_HOVER)

    def log(self, msg, level="INFO"):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", datetime.now().strftime("%H:%M:%S  "))
        self.log_box.insert("end", f"[{level}] ", level)
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _on_close(self):
        if self.worker:
            self.worker.stop_evt.set()
        self.destroy()


if __name__ == "__main__":
    PlcTool().mainloop()
