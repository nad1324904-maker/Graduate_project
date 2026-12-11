"""
master_app.py — App MASTER (PC) của hệ thống kiểm tra & phân loại PCB: app DUY NHẤT của đồ án (chạy: python main.py).

Tab:  Vận hành (AUTO / MANUAL, PCB hiện tại, thống kê) | Robot (nguyên giao diện điều khiển robot,
      ui/robot_panel.py) | Lịch sử | Cài đặt.
Hiện trạng:
  - Robot: THẬT (kết nối STM32 ở tab Cài đặt → Kết nối thiết bị → Robot SCARA).
  - Raspberry Pi: THẬT (TCP, comm/pi_link.py; kết nối ở tab Cài đặt; MANUAL: Chụp ảnh / Kiểm tra PCB / Test chức năng).
  - Khay chứa (Stacking = xếp chồng): THẬT — số khay / chiều cao tầng / tối đa (core/stack_store.py), robot cộng Z theo đó.
  - MANUAL "Robot phân loại": THẬT khi robot đã kết nối + HOME (chạy chương trình gán cho loại PCB), chưa kết nối
    thì giả lập. "Robot về Home": HOME thật (tìm cảm biến, như nút HOME ở tab Robot).
  - Quản lý chương trình robot (tab Cài đặt): THẬT — danh sách từ data/programs.json, gán chương trình cho
    Đạt / Lỗi 1 / Lỗi 2 (lưu ở data/master_settings.json, dùng cho cả MANUAL và AUTO), Tải lại / Chạy thử / Xem step.
  - Lịch sử PCB + thẻ Thống kê hôm nay: THẬT — mỗi lần Pi trả kết quả là 1 dòng (core/history_store.py, CSV theo
    ngày ở data/history/, kèm ảnh); robot xếp xong thì cập nhật cột Robot.
  - PLC FX0N (v12): THẬT — AUTO / MANUAL / E-Stop / đèn / nút trên tủ / tiến trình chu kỳ (ui/master_plc.py,
    comm/plc_link.py dùng ../PLC/fx0n_pc.py + dia_chi_v13.py).
  - Còn mẫu: các nút chỉ ghi Log (hoặc giả lập phản hồi).

Một app duy nhất mở cổng COM của STM32 → phần tự động của master gọi thẳng self.robot.backend / self.robot.executor.
"""

import io
import os
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from datetime import datetime

import customtkinter as ctk
from PIL import Image, ImageTk

from comm.errors import UartError
from comm.pi_link import DEFAULT_HOST as PI_HOST, DEFAULT_PORT as PI_PORT, RESULTS as PI_RESULTS, PiClient
from comm.uart_backend import list_available_ports
from core.history_store import FUNCTION_OF, RESULT_OF, HistoryError, HistoryStore
from core.paths import DATA_DIR, ROOT_DIR
from core.program_executor import ExecState, ExecutorError
from core.program_store import ProgramError, describe_step
from core.run_log import RunLog
from core.stack_store import BINS, BIN_LABELS, StackError, StackStore
from ui.master_plc import PlcMixin
from ui.robot_panel import ScaraRobotPanel   # import cả ui/theme.py: màu mặc định widget dùng chung với tab Robot

# ============================================================
# Bảng màu (giống ui/theme.py, bản LIGHT)
# ============================================================
BG, PANEL, BORDER, HEADER = "#eef2f7", "#ffffff", "#dbe3ee", "#ffffff"
TEXT, DIM, DISABLED = "#1e293b", "#64748b", "#8b98ab"
ACCENT, ACCENT_HOVER, ACCENT_SOFT, ACCENT_TEXT = "#2563eb", "#1d4ed8", "#dbeafe", "#1e40af"
GREEN, GREEN_HOVER, GREEN_SOFT, GREEN_TEXT = "#16a34a", "#15803d", "#dcfce7", "#166534"
AMBER, AMBER_HOVER, AMBER_SOFT, AMBER_TEXT = "#d97706", "#b45309", "#fef3c7", "#92400e"
RED, RED_HOVER, RED_SOFT, RED_TEXT = "#dc2626", "#b91c1c", "#fee2e2", "#991b1b"
GRAY_BTN, GRAY_BTN_HOVER = "#64748b", "#475569"
BTN_SOFT, BTN_SOFT_HOVER = "#e8eef6", "#d9e2ee"
INPUT, CANVAS = "#f1f5f9", "#fbfcfe"

PILL = {  # (nền, chữ) cho nhãn trạng thái dạng viên thuốc
    "green": (GREEN_SOFT, GREEN_TEXT), "amber": (AMBER_SOFT, AMBER_TEXT),
    "red": (RED_SOFT, RED_TEXT), "blue": (ACCENT_SOFT, ACCENT_TEXT), "gray": (INPUT, DIM),
}
LOG_COLOR = {"INFO": ACCENT, "OK": GREEN, "WARN": AMBER, "ERROR": RED, "TX": DIM, "RX": "#7c3aed"}
PI_RESULT = {"PASS": ("ĐẠT", "green"), "FAIL1": ("LỖI 1", "amber"), "FAIL2": ("LỖI 2", "red")}   # kết quả Pi -> loại PCB
# loại PCB -> chương trình robot MẶC ĐỊNH; gán lại ở tab Cài đặt → Quản lý chương trình robot (master_settings.json)
SORT_PROGRAM = {"ĐẠT": "Chương trình 1", "LỖI 2": "Chương trình 2", "LỖI 1": "Chương trình 3"}
SORT_TYPES = (("ĐẠT", "PCB đạt", "green"), ("LỖI 1", "Lỗi 1 — ngoại quan", "amber"),
              ("LỖI 2", "Lỗi 2 — chức năng", "red"))
TYPE_AUTO = "Theo kết quả kiểm tra"        # MANUAL: dropdown Loại PCB — mục mặc định (theo kết quả Pi), còn lại là chọn tay
BIN_KIND = {"DAT": "green", "LOI1": "amber", "LOI2": "red"}                                    # khay chứa -> màu

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

F = "Segoe UI"
FB = "Segoe UI Semibold"
LOGO_FILE = os.path.join(ROOT_DIR, "assets", "logo_iuh.png")


# ============================================================
# Widget dùng chung
# ============================================================
class Card(ctk.CTkFrame):
    """Thẻ trắng bo góc có tiêu đề (giống Card của GUI robot). Nội dung đặt vào self.body."""

    def __init__(self, master, title, icon, right_text=None, **kw):
        super().__init__(master, fg_color=PANEL, border_color=BORDER, border_width=1, corner_radius=14, **kw)
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(10, 4))
        ctk.CTkLabel(head, text=icon, font=(F, 15), text_color=ACCENT).pack(side="left")
        ctk.CTkLabel(head, text=title, font=(FB, 13), text_color=TEXT).pack(side="left", padx=(8, 0))
        self.right_label = ctk.CTkLabel(head, text=right_text or "", font=(F, 11), text_color=DIM)
        self.right_label.pack(side="right")
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=14, pady=(0, 12))


def pill(master, text, kind="gray", width=0, font_size=11):
    bg, fg = PILL[kind]
    return ctk.CTkLabel(master, text=text, fg_color=bg, text_color=fg, corner_radius=8,
                        font=(FB, font_size), width=width, height=24, padx=10)


class HeaderBadge(ctk.CTkFrame):
    """Khối nhỏ trên header: nhãn mờ ở trên, giá trị đậm ở dưới."""

    def __init__(self, master, icon, label, value, color=TEXT):
        super().__init__(master, fg_color="transparent")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(anchor="w")
        ctk.CTkLabel(top, text=icon, font=(F, 12), text_color=color if icon == "●" else DIM).pack(side="left")
        ctk.CTkLabel(top, text=label, font=(F, 11), text_color=DIM).pack(side="left", padx=(5, 0))
        self.value = ctk.CTkLabel(self, text=value, font=(FB, 13), text_color=color)
        self.value.pack(anchor="w")


# ============================================================
# Ứng dụng
# ============================================================
class MasterApp(PlcMixin, ctk.CTk):
    TABS = (("operate", "🏭", "Vận hành"), ("robot", "🤖", "Robot"),
            ("history", "📋", "Lịch sử"), ("settings", "⚙", "Cài đặt"))

    def __init__(self):
        super().__init__(fg_color=BG)
        # File log theo ngày ở data/logs/ (đẩy lên git để phân tích lỗi): mọi dòng Log + bit PLC đổi + hộp đen khi lỗi
        self.runlog = RunLog()
        self._last_dump = 0.0
        self.runlog.write("INFO", "========== App master khởi động ==========")
        self.title("PCB Inspection & Sorting — Master")
        self.geometry("1480x800")
        self.minsize(1280, 720)
        try:
            self.state("zoomed")              # Windows: mở toàn màn hình (vẫn còn thanh tiêu đề)
        except tk.TclError:
            pass
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        # PLC FX0N (THẬT, ui/master_plc.py): kết nối, AUTO, MANUAL; cài đặt máy ở data/master_settings.json
        self._plc_init()
        # Chương trình robot gán cho từng loại PCB (settings["sort_programs"]); thiếu / sai kiểu thì dùng mặc định
        saved = self.settings.get("sort_programs")
        saved = saved if isinstance(saved, dict) else {}
        self.settings["sort_programs"] = {t: saved[t] if isinstance(saved.get(t), str) and saved[t] else SORT_PROGRAM[t]
                                          for t in SORT_PROGRAM}
        self._pm_selected = None   # chương trình đang chọn trong thẻ Quản lý chương trình robot
        # Raspberry Pi: kết nối THẬT (TCP, giao thức JSON có độ dài — comm/pi_link.py)
        self.pi = PiClient(log=lambda lvl, msg: self.log(f"Pi: {msg}", lvl))
        self.pi.set_state_callback(self._on_pi_state)
        # Xếp chồng: số khay trong từng khay chứa + chiều cao 1 tầng + số tầng tối đa (data/stack_state.json),
        # dùng chung với robot (ProgramExecutor cộng Z cho Step MOVE có đánh dấu xếp chồng)
        self.stack = StackStore()
        self._sort_job = None    # (chương trình, loại PCB, mã PCB, chọn tay?) robot đang chạy từ nút "Robot phân loại"
        # Lịch sử PCB: CSV theo ngày ở data/history/ (+ ảnh). _hist_id = mã PCB của kết quả Pi đang hiện ở "PCB hiện tại"
        self.history = HistoryStore()
        self._hist_id = None
        self._last_visual = None   # MANUAL: (monotonic, code, mã PCB) của lần Kiểm tra PCB (ngoại quan) gần nhất

        self._build_header()
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew", padx=16, pady=(12, 0))
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self._build_log()
        self.views = {
            "operate": self._build_operate_view(),
            "robot": self._build_robot_view(),
            "history": self._build_history_view(),
            "settings": self._build_settings_view(),
        }
        self.stack.add_listener(self._refresh_bins)
        self._refresh_bins()
        self.history.add_listener(self._on_history_changed)
        self._on_history_changed()
        self._show_tab("operate")
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._tick_clock()
        self._poll_devices()

        self.log("Khởi động app master. PLC, Raspberry Pi, robot: kết nối ở tab Cài đặt → Kết nối thiết bị.")
        if self.history.load_error:
            self.log(f"Lịch sử: {self.history.load_error}", "ERROR")

    # ---------------- HEADER ----------------
    def _build_header(self):
        header = ctk.CTkFrame(self, fg_color=HEADER, height=76, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)

        left = ctk.CTkFrame(header, fg_color="transparent")
        left.pack(side="left", padx=(16, 0), pady=12)
        try:                                      # logo trường (UI/assets/logo_iuh.png); thiếu file thì dùng icon cũ
            img = Image.open(LOGO_FILE)
            h = 46
            self._logo = ctk.CTkImage(light_image=img, size=(round(img.width * h / img.height), h))
            ctk.CTkLabel(left, text="", image=self._logo).pack(side="left")
        except OSError:
            ctk.CTkLabel(left, text="🏭", font=(F, 26)).pack(side="left")
        box = ctk.CTkFrame(left, fg_color="transparent")
        box.pack(side="left", padx=(14, 0))
        ctk.CTkLabel(box, text="CDT09-KHÓA LUẬN TỐT NGHIỆP IUH K18", font=(FB, 16), text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(box, text="Master PC — PLC · Raspberry Pi · SCARA robot",
                     font=(F, 11), text_color=DIM).pack(anchor="w")

        right = ctk.CTkFrame(header, fg_color="transparent")
        right.pack(side="right", padx=(0, 16), pady=12)
        self.clock = HeaderBadge(right, "🕐", "", "--:--:--")
        self.clock.pack(side="right", padx=(16, 0))
        self.sys_badge = HeaderBadge(right, "●", "Hệ thống", "—", DIM)
        self.sys_badge.pack(side="right", padx=(16, 0))
        self.cycle_badge = HeaderBadge(right, "⏱", "Chu kỳ gần nhất", "—")
        self.cycle_badge.pack(side="right", padx=(16, 0))

        # trạng thái các slave: luôn thấy ở mọi tab (Connect / Disconnect nằm ở tab Cài đặt)
        dev = ctk.CTkFrame(right, fg_color="transparent")
        dev.pack(side="right", padx=(16, 0))
        ctk.CTkLabel(dev, text="🔌 Thiết bị", font=(F, 11), text_color=DIM).pack(anchor="w")
        row = ctk.CTkFrame(dev, fg_color="transparent")
        row.pack(anchor="w")
        self.dev_dots = {}                        # theo kết nối thật (_poll_devices)
        for name, kind in (("PLC", "gray"), ("Pi", "gray"), ("Robot", "gray")):
            dot = ctk.CTkLabel(row, text="●", font=(F, 12), text_color=PILL[kind][1] if kind != "gray" else DISABLED)
            dot.pack(side="left")
            ctk.CTkLabel(row, text=name, font=(FB, 12), text_color=TEXT).pack(side="left", padx=(3, 10))
            self.dev_dots[name] = dot

        bar = ctk.CTkFrame(right, fg_color=BTN_SOFT, corner_radius=10)
        bar.pack(side="right", padx=(16, 0))
        self.tab_buttons = {}
        for key, icon, label in self.TABS:
            b = ctk.CTkButton(bar, text=f"{icon}  {label}", width=100, height=36, corner_radius=8,
                              font=(FB, 12), fg_color="transparent", hover_color=BTN_SOFT_HOVER,
                              text_color=TEXT, command=lambda k=key: self._show_tab(k))
            b.pack(side="left", padx=3, pady=3)
            self.tab_buttons[key] = b

    def _show_tab(self, key):
        for k, view in self.views.items():
            if k == key:
                view.grid(row=0, column=0, sticky="nsew")
            else:
                view.grid_remove()
        for k, b in self.tab_buttons.items():
            sel = k == key
            b.configure(fg_color=ACCENT_SOFT if sel else "transparent", text_color=ACCENT_TEXT if sel else TEXT)
        if key == "settings":
            self._pm_refresh()          # chương trình có thể vừa được tạo / sửa / xóa ở tab Robot

    def _tick_clock(self):
        self.clock.value.configure(text=datetime.now().strftime("%H:%M:%S"))
        self.after(1000, self._tick_clock)

    def _poll_devices(self):
        """Mỗi 50 ms: nhận kết quả từ Raspberry Pi (luồng nền) + cập nhật đèn Pi / Robot trên header."""
        self.pi.poll()
        self.dev_dots["Pi"].configure(text_color=GREEN if self.pi.connected else DISABLED)
        self.dev_dots["Robot"].configure(text_color=GREEN if self.robot._connected() else DISABLED)
        self._poll_sort_job()
        self._plc_poll()
        self.after(50, self._poll_devices)

    def _on_close(self):
        """Đóng app: tắt các bit mức của PLC (M10, M19, M22–M24) rồi mới thoát, để PLC không báo mất nhịp."""
        if self._auto_gen is not None:
            self.log("Đang chạy AUTO — bấm STOP và chờ dừng hẳn rồi mới đóng app.", "WARN")
            return
        try:
            self.plc.disconnect()
        except Exception:  # noqa: BLE001 - đang thoát
            pass
        self.runlog.write("INFO", "========== Đóng app master ==========")
        self.destroy()

    def _dump_fault(self, title):
        """'Hộp đen' khi robot / AUTO dừng vì lỗi: ghi vào file log các dòng UART PC ↔ STM32 trong 10 s gần nhất và
        toàn bộ trạng thái PLC lúc đó (không hiện trên Log). Nhiều lỗi dồn trong 2 s chỉ ghi 1 lần."""
        now = time.monotonic()
        if now - self._last_dump < 2.0:
            return
        self._last_dump = now
        b = self.robot.backend
        if hasattr(b, "wire_lines"):
            self.runlog.block(f"{title} — UART PC ↔ STM32 trong 10 s trước", b.wire_lines(10.0))
        p = self.plc
        if p.connected and p.snap:
            on = [k for k, v in p.snap.items() if k not in ("ERR_CODE", "ERR_SUB") and v]
            self.runlog.block(f"{title} — trạng thái PLC", [f"D0 (mã lỗi) = {p.word('ERR_CODE')}, "
                                                            f"D1 = {p.word('ERR_SUB')} {p.error_text()}".rstrip(),
                                                            "Bit đang ON: " + (", ".join(on) or "(không có)")])
        self.runlog.write("INFO", f"AUTO: bước '{self._step_name()}', đã xong {self._auto_count} PCB"
                          if self._auto_gen is not None else "AUTO: không chạy", "DUMP")

    # ============================================================
    # TAB VẬN HÀNH
    # ============================================================
    def _build_operate_view(self):
        v = ctk.CTkFrame(self.content, fg_color="transparent")
        v.grid_columnconfigure(0, weight=0, minsize=290)
        v.grid_columnconfigure(1, weight=1)
        v.grid_columnconfigure(2, weight=0, minsize=300)
        v.grid_rowconfigure(0, weight=1)

        # ---- cột trái: điều khiển (AUTO / MANUAL) ----
        left = ctk.CTkFrame(v, fg_color="transparent", width=290)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self._build_control_card(left).pack(fill="both", expand=True)

        # ---- cột giữa: PCB hiện tại (ảnh camera to) ----
        self._build_current_pcb_card(v).grid(row=0, column=1, sticky="nsew")

        # ---- cột phải: thống kê + tiến trình ----
        right = ctk.CTkFrame(v, fg_color="transparent", width=300)
        right.grid(row=0, column=2, sticky="nsew", padx=(12, 0))
        self._build_stats_card(right).pack(fill="x")
        self._build_steps_card(right).pack(fill="x", pady=(12, 0))
        return v

    def _build_control_card(self, parent):
        c = Card(parent, "Điều khiển hệ thống", "🎛")
        b = c.body
        self.estop_box = ctk.CTkFrame(b, fg_color=INPUT, corner_radius=10)      # E-Stop trên tủ (PLC X0)
        self.estop_box.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(self.estop_box, text="E-STOP (tủ điện)", font=(FB, 11), text_color=TEXT
                     ).pack(side="left", padx=12, pady=5)
        self.estop_lbl = ctk.CTkLabel(self.estop_box, text="● —", font=(FB, 12), text_color=DIM)
        self.estop_lbl.pack(side="right", padx=12)

        self.mode_seg = ctk.CTkSegmentedButton(
            b, values=["AUTO", "MANUAL"], height=32, font=(FB, 12), command=self._on_mode,
            fg_color=BTN_SOFT, selected_color=ACCENT_SOFT, selected_hover_color="#bfdbfe",
            unselected_color=BTN_SOFT, unselected_hover_color=BTN_SOFT_HOVER, text_color=ACCENT_TEXT)
        self.mode_seg.set("AUTO")
        self.mode_seg.pack(fill="x", pady=(0, 6))

        # kết quả kiểm tra trong chế độ MANUAL (để biết robot phải chạy chương trình nào)
        self._m_result = None                     # "ĐẠT" / "LỖI 1" / "LỖI 2" theo kết quả inspect của Pi
        self._m_choice = TYPE_AUTO                # dropdown Loại PCB: TYPE_AUTO hoặc loại chọn tay (giữ nguyên sau khi chạy)
        self.auto_panel = self._build_auto_panel(b)
        self.manual_panel = self._build_manual_panel(b)
        self.auto_panel.pack(fill="x")
        return c

    @staticmethod
    def _section(parent, text):
        ctk.CTkLabel(parent, text=text, font=(FB, 11), text_color=DIM, anchor="w", height=22
                     ).pack(fill="x", pady=(5, 0))

    @staticmethod
    def _pair(parent):
        """Hàng 2 nút rộng bằng nhau."""
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(fill="x", pady=2)
        r.grid_columnconfigure((0, 1), weight=1, uniform="p")
        return r

    @staticmethod
    def _btn(parent, text, cmd, color=BTN_SOFT, hover=BTN_SOFT_HOVER, h=34, size=12):
        return ctk.CTkButton(parent, text=text, height=h, corner_radius=10, font=(FB, size),
                             fg_color=color, hover_color=hover, command=cmd)

    # ---------------- AUTO ----------------
    def _build_auto_panel(self, parent):
        p = ctk.CTkFrame(parent, fg_color="transparent")
        self._btn(p, "START", self._auto_start, GREEN, GREEN_HOVER, h=44, size=15).pack(fill="x", pady=(2, 0))
        r = self._pair(p)
        self._btn(r, "STOP", self._auto_stop, RED, RED_HOVER, h=38, size=13
                  ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self._btn(r, "RESET", self._system_reset, GRAY_BTN, GRAY_BTN_HOVER, h=38, size=13
                  ).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self._section(p, "Nút trên tủ điện (PLC đọc)")
        r = ctk.CTkFrame(p, fg_color="transparent")
        r.pack(fill="x")
        self.panel_pills = {}
        for key, name in (("X_START", "START"), ("X_STOP", "STOP"), ("X_RESET", "RESET")):
            self.panel_pills[key] = pill(r, "○ " + name, "gray", font_size=10)
            self.panel_pills[key].pack(side="left", padx=(0, 6))
        r = ctk.CTkFrame(p, fg_color="transparent")
        r.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(r, text="Đèn tháp", font=(F, 12), text_color=TEXT).pack(side="left")
        self.lamp_lbl = ctk.CTkLabel(r, text="○ tắt", font=(FB, 12), text_color=DIM)
        self.lamp_lbl.pack(side="right")

        # AUTO: Pi lỗi / chưa có Pi -> "Kiểm tra lại" hoặc chọn kết quả tay (ẩn, chỉ hiện lúc đang chờ)
        self.result_row = ctk.CTkFrame(p, fg_color=AMBER_SOFT, corner_radius=10)
        self.result_lbl = ctk.CTkLabel(self.result_row, text="", font=(FB, 11), text_color=AMBER_TEXT, anchor="w",
                                       justify="left", wraplength=240)
        self.result_lbl.pack(fill="x", padx=10, pady=(6, 2))
        rr = ctk.CTkFrame(self.result_row, fg_color="transparent")
        rr.pack(fill="x", padx=8, pady=(0, 8))
        rr.grid_columnconfigure((0, 1, 2), weight=1, uniform="kq")
        self.result_btns = {}
        for i, (code, text, col, hov) in enumerate((("PASS", "ĐẠT", GREEN, GREEN_HOVER),
                                                    ("FAIL1", "LỖI 1", AMBER, AMBER_HOVER),
                                                    ("FAIL2", "LỖI 2", RED, RED_HOVER))):
            self.result_btns[code] = self._btn(rr, text, lambda c=code: self._auto_pick_result(c), col, hov, h=30)
            self.result_btns[code].grid(row=0, column=i, sticky="ew", padx=2)
        self.result_retry_btn = self._btn(rr, "Kiểm tra lại", self._auto_retry_pi, h=30, size=11)
        self.result_retry_btn.grid(row=1, column=0, columnspan=3, sticky="ew", padx=2, pady=(4, 0))

        self.auto_hint = ctk.CTkLabel(p, text="", font=(F, 11), text_color=TEXT, wraplength=255, justify="left",
                                      anchor="w")
        self.auto_hint.pack(fill="x", pady=(10, 0))
        self.clear_pallet_btn = self._btn(p, "Xóa cờ PCB trên băng", self._clear_pallet_flag, h=30, size=11)
        self.clear_pallet_btn.pack(fill="x", pady=(6, 0))
        ctk.CTkLabel(p, text="Nút trên tủ điện và nút trên app có cùng tác dụng, trừ STOP: STOP trên app = dừng sau PCB "
                              "hiện tại, STOP trên tủ = dừng ngay. RESET = xóa lỗi PLC + RESET robot. Chỉ đổi sang "
                              "MANUAL khi hệ thống đã dừng.",
                     font=(F, 10), text_color=DISABLED, wraplength=255, justify="left").pack(anchor="w", pady=(10, 0))
        return p

    # ---------------- MANUAL ----------------
    def _build_manual_panel(self, parent):
        p = ctk.CTkFrame(parent, fg_color="transparent")

        # ---- PLC: băng tải (M22), cấp 1 PCB (M25), xi lanh chặn (M23), xi lanh cấp nguồn (M24) — chỉ khi PLC Dừng ----
        self._section(p, "PLC — băng tải & xi lanh")
        self.man_hint = ctk.CTkLabel(p, text="", font=(F, 10), text_color=AMBER_TEXT, anchor="w", wraplength=255,
                                     justify="left")
        self.man_hint.pack(fill="x")
        self.belt_btn = self._btn(p, "⏵  Giữ để chạy băng tải", None, ACCENT, ACCENT_HOVER, h=36)
        self.belt_btn.pack(fill="x", pady=2)
        self.belt_btn.bind("<ButtonPress-1>", lambda e: self._belt(True), add="+")
        self.belt_btn.bind("<ButtonRelease-1>", lambda e: self._belt(False), add="+")
        r = self._pair(p)
        self._btn(r, "⇥  Cấp 1 PCB", self._feed_one).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self._btn(r, "⏹  Dừng tất cả", self._stop_all_manual, RED, RED_HOVER
                  ).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self.cyl_state, self.cyl_seg = {}, {}
        for name, role, values in (("Xi lanh 1", "chặn PCB", ["■ Chặn RA", "↧ Thả"]),
                                   ("Xi lanh 2", "cấp nguồn PCB", ["▲ Nâng", "▼ Hạ"])):
            r = ctk.CTkFrame(p, fg_color="transparent")
            r.pack(fill="x", pady=2)
            box = ctk.CTkFrame(r, fg_color="transparent")
            box.pack(side="left")
            ctk.CTkLabel(box, text=f"{name} · {role}", font=(FB, 12), text_color=TEXT, height=16).pack(anchor="w")
            st = ctk.CTkLabel(box, text="● —", font=(F, 10), text_color=DIM, height=14)
            st.pack(anchor="w")
            self.cyl_state[name] = st
            seg = ctk.CTkSegmentedButton(
                r, values=values, width=150, height=30, font=(FB, 11),
                command=lambda v, n=name: self._cylinder(n, v),
                fg_color=BTN_SOFT, selected_color=ACCENT_SOFT, selected_hover_color="#bfdbfe",
                unselected_color=BTN_SOFT, unselected_hover_color=BTN_SOFT_HOVER, text_color=ACCENT_TEXT)
            seg.set(values[0])
            seg.pack(side="right")
            self.cyl_seg[name] = seg
        self._btn(p, "🔌  Test chức năng (hạ xi lanh 2 cấp nguồn)", self._func_test).pack(fill="x", pady=2)

        self._section(p, "Raspberry Pi (xử lý ảnh)")
        r = self._pair(p)
        self._btn(r, "📷  Chụp ảnh", self._capture).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self._btn(r, "🔍  Kiểm tra PCB", lambda: self._inspect(stage="visual")).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        self._section(p, "Robot")
        r = ctk.CTkFrame(p, fg_color="transparent")
        r.pack(fill="x", pady=2)
        ctk.CTkLabel(r, text="Loại PCB", font=(F, 12), text_color=TEXT).pack(side="left")
        ctk.CTkButton(r, text="✕", width=26, height=24, corner_radius=8, font=(F, 11), fg_color=BTN_SOFT,
                      hover_color=BTN_SOFT_HOVER, command=self._clear_manual_result).pack(side="right")
        self.type_menu = ctk.CTkOptionMenu(r, values=[TYPE_AUTO, "ĐẠT", "LỖI 1", "LỖI 2"], width=190, height=26,
                                           corner_radius=8, fg_color=INPUT, button_color=BTN_SOFT,
                                           button_hover_color=BTN_SOFT_HOVER, text_color=TEXT, font=(F, 11),
                                           command=self._on_type_choice)
        self.type_menu.set("Theo kết quả: —")
        self.type_menu.pack(side="right", padx=(0, 6))
        r = self._pair(p)
        self._btn(r, "🤖  Robot phân loại", self._robot_sort, ACCENT, ACCENT_HOVER
                  ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self._btn(r, "⌂  Robot về Home", self._robot_home).grid(row=0, column=1, sticky="ew", padx=(3, 0))
        return p

    def _on_mode(self, mode):
        if self._auto_gen is not None:
            self.mode_seg.set("AUTO")
            self.log("Đang chạy AUTO — bấm STOP và chờ dừng hẳn rồi mới đổi chế độ.", "WARN")
            return
        if mode == "AUTO":
            if self.plc.connected:
                for k in ("MAN_BELT", "MAN_STOPPER", "MAN_CONTACT"):     # thôi các lệnh thử tay
                    self.plc.write(k, False)
            self.manual_panel.pack_forget()
            self.auto_panel.pack(fill="x")
        else:
            self.auto_panel.pack_forget()
            self.manual_panel.pack(fill="x")
        self.log(f"Chuyển sang chế độ {mode}.")
        self._plc_refresh_ui()

    def _pi_ready(self, action):
        if not self.pi.connected:
            self.log(f"{action}: chưa kết nối Raspberry Pi (tab Cài đặt → Kết nối thiết bị → Raspberry Pi).", "WARN")
            return False
        if self.pi.busy():
            self.log(f"{action}: Raspberry Pi đang xử lý lệnh trước — đợi xong rồi bấm lại.", "WARN")
            return False
        return True

    def _capture(self):
        """Lệnh capture: Pi chụp và gửi ảnh JPEG về, hiện ở thẻ PCB hiện tại."""
        if not self._pi_ready("Chụp ảnh"):
            return
        self._set_pcb_row("img", "ĐANG CHỤP", "blue")

        def done(reply, img, rtt, err):
            if err or not reply or reply.get("status") != "ok" or not img:
                why = err or (reply or {}).get("message", "không có ảnh")
                self._set_pcb_row("img", "LỖI", "red", f"capture thất bại: {why}")
                self.log(f"Pi: chụp ảnh thất bại — {why}", "ERROR")
                return
            pil = self._show_camera_image(img, "live")
            if pil:
                self._set_pcb_row("img", "OK", "green", f"{pil.width}×{pil.height} · {len(img) / 1024:.0f} KB · "
                                                        f"{rtt:.0f} ms")
                self.log(f"Pi: nhận ảnh {pil.width}×{pil.height} ({len(img) / 1024:.0f} KB) sau {rtt:.0f} ms.", "OK")
        self.pi.request("capture", done)

    def _inspect(self, on_done=None, stage=None, record=True):
        """Lệnh inspect: Pi kiểm tra PCB. stage="visual": ngoại quan, PASS / FAIL1; stage="function": chức năng
        (Pi dùng lại căn chỉnh của lần ngoại quan), PASS / FAIL2. record: ghi lịch sử (MANUAL); AUTO tự ghi sau
        khi có kết quả cuối.
        on_done(code, info): code None nếu lỗi (info = lý do); info = {img, rtt, pi_ms, note}."""
        if not self._pi_ready("Kiểm tra PCB"):
            if on_done:
                on_done(None, "Raspberry Pi chưa sẵn sàng")
            return
        valid = {"visual": ("PASS", "FAIL1"), "function": ("PASS", "FAIL2")}.get(stage, PI_RESULTS)
        what = {"visual": "ngoại quan", "function": "chức năng"}.get(stage, "PCB")
        self._set_pcb_row("pi", "ĐANG KIỂM TRA", "blue", f"Pi đang kiểm tra {what}...")
        self.conclusion.configure(text="— đang kiểm tra —", text_color=DIM)

        def done(reply, img, rtt, err):
            code = (reply or {}).get("result")
            if err or reply.get("status") != "ok" or code not in valid:
                why = err or reply.get("message") or f"phản hồi không hợp lệ (result={code!r}, cần {'/'.join(valid)})"
                if record and stage == "visual":
                    self._last_visual = None
                self._set_pcb_row("pi", "LỖI", "red", str(why))
                self.conclusion.configure(text="— lỗi kiểm tra —", text_color=RED)
                self.log(f"Pi: kiểm tra {what} thất bại — {why}", "ERROR")
                if on_done:
                    on_done(None, str(why))
                return
            text, kind = PI_RESULT[code]
            pt = reply.get("process_time_ms")
            extra = {k: v for k, v in reply.items()
                     if k not in ("id", "cmd", "status", "result", "process_time_ms", "image_size", "stage")}
            note = (f"{code} · Pi xử lý {pt:.0f} ms" if isinstance(pt, (int, float)) else code) + f" · tổng {rtt:.0f} ms"
            if extra:
                note += " · " + ", ".join(f"{k}={v}" for k, v in extra.items())
            if stage:
                note = f"{what}: {note}"
            self._set_pcb_row("pi", text, kind, note)
            if img:
                pil = self._show_camera_image(img)
                if pil:
                    self._set_pcb_row("img", "OK", "green", f"ảnh Pi dùng để kết luận · {pil.width}×{pil.height}")
            self._m_result = text
            self._refresh_type()
            self.log(f"Pi: kết quả kiểm tra {what} {code} → {text} ({note}).", "OK" if code == "PASS" else "WARN")
            if record:
                self._record_manual(code, stage, pt, rtt, img, ", ".join(f"{k}={v}" for k, v in extra.items()))
                if self._hist_id:
                    self._set_pcb_row("pi", text, kind, f"#{self._hist_id} · {note}")
            if on_done:
                on_done(code, {"img": img, "rtt": rtt, "pi_ms": pt,
                               "note": ", ".join(f"{k}={v}" for k, v in extra.items())})
        if stage:
            self.pi.request("inspect", done, stage=stage)
        else:
            self.pi.request("inspect", done)

    def _record_manual(self, code, stage, pi_ms, rtt, img, extra):
        """Ghi lịch sử MANUAL. Ngoại quan: thêm dòng mới (ĐẠT thì cột chức năng = "chưa kiểm").
        Chức năng sau ngoại quan ĐẠT: sửa luôn dòng của PCB đó (1 PCB = 1 dòng), không thêm dòng mới."""
        pi_ms = pi_ms if isinstance(pi_ms, (int, float)) else None
        lv = self._last_visual
        try:
            if stage == "function" and lv and lv[1] == "PASS" and lv[2]:
                old = next((r for r in self.history.rows if r["id"] == lv[2]), None)
                if old is not None:
                    note = " · ".join(x for x in (old["note"], f"chức năng: {extra}" if extra else "") if x)
                    pi_total = (float(old["pi_ms"]) if old["pi_ms"] else 0) + (pi_ms or 0)
                    self.history.set_image(lv[2], "image_func", img)       # giữ ảnh ngoại quan, thêm ảnh chức năng
                    self.history.update(lv[2], pi_result=code, result=RESULT_OF[code], function=FUNCTION_OF[code],
                                        pi_ms=f"{pi_total:.0f}" if pi_total else "", note=note)
                    self._hist_id = lv[2]
                    return
            func = stage == "function"
            row = self.history.add(code, pi_ms=pi_ms, total_ms=rtt, image=None if func else img,
                                   image_func=img if func else None, note=extra)
            self._hist_id = row["id"]
            if stage == "visual":
                if code == "PASS":
                    self.history.update(row["id"], function="chưa kiểm")
                self._last_visual = (time.monotonic(), code, row["id"])
        except HistoryError as e:
            self._hist_id = None
            self.log(f"Lịch sử: {e}", "ERROR")

    def _on_pi_state(self, connected, message):
        """PiClient báo đổi trạng thái kết nối (Connect / Disconnect / mất kết nối)."""
        self.log(f"Pi: {message}", "OK" if connected else ("INFO" if "Đã ngắt" in message else "ERROR"))
        if not connected and self._live_on:
            self._stop_live("Pi mất kết nối")
        self._refresh_pi_ui()

    def _pcb_type(self):
        """Loại PCB robot sẽ phân loại: chọn tay trong dropdown, hoặc theo kết quả kiểm tra của Pi."""
        return self._m_result if self._m_choice == TYPE_AUTO else self._m_choice

    def _on_type_choice(self, value):
        self._m_choice = value
        self._refresh_type()
        self.log(f"Loại PCB: {value if value == TYPE_AUTO else value + ' (chọn tay)'}.")

    def _refresh_type(self):
        t = self._pcb_type()
        manual = self._m_choice != TYPE_AUTO
        kind = "gray" if t is None else {"ĐẠT": "green", "LỖI 1": "amber", "LỖI 2": "red"}[t]
        bg, fg = PILL[kind]
        shown = t if manual else f"Theo kết quả: {t or '—'}"
        self.type_menu.set(shown)
        self.type_menu.configure(fg_color=bg, text_color=fg)
        if t is None:
            self.conclusion.configure(text="— chưa kiểm tra —", text_color=DIM)
            self._set_pcb_row("robot", "CHỜ", "gray", "sẽ chạy chương trình theo kết quả")
        else:
            self.conclusion.configure(text=f"PCB {t}" + (" (chọn tay)" if manual else ""),
                                      text_color={"green": GREEN, "amber": AMBER, "red": RED}[kind])
            self._set_pcb_row("robot", "SẴN SÀNG", "blue", f"sẽ chạy {self._sort_program(t)}")

    def _clear_manual_result(self):
        self._m_result = None
        self._hist_id = None
        self._last_visual = None
        self._m_choice = TYPE_AUTO
        self._set_pcb_row("pi", "CHƯA CÓ", "gray", "chưa có kết quả inspect")
        self._refresh_type()
        self.log("Đã xóa kết quả kiểm tra của PCB hiện tại.")

    def _robot_sort(self):
        t = self._pcb_type()
        if t is None:
            self.log("Chưa xác định được loại PCB (chưa Kiểm tra PCB / Test chức năng, hoặc chọn tay trong ô Loại PCB) "
                     "— robot KHÔNG chạy.", "WARN")
            return
        prog = self._sort_program(t)
        how = ", chọn tay" if self._m_choice != TYPE_AUTO else ""
        r = self.robot
        if not r._connected():                    # chưa kết nối STM32: giữ phản hồi giả lập như trước
            self.log(f"Gửi robot chạy {prog} (PCB {t}{how})... (demo — robot chưa kết nối)")
            hid = self._hist_id

            def done():
                self.log(f"Robot: {prog} xong (demo).", "OK")
                self._hist_update(hid, robot="demo (robot chưa kết nối)")
                self._m_result = None
                self._hist_id = None
                self._refresh_type()
            self.after(1500, done)
            return
        # ---- THẬT: chạy chương trình bằng ProgramExecutor của tab Robot ----
        if self._auto_gen is not None:
            self.log("Đang chạy AUTO — robot do chu trình AUTO điều khiển.", "WARN")
            return
        ok, why = self._start_sort(t, self._hist_id, manual=self._m_choice != TYPE_AUTO)
        if not ok:
            self.log(why, "WARN")

    def _sort_program(self, t):
        """Tên chương trình robot gán cho loại PCB t ("ĐẠT" / "LỖI 1" / "LỖI 2")."""
        return self.settings["sort_programs"][t]

    def _robot_home(self):
        """MANUAL "Robot về Home" = HOME thật (Z → J1 → J2 → J3 tìm cảm biến), cùng các kiểm tra của nút HOME tab Robot."""
        if self._auto_gen is not None:
            self.log("Đang chạy AUTO — robot do chu trình AUTO điều khiển.", "WARN")
            return
        if self._sort_job:
            self.log("Robot đang chạy chương trình phân loại — đợi xong rồi mới HOME.", "WARN")
            return
        self.robot._on_home_click()      # tự chặn: chưa kết nối / đang chạy chương trình / đang HOME / E-STOP

    def _start_sort(self, t, hid, manual=False, auto=False):
        """Chạy chương trình phân loại cho PCB loại t ("ĐẠT" / "LỖI 1" / "LỖI 2"). Trả (ok, lý do)."""
        prog = self._sort_program(t)
        r = self.robot
        if r.executor.state in (ExecState.RUNNING, ExecState.PAUSED) or self._sort_job:
            return False, "Robot đang chạy chương trình — đợi xong rồi bấm lại."
        if r.backend.is_homing() or r.backend.is_estop() or not r._home_ready():
            return False, "Robot chưa sẵn sàng: đang HOME / E-STOP / chưa HOME — xử lý ở tab Robot."
        if not r.program_store.exists(prog):
            return False, (f"Chưa có '{prog}' (gán cho PCB {t}) — tạo ở tab Robot → Lập trình, hoặc gán chương "
                           f"trình khác ở tab Cài đặt → Quản lý chương trình robot.")
        try:
            r.executor.start(prog)
        except (ExecutorError, ProgramError, UartError) as e:
            self._set_pcb_row("robot", "KHÔNG CHẠY", "red", str(e)[:70])
            return False, f"Robot: {e}"
        self._sort_job = {"prog": prog, "type": t, "hid": hid, "manual": manual, "auto": auto}
        self._hist_update(hid, robot=f"đang chạy {prog}")
        self._set_pcb_row("robot", "ĐANG CHẠY", "blue", prog)
        self.log(f"Robot: START {prog} (PCB {t}{', chọn tay' if manual else ''}{', AUTO' if auto else ''}).", "OK")
        return True, ""

    def _poll_sort_job(self):
        """Theo dõi chương trình robot do nút 'Robot phân loại' khởi động (gọi trong _poll_devices)."""
        if not self._sort_job:
            return
        state = self.robot.executor.state
        if state in (ExecState.RUNNING, ExecState.PAUSED):
            return
        job = self._sort_job
        self._sort_job = None
        prog, t, hid = job["prog"], job["type"], job["hid"]
        if state == ExecState.COMPLETED:
            self.log(f"Robot: {prog} xong — PCB {t} đã vào khay.", "OK")
            self._hist_update(hid, robot=f"Khay {t.capitalize()}" + (" (chọn tay)" if job["manual"] else ""))
            self._set_pcb_row("robot", "XONG", "green", f"{prog} · đã vào khay {t}")
            if not job["auto"]:
                self._m_result = None
                self._hist_id = None
                self._refresh_type()
        else:
            why = self.robot.executor.error_message or state.value
            self.log(f"Robot: {prog} không hoàn thành ({why}).", "ERROR")
            self._set_pcb_row("robot", "DỪNG", "red", why[:70])
            self._hist_update(hid, robot=f"LỖI: {why}"[:300])
            if job["auto"]:
                self._auto_robot_err = f"{prog} không hoàn thành ({why})"

    def _hist_update(self, hid, **fields):
        """Cập nhật 1 dòng lịch sử (bỏ qua nếu PCB này không có dòng — vd chọn tay mà chưa kiểm tra)."""
        if not hid:
            return
        try:
            self.history.update(hid, **fields)
        except HistoryError as e:
            self.log(f"Lịch sử: {e}", "ERROR")

    def _build_current_pcb_card(self, parent):
        """2 ô ảnh ở trên (giãn theo thẻ): trái = Camera live (capture lặp lại), phải = ảnh kết quả inspect.
        Bên dưới là 3 trạng thái (Pi / ảnh / robot) xếp 1 hàng + Kết luận."""
        c = Card(parent, "PCB hiện tại", "🔍")
        b = c.body
        b.grid_columnconfigure(0, weight=1)
        b.grid_rowconfigure(0, weight=1)
        cams = ctk.CTkFrame(b, fg_color="transparent")
        cams.grid(row=0, column=0, sticky="nsew")
        cams.grid_rowconfigure(1, weight=1)
        self._cams = {}                           # "live" / "result" -> {canvas, img (PIL), photo (giữ tham chiếu cho Tk)}
        for col, (key, title) in enumerate((("live", "Camera live"), ("result", "Ảnh kết quả"))):
            cams.grid_columnconfigure(col, weight=1, uniform="cam")
            pad = (0, 4) if col == 0 else (4, 0)
            head = ctk.CTkFrame(cams, fg_color="transparent")
            head.grid(row=0, column=col, sticky="ew", padx=pad, pady=(0, 4))
            ctk.CTkLabel(head, text=title, font=(F, 12), text_color=DIM).pack(side="left")
            if key == "live":
                self.live_btn = ctk.CTkButton(head, text="▶ Live", width=74, height=24, font=(F, 11),
                                              command=self._toggle_live)
                self.live_btn.pack(side="right")
                self.live_info = ctk.CTkLabel(head, text="tắt", font=(F, 10), text_color=DISABLED)
                self.live_info.pack(side="right", padx=(0, 6))
            cv = tk.Canvas(cams, bg="#e2e8f0", highlightthickness=0, height=240)
            cv.grid(row=1, column=col, sticky="nsew", padx=pad)
            cv.bind("<Configure>", lambda e, k=key: self._draw_camera(k))
            self._cams[key] = {"canvas": cv, "img": None, "photo": None}
        self._live_on = False                     # Camera live đang bật
        self._live_wait = False                   # đang chờ 1 khung capture nền
        self._live_job = None                     # after() hẹn khung kế tiếp
        self._live_fail = 0                       # số lần capture lỗi liên tiếp
        self._live_times = []                     # thời điểm nhận 5 khung gần nhất (tính khung/s)

        info = ctk.CTkFrame(b, fg_color="transparent")
        info.grid(row=1, column=0, sticky="ew", pady=(12, 0))
        self.pcb_rows = {}
        rows = (("pi", "Kiểm tra (Raspberry Pi)", "CHƯA CÓ", "gray", "chưa có kết quả inspect"),
                ("img", "Ảnh camera", "CHƯA CÓ", "gray", "bấm Chụp ảnh hoặc kiểm tra PCB"),
                ("robot", "Robot phân loại", "CHỜ", "gray", "sẽ chạy chương trình theo kết quả"))
        for i, (key, name, val, kind, note) in enumerate(rows):
            info.grid_columnconfigure(i, weight=1, uniform="pcb")
            cell = ctk.CTkFrame(info, fg_color="transparent")
            cell.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 2 else 6))
            top = ctk.CTkFrame(cell, fg_color="transparent")
            top.pack(fill="x")
            ctk.CTkLabel(top, text=name, font=(F, 12), text_color=DIM, anchor="w").pack(side="left")
            p = pill(top, val, kind, width=96)
            p.pack(side="right")
            n = ctk.CTkLabel(cell, text=note, font=(F, 10), text_color=DISABLED, anchor="w", justify="left",
                             wraplength=220)
            n.pack(fill="x", pady=(2, 0))
            self.pcb_rows[key] = (p, n)
        res = ctk.CTkFrame(b, fg_color=INPUT, corner_radius=10)
        res.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ctk.CTkLabel(res, text="Kết luận", font=(FB, 18), text_color=DIM).pack(side="left", padx=16, pady=14)
        self.conclusion = ctk.CTkLabel(res, text="— chưa kiểm tra —", font=(FB, 32), text_color=DIM)
        self.conclusion.pack(side="right", padx=16, pady=14)
        return c

    def _set_pcb_row(self, key, text, kind, note=None):
        p, n = self.pcb_rows[key]
        bg, fg = PILL[kind]
        p.configure(text=text, fg_color=bg, text_color=fg)
        if note is not None:
            n.configure(text=note)

    def _show_camera_image(self, jpeg, target="result"):
        """Giải mã JPEG Pi gửi về và vẽ vào ô target ("live" | "result"). Trả về ảnh PIL, hoặc None nếu ảnh hỏng."""
        try:
            img = Image.open(io.BytesIO(jpeg))
            img.load()
        except Exception as e:  # noqa: BLE001 - ảnh hỏng: chỉ báo Log
            self.log(f"Pi: không giải mã được ảnh ({len(jpeg)} byte): {e}", "ERROR")
            return None
        self._cams[target]["img"] = img
        self._draw_camera(target)
        return img

    def _draw_camera(self, target):
        cam = self._cams[target]
        cv = cam["canvas"]
        if cam["img"] is None:
            self._draw_camera_placeholder(cv, "Bấm ▶ Live để xem camera" if target == "live"
                                          else "Ảnh Pi dùng để kết luận")
            return
        cv.delete("all")
        w, h = max(cv.winfo_width(), 50), max(cv.winfo_height(), 50)
        img = cam["img"]
        s = min(w / img.width, h / img.height)
        cam["photo"] = ImageTk.PhotoImage(img.resize((max(1, int(img.width * s)), max(1, int(img.height * s)))))
        cv.create_image(w / 2, h / 2, image=cam["photo"])

    # ---------------- Camera live: capture nền lặp lại (Pi không có stream, mỗi khung ~1–2 s) ----------------
    LIVE_GAP_MS = 200          # nghỉ giữa 2 khung
    LIVE_MAX_FAIL = 3          # lỗi liên tiếp bấy nhiêu lần thì tự dừng

    def _toggle_live(self):
        if self._live_on:
            self._stop_live("tắt")
            return
        if not self.pi.connected:
            self.log("Camera live: chưa kết nối Raspberry Pi (tab Cài đặt → Kết nối thiết bị → Raspberry Pi).", "WARN")
            return
        self._live_on, self._live_fail, self._live_times = True, 0, []
        self.live_btn.configure(text="■ Dừng")
        self.live_info.configure(text="đang chờ khung đầu...")
        self._live_tick()

    def _stop_live(self, why):
        self._live_on = False
        if self._live_job:
            self.after_cancel(self._live_job)
            self._live_job = None
        self.live_btn.configure(text="▶ Live")
        self.live_info.configure(text=why)

    def _live_tick(self):
        """Gửi 1 lệnh capture nền nếu được. Nhường Pi cho lệnh thật (inspect / capture tay) đang xếp hàng."""
        self._live_job = None
        if not self._live_on or self._live_wait:
            return
        if not self.pi.connected:
            self._stop_live("Pi mất kết nối")
            return
        if self.pi.busy():
            self._live_job = self.after(300, self._live_tick)
            return
        self._live_wait = True
        self.pi.request("capture", self._live_done, background=True)

    def _live_done(self, reply, img, rtt, err):
        self._live_wait = False
        if not self._live_on:
            return
        if err or not reply or reply.get("status") != "ok" or not img:
            self._live_fail += 1
            if self._live_fail >= self.LIVE_MAX_FAIL:
                why = err or (reply or {}).get("message", "không có ảnh")
                self._stop_live(f"dừng do lỗi {self._live_fail} lần")
                self.log(f"Camera live: tự dừng sau {self._live_fail} lần chụp lỗi liên tiếp — {why}", "ERROR")
                return
        elif self._show_camera_image(img, "live"):
            self._live_fail = 0
            self._live_times = (self._live_times + [time.monotonic()])[-5:]
            t = self._live_times
            fps = f"{(len(t) - 1) / (t[-1] - t[0]):.1f} khung/s · " if len(t) > 1 and t[-1] > t[0] else ""
            self.live_info.configure(text=f"{fps}{datetime.now():%H:%M:%S}")
        self._live_job = self.after(self.LIVE_GAP_MS, self._live_tick)

    def _build_stats_card(self, parent):
        """Thống kê HÔM NAY, đếm từ lịch sử PCB (core/history_store.py) — vẽ lại trong _refresh_stats."""
        c = Card(parent, "Thống kê hôm nay", "📊", right_text="chưa có PCB")
        self.stats_card = c
        b = c.body
        top = ctk.CTkFrame(b, fg_color="transparent")
        top.pack(fill="x")
        self.stat_total = ctk.CTkLabel(top, text="0", font=(FB, 28), text_color=TEXT)
        self.stat_total.pack(side="left")
        ctk.CTkLabel(top, text="  PCB đã kiểm tra", font=(F, 12), text_color=DIM).pack(side="left", pady=(12, 0))
        self.stat_pct = ctk.CTkLabel(top, text="— %", font=(FB, 20), text_color=DIM)
        self.stat_pct.pack(side="right", pady=(8, 0))

        # thanh tỉ lệ Đạt / Lỗi 1 / Lỗi 2
        self.stat_bar = ctk.CTkFrame(b, fg_color=INPUT, corner_radius=6, height=12)
        self.stat_bar.pack(fill="x", pady=(4, 8))
        self.stat_bar.pack_propagate(False)
        self.stat_segs = {}
        self.stat_counts = {}
        for key, name, col in (("ĐẠT", "Đạt", GREEN), ("LỖI 1", "Lỗi 1 — ngoại quan", AMBER),
                               ("LỖI 2", "Lỗi 2 — chức năng", RED)):
            self.stat_segs[key] = ctk.CTkFrame(self.stat_bar, fg_color=col, corner_radius=0, height=12)
            r = ctk.CTkFrame(b, fg_color="transparent")
            r.pack(fill="x", pady=0)
            ctk.CTkLabel(r, text="■", font=(F, 12), text_color=col).pack(side="left")
            ctk.CTkLabel(r, text=name, font=(F, 12), text_color=TEXT).pack(side="left", padx=(6, 0))
            self.stat_counts[key] = ctk.CTkLabel(r, text="0", font=(FB, 13), text_color=TEXT)
            self.stat_counts[key].pack(side="right")
        self.stat_avg = ctk.CTkLabel(b, text="", font=(F, 10), text_color=DISABLED)
        self.stat_avg.pack(anchor="w", pady=(6, 0))

        # ---- khay chứa (xếp chồng): THẬT — số khay đã xếp trong từng khay chứa, robot cộng Z theo số này ----
        ctk.CTkFrame(b, fg_color=BORDER, height=1).pack(fill="x", pady=(6, 2))
        hr = ctk.CTkFrame(b, fg_color="transparent")
        hr.pack(fill="x")
        ctk.CTkLabel(hr, text="Khay chứa (Stacking)", font=(FB, 11), text_color=DIM, height=20).pack(side="left")
        self.bin_note = ctk.CTkLabel(hr, text="", font=(FB, 10), text_color=AMBER_TEXT, height=20)
        self.bin_note.pack(side="right")
        self.bin_rows = {}
        for key in BINS:
            r = ctk.CTkFrame(b, fg_color="transparent")
            r.pack(fill="x", pady=1)
            ctk.CTkLabel(r, text="■", font=(F, 12), text_color={"DAT": GREEN, "LOI1": AMBER, "LOI2": RED}[key]
                         ).pack(side="left")
            ctk.CTkLabel(r, text=BIN_LABELS[key], font=(F, 12), text_color=TEXT).pack(side="left", padx=(6, 0))
            ctk.CTkButton(r, text="Đã thay khay", width=84, height=24, corner_radius=8, font=(FB, 10),
                          fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                          command=lambda k=key: self._replace_bin(k)).pack(side="right")
            ctk.CTkButton(r, text="Sửa", width=34, height=24, corner_radius=8, font=(FB, 10),
                          fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                          command=lambda k=key: self._edit_bin_count(k)).pack(side="right", padx=(0, 4))
            p = pill(r, "0/7", "gray", width=66, font_size=10)
            p.pack(side="right", padx=(0, 4))
            self.bin_rows[key] = p
        return c

    # ---------------- khay chứa (xếp chồng) ----------------
    def _refresh_bins(self):
        """Vẽ lại số khay ở tab Vận hành + ô cài đặt ở tab Cài đặt (gọi mỗi khi StackStore đổi)."""
        full = near = 0
        for key in BINS:
            d = self.stack.get(key)
            n, mx = d["count"], d["max"]
            if n >= mx:
                kind, text = "red", f"ĐẦY {n}/{mx}"
                full += 1
            elif n == mx - 1:
                kind, text = "amber", f"{n}/{mx} tầng"
                near += 1
            else:
                kind, text = BIN_KIND[key] if n else "gray", f"{n}/{mx} tầng"
            bg, fg = PILL[kind]
            self.bin_rows[key].configure(text=text, fg_color=bg, text_color=fg)
        self.bin_note.configure(text="⚠ có khay đầy — thay khay" if full else ("⚠ sắp đầy" if near else ""),
                                text_color=RED_TEXT if full else AMBER_TEXT)
        try:
            focused = self.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        for key, (e_layer, e_max) in getattr(self, "bin_entries", {}).items():
            d = self.stack.get(key)
            for e, val in ((e_layer, f"{d['layer_mm']:g}"), (e_max, str(d["max"]))):
                if focused is not e._entry:             # đang gõ thì không ghi đè
                    e.delete(0, "end")
                    e.insert(0, val)

    def _replace_bin(self, key):
        n = self.stack.get(key)["count"]
        self.stack.replace(key)
        self.log(f"{BIN_LABELS[key]}: đã thay khay chứa rỗng (trước đó có {n} khay) → robot xếp lại từ tầng 1.", "OK")

    def _edit_bin_count(self, key):
        d = self.stack.get(key)
        dialog = ctk.CTkInputDialog(title="Sửa số khay",
                                    text=f"{BIN_LABELS[key]}: số khay đang có trong khay chứa (0 – {d['max']}):")
        val = dialog.get_input()
        if val is None or not val.strip():
            return
        try:
            self.stack.set_count(key, int(val.strip()))
        except ValueError:
            self.log("Số khay phải là số nguyên.", "WARN")
            return
        except StackError as e:
            self.log(str(e), "WARN")
            return
        self.log(f"{BIN_LABELS[key]}: đặt số khay = {int(val.strip())}.", "OK")

    def _apply_bin_setting(self, key, what, entry):
        """Lưu ngay chiều cao 1 tầng / số tầng tối đa khi nhấn Enter hoặc rời ô nhập."""
        raw = entry.get().strip().replace(",", ".")
        d = self.stack.get(key)
        old = d["layer_mm"] if what == "layer" else d["max"]
        try:
            if what == "layer":
                if float(raw) == old:
                    return
                self.stack.set_layer(key, float(raw))
            else:
                if int(raw) == old:
                    return
                self.stack.set_max(key, int(raw))
        except (ValueError, StackError) as e:
            self.log(f"{BIN_LABELS[key]}: {e if isinstance(e, StackError) else 'giá trị không hợp lệ'}", "WARN")
            entry.delete(0, "end")
            entry.insert(0, f"{old:g}" if what == "layer" else str(old))
            return
        d = self.stack.get(key)
        self.log(f"{BIN_LABELS[key]}: chiều cao 1 tầng {d['layer_mm']:g} mm, tối đa {d['max']} tầng "
                 f"(tầng trên cùng: Z tầng 1 + {d['layer_mm'] * (d['max'] - 1):g} mm).", "OK")

    def _save_bin_settings(self):
        """Nút 'Lưu cài đặt' của thẻ Khay chứa: lưu mọi ô đang nhập (giống nhấn Enter từng ô)."""
        for key, (layer_entry, max_entry) in self.bin_entries.items():
            self._apply_bin_setting(key, "layer", layer_entry)
            self._apply_bin_setting(key, "max", max_entry)
        self.log("Khay chứa: đã lưu cài đặt (data/stack_state.json).", "OK")

    # ============================================================
    # Quản lý chương trình robot (tab Cài đặt)
    # ============================================================
    def _pm_busy(self):
        """Lý do không được đổi / tải lại / chạy chương trình lúc này (None = được)."""
        if self._auto_gen is not None:
            return "đang chạy AUTO — bấm STOP và chờ dừng hẳn"
        if self._sort_job or self.robot.executor.state in (ExecState.RUNNING, ExecState.PAUSED):
            return "robot đang chạy chương trình — đợi xong hoặc STOP"
        return None

    def _pm_refresh(self):
        """Vẽ lại ô gán chương trình + danh sách chương trình theo program_store của tab Robot."""
        store, points = self.robot.program_store, self.robot.point_store
        names = store.list_names()
        for t, m in self.pm_assign.items():
            cur = self._sort_program(t)
            m.configure(values=names or ["(chưa có)"], text_color=TEXT if cur in names else RED)
            m.set(cur if cur in names else f"⚠ {cur}")
        if self._pm_selected not in names:
            self._pm_selected = names[0] if names else None

        for w in self.pm_list.winfo_children():
            w.destroy()
        if not names:
            ctk.CTkLabel(self.pm_list, text="Chưa có chương trình nào — tạo ở tab Robot → Lập trình.",
                         font=(F, 11), text_color=DIM, wraplength=280).pack(pady=8)
            return
        for name in names:
            steps = store.get(name)["steps"]
            used = [label.split(" — ")[0].replace("PCB ", "") for t, label, _ in SORT_TYPES
                    if self._sort_program(t) == name]
            ok, missing = store.validate(name, points)
            note = f"{len(steps)} step · " + (", ".join(used).lower() if used else "chưa gán")
            if not steps:
                note += " · ⚠ trống"
            elif not ok:
                note += f" · ⚠ thiếu {len(set(missing))} Point"
            sel = name == self._pm_selected
            row = ctk.CTkFrame(self.pm_list, fg_color=ACCENT_SOFT if sel else "transparent", corner_radius=8)
            row.pack(fill="x", padx=2, pady=1)
            a = ctk.CTkLabel(row, text=name, font=(FB, 12), text_color=ACCENT_TEXT if sel else TEXT)
            a.pack(side="left", padx=8, pady=4)
            b = ctk.CTkLabel(row, text=note, font=(F, 10), text_color=RED if (not steps or not ok) else DIM)
            b.pack(side="right", padx=8)
            for w in (row, a, b):
                w.bind("<Button-1>", lambda _e, n=name: self._pm_select(n))
                w.bind("<Double-1>", lambda _e, n=name: (self._pm_select(n), self._pm_show_steps()))

    def _pm_select(self, name):
        if name != self._pm_selected:
            self._pm_selected = name
            self._pm_refresh()

    def _pm_assign(self, t, name):
        """Chọn chương trình cho loại PCB t: lưu ngay vào master_settings.json."""
        old = self._sort_program(t)
        if name == "(chưa có)" or name == old:
            self._pm_refresh()
            return
        busy = self._pm_busy()
        if busy:
            self.log(f"Không đổi chương trình phân loại: {busy}.", "WARN")
            self._pm_refresh()
            return
        self.settings["sort_programs"][t] = name
        self._save_settings()
        self.log(f"Robot: PCB {t} → {name} (trước: {old}).", "OK")
        self._pm_refresh()
        self._refresh_type()          # thẻ PCB hiện tại: "sẽ chạy ..."

    def _pm_open_folder(self):
        try:
            os.startfile(DATA_DIR)        # Windows Explorer
        except (OSError, AttributeError) as e:
            self.log(f"Không mở được thư mục {DATA_DIR}: {e}", "ERROR")

    def _pm_reload(self):
        """Đọc lại points.json + programs.json (vd sau khi lưu từ mô phỏng 3D) và vẽ lại tab Robot."""
        busy = self._pm_busy()
        if busy:
            self.log(f"Không tải lại chương trình: {busy}.", "WARN")
            return
        r = self.robot
        try:
            r.point_store.reload()
            r.program_store.reload()
        except (OSError, ValueError) as e:
            self.log(f"Không đọc được points.json / programs.json: {e}", "ERROR")
            return
        if r.selected_point and not r.point_store.exists(r.selected_point):
            r.selected_point = None
        if r.selected_program and r.program_store.exists(r.selected_program):
            r._select_program(r.selected_program)        # nạp lại mô tả + Step
        else:
            r.selected_program = None
            r.selected_step_index = None
            r._refresh_program_list()
            r._refresh_step_list()
        r._refresh_point_list()
        r._refresh_program_point_options()
        r._refresh_progress_display()
        self._pm_refresh()
        self._refresh_type()
        self.log(f"Đã tải lại: {len(r.program_store.list_names())} chương trình, "
                 f"{len(r.point_store.list_names())} Point.", "OK")

    def _pm_test_run(self):
        """Chạy THẬT chương trình đang chọn (không gắn với PCB / lịch sử), có hộp xác nhận."""
        name = self._pm_selected
        if not name:
            self.log("Chưa chọn chương trình để chạy thử.", "WARN")
            return
        busy = self._pm_busy()
        if busy:
            self.log(f"Không chạy thử: {busy}.", "WARN")
            return
        r = self.robot
        if not r._connected():
            self.log("Không chạy thử: robot chưa kết nối (tab Cài đặt → Kết nối thiết bị → Robot SCARA).", "WARN")
            return
        if r.backend.is_homing() or r.backend.is_estop() or not r._home_ready():
            self.log("Không chạy thử: robot đang HOME / E-STOP / chưa HOME — xử lý ở tab Robot.", "WARN")
            return
        steps = r.program_store.get(name)["steps"]
        msg = f"Robot sẽ chạy THẬT '{name}' ({len(steps)} step).\nKiểm tra không có người / vật cản trong vùng robot."
        bins = r.program_store.stack_bins(name)
        if bins:
            msg += ("\n\nChương trình có Step xếp chồng vào " + ", ".join(BIN_LABELS[b] for b in bins)
                    + ": số khay đếm sẽ tăng như khi xếp thật (sửa lại ở thẻ Khay chứa nếu cần).")
        if not messagebox.askyesno("Chạy thử chương trình", msg + "\n\nChạy?", parent=self):
            return
        try:
            r._select_program(name)              # tab Robot hiện đúng Step đang chạy
            r._program_just_completed = False
            r.executor.start(name)
        except (ExecutorError, ProgramError, UartError) as e:
            self.log(f"Robot: {e}", "ERROR")
            return
        self.log(f"Robot: chạy thử '{name}' — theo dõi / PAUSE / STOP ở tab Robot.", "OK")

    def _pm_show_steps(self):
        """Cửa sổ xem các Step của chương trình đang chọn (chỉ xem; sửa ở tab Robot → Lập trình)."""
        name = self._pm_selected
        if not name:
            self.log("Chưa chọn chương trình để xem.", "WARN")
            return
        store, points = self.robot.program_store, self.robot.point_store
        prog = store.get(name)
        old = getattr(self, "_pm_win", None)
        if old is not None and old.winfo_exists():
            old.destroy()
        win = self._pm_win = ctk.CTkToplevel(self, fg_color=BG)
        win.title(f"Step — {name}")
        win.geometry("560x520")
        win.transient(self)
        head = ctk.CTkFrame(win, fg_color="transparent")
        head.pack(fill="x", padx=14, pady=(12, 6))
        ctk.CTkLabel(head, text=name, font=(FB, 16), text_color=TEXT).pack(anchor="w")
        used = [t for t, _, _ in SORT_TYPES if self._sort_program(t) == name]
        sub = f"{len(prog['steps'])} step · " + (f"gán cho PCB {', '.join(used)}" if used else "chưa gán loại PCB nào")
        if prog["description"]:
            sub += f" · {prog['description']}"
        ctk.CTkLabel(head, text=sub, font=(F, 11), text_color=DIM, wraplength=520, justify="left").pack(anchor="w")
        lst = ctk.CTkScrollableFrame(win, fg_color=PANEL, corner_radius=10)
        lst.pack(fill="both", expand=True, padx=14)
        if not prog["steps"]:
            ctk.CTkLabel(lst, text="Chương trình chưa có Step nào.", font=(F, 12), text_color=DIM).pack(pady=10)
        for i, step in enumerate(prog["steps"]):
            row = ctk.CTkFrame(lst, fg_color=INPUT if i % 2 else "transparent", corner_radius=6)
            row.pack(fill="x", pady=1)
            ctk.CTkLabel(row, text=f"{i + 1:>2}.", font=(FB, 12), text_color=DIM, width=30).pack(side="left", padx=(6, 0))
            ctk.CTkLabel(row, text=describe_step(step), font=(F, 12), text_color=TEXT).pack(side="left", padx=6, pady=3)
            if step["type"] == "MOVE":
                if points.exists(step["point"]):
                    p = points.get(step["point"])
                    detail, color = f"J1 {p['J1']:.1f}° · J2 {p['J2']:.1f}° · J3 {p['J3']:.1f}° · Z {p['Z']:.1f} mm", DIM
                else:
                    detail, color = "⚠ Point không tồn tại", RED
                ctk.CTkLabel(row, text=detail, font=(F, 10), text_color=color).pack(side="right", padx=8)
        ctk.CTkButton(win, text="Đóng", height=32, corner_radius=8, font=(FB, 12), fg_color=BTN_SOFT,
                      hover_color=BTN_SOFT_HOVER, text_color=TEXT, command=win.destroy).pack(pady=10)

    # ---------------- vẽ ----------------
    @staticmethod
    def _draw_camera_placeholder(cv, text="Ảnh camera (Raspberry Pi gửi về)"):
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        cv.create_rectangle(w * 0.15, h * 0.18, w * 0.85, h * 0.82, fill="#86efac", outline="#15803d", width=2)
        for k in range(6):
            yy = h * 0.28 + k * h * 0.09
            cv.create_line(w * 0.22, yy, w * 0.6, yy, fill="#15803d")
        cv.create_rectangle(w * 0.64, h * 0.3, w * 0.78, h * 0.5, fill="#1e293b", outline="")
        cv.create_text(w / 2, h - 10, text=text, fill=DIM, font=(F, 9))

    # ============================================================
    # TAB ROBOT
    # ============================================================
    def _build_robot_view(self):
        """Tab Robot = NGUYÊN GUI điều khiển robot (Vận hành / Lập trình / Giám sát / Settings), nhúng vào đây.
        Log của robot ghi chung vào Log của master (có tiền tố "Robot:")."""
        v = ctk.CTkFrame(self.content, fg_color="transparent")
        self.robot = ScaraRobotPanel(v, embedded=True, log_sink=lambda msg, lvl: self.log(f"Robot: {msg}", lvl),
                                     stack_store=self.stack)
        self.robot.on_program_fail = self._dump_fault          # chương trình robot ERROR / STOPPED -> hộp đen
        self.robot.pack(fill="both", expand=True)
        return v

    # ============================================================
    # TAB LỊCH SỬ
    # ============================================================
    HIST_COLS = (("id", "Mã PCB", 70), ("time", "Thời gian", 80), ("visual", "Ngoại quan", 100),
                 ("function", "Chức năng", 100), ("result", "Kết luận", 80), ("total_ms", "Pi xử lý", 80),
                 ("robot", "Robot", 190), ("image", "Ảnh", 70), ("note", "Ghi chú", 260))
    HIST_FILTER = {"Tất cả": None, "Đạt": "ĐẠT", "Lỗi 1": "LỖI 1", "Lỗi 2": "LỖI 2"}

    def _build_history_view(self):
        """Lịch sử PCB THẬT (core/history_store.py): chọn ngày, lọc theo kết quả, bấm đúp 1 dòng để xem ảnh,
        Xuất CSV các dòng đang hiện."""
        v = ctk.CTkFrame(self.content, fg_color="transparent")
        v.grid_columnconfigure(0, weight=1)
        v.grid_rowconfigure(0, weight=1)
        c = Card(v, "Lịch sử PCB", "📋", right_text="")
        c.grid(row=0, column=0, sticky="nsew")
        self.hist_card = c
        self._hist_rows = []                      # các dòng đang hiện (sau khi lọc), cùng thứ tự với bảng

        tools = ctk.CTkFrame(c.body, fg_color="transparent")
        tools.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(tools, text="Ngày", font=(F, 12), text_color=DIM).pack(side="left")
        self.hist_day = ctk.CTkOptionMenu(tools, values=self.history.days(), width=130, height=30, corner_radius=8,
                                          fg_color=INPUT, button_color=BTN_SOFT, button_hover_color=BTN_SOFT_HOVER,
                                          text_color=TEXT, font=(F, 12), command=lambda _: self._refresh_history())
        self.hist_day.set(self.history.day)
        self.hist_day.pack(side="left", padx=(6, 12))
        self.hist_filter = ctk.CTkSegmentedButton(
            tools, values=list(self.HIST_FILTER), height=30, font=(FB, 11), fg_color=BTN_SOFT,
            selected_color=ACCENT_SOFT, selected_hover_color="#bfdbfe", unselected_color=BTN_SOFT,
            unselected_hover_color=BTN_SOFT_HOVER, text_color=ACCENT_TEXT,
            command=lambda _: self._refresh_history())
        self.hist_filter.set("Tất cả")
        self.hist_filter.pack(side="left")
        btn = dict(height=30, corner_radius=8, font=(FB, 11), fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER,
                   text_color=TEXT)
        ctk.CTkButton(tools, text="Xuất CSV", width=90, command=self._export_history, **btn).pack(side="right")
        ctk.CTkButton(tools, text="Mở thư mục", width=100, command=self._open_history_folder, **btn
                      ).pack(side="right", padx=(0, 6))
        ctk.CTkButton(tools, text="Xem ảnh", width=80, command=self._open_history_image, **btn
                      ).pack(side="right", padx=(0, 6))

        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Hist.Treeview", background=PANEL, fieldbackground=PANEL, foreground=TEXT, rowheight=28,
                     font=(F, 11), borderwidth=0)
        st.configure("Hist.Treeview.Heading", background=INPUT, foreground=DIM, font=(FB, 11), relief="flat",
                     borderwidth=0, padding=(6, 6))
        st.map("Hist.Treeview", background=[("selected", ACCENT_SOFT)], foreground=[("selected", ACCENT_TEXT)])
        st.map("Hist.Treeview.Heading", background=[("active", BTN_SOFT_HOVER)])
        box = ctk.CTkFrame(c.body, fg_color=PANEL)
        box.pack(fill="both", expand=True)
        tv = ttk.Treeview(box, style="Hist.Treeview", columns=[k for k, _, _ in self.HIST_COLS], show="headings",
                          selectmode="browse")
        for key, name, wdt in self.HIST_COLS:
            tv.heading(key, text=name, anchor="w")
            tv.column(key, width=wdt, minwidth=40, anchor="w", stretch=key == "note")
        sb = ctk.CTkScrollbar(box, command=tv.yview)
        tv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        tv.pack(side="left", fill="both", expand=True)
        tv.tag_configure("odd", background="#f8fafc")
        tv.tag_configure("ĐẠT", foreground=GREEN_TEXT)
        tv.tag_configure("LỖI 1", foreground=AMBER_TEXT)
        tv.tag_configure("LỖI 2", foreground=RED_TEXT)
        tv.bind("<Double-1>", lambda e: self._open_history_image())
        self.hist_tv = tv
        self.hist_empty = ctk.CTkLabel(c.body, text="", font=(F, 11), text_color=DISABLED)
        self.hist_empty.pack(anchor="w", pady=(6, 0))
        return v

    def _on_history_changed(self):
        self._refresh_stats()
        self._refresh_history()

    def _refresh_history(self):
        """Vẽ lại bảng lịch sử theo ngày + bộ lọc đang chọn (mới nhất ở trên)."""
        days = self.history.days()
        day = self.hist_day.get()
        if day not in days:
            day = self.history.day
        self.hist_day.configure(values=days)
        self.hist_day.set(day)
        try:
            rows = self.history.load_day(day)
        except HistoryError as e:
            self.log(f"Lịch sử: {e}", "ERROR")
            rows = []
        want = self.HIST_FILTER[self.hist_filter.get()]
        shown = [r for r in reversed(rows) if want is None or r["result"] == want]
        self._hist_rows = shown
        tv = self.hist_tv
        tv.delete(*tv.get_children())
        for i, r in enumerate(shown):
            src = r["source"] if r["source"] not in ("", "MANUAL") else ""
            vals = {**r, "id": f"#{r['id']}", "total_ms": f"{r['total_ms']} ms" if r["total_ms"] else "",
                    "image": " + ".join(t for t, c in (("NQ", "image"), ("CN", "image_func")) if r[c]), "robot": r["robot"] or "chưa xếp",
                    "note": " · ".join(x for x in (src, r["note"]) if x)}
            tags = (r["result"],) + (("odd",) if i % 2 else ())
            tv.insert("", "end", iid=str(i), values=[vals[k] for k, _, _ in self.HIST_COLS], tags=tags)
        self.hist_card.right_label.configure(text=f"{len(shown)}/{len(rows)} bản ghi · data/history/{day}.csv")
        if shown:
            empty = ""
        elif rows:
            empty = "Không có dòng nào khớp bộ lọc."
        else:
            empty = ("Chưa có PCB nào. Ở chế độ MANUAL bấm Kiểm tra PCB / Test chức năng — mỗi lần Raspberry Pi trả "
                     "kết quả sẽ thêm 1 dòng.")
        self.hist_empty.configure(text=empty)

    def _selected_history_row(self):
        sel = self.hist_tv.selection()
        return self._hist_rows[int(sel[0])] if sel else None

    def _open_history_image(self):
        r = self._selected_history_row()
        if r is None:
            self.log("Lịch sử: chọn 1 dòng trước (hoặc bấm đúp 1 dòng để xem ảnh).", "WARN")
            return
        imgs = self.history.image_paths(r)        # ảnh ngoại quan + ảnh chức năng (cái nào có thì mở)
        if not imgs:
            self.log(f"Lịch sử: PCB #{r['id']} ({r['date']}) không có ảnh.", "WARN")
            return
        for _, path in imgs:
            os.startfile(path)                    # mở bằng trình xem ảnh của Windows
        self.log(f"Lịch sử: mở ảnh PCB #{r['id']}: {', '.join(name for name, _ in imgs)}.")

    def _open_history_folder(self):
        os.makedirs(self.history.folder, exist_ok=True)
        os.startfile(self.history.folder)

    def _export_history(self):
        if not self._hist_rows:
            self.log("Lịch sử: không có dòng nào để xuất.", "WARN")
            return
        flt = self.hist_filter.get()
        name = f"lich_su_{self.hist_day.get()}" + ("" if flt == "Tất cả" else "_" + flt.replace(" ", "")) + ".csv"
        path = filedialog.asksaveasfilename(parent=self, title="Xuất lịch sử PCB", defaultextension=".csv",
                                            initialfile=name, filetypes=[("CSV (Excel)", "*.csv")])
        if not path:
            return
        try:
            HistoryStore.export(path, list(reversed(self._hist_rows)))
            self.log(f"Lịch sử: đã xuất {len(self._hist_rows)} dòng ra {path}.", "OK")
        except HistoryError as e:
            self.log(f"Lịch sử: {e}", "ERROR")

    def _refresh_stats(self):
        """Thẻ Thống kê hôm nay (tab Vận hành), đếm từ lịch sử."""
        st = self.history.stats()
        total = st["total"]
        self.stat_total.configure(text=str(total))
        pct = st["pass_pct"]
        if pct is None:
            self.stat_pct.configure(text="— %", text_color=DIM)
        else:
            self.stat_pct.configure(text=f"{pct:.1f} %", text_color=GREEN if pct >= 90 else AMBER if pct >= 70 else RED)
        x = 0.0
        for key, seg in self.stat_segs.items():
            n = st["counts"][key]
            self.stat_counts[key].configure(text=str(n))
            if n:
                seg.place(relx=x, rely=0, relwidth=n / total, relheight=1)
                x += n / total
            else:
                seg.place_forget()
        parts = []
        if st["avg_cycle_s"]:
            parts.append(f"Chu kỳ TB {st['avg_cycle_s']:.1f} s · ~{3600 / st['avg_cycle_s']:.0f} PCB/giờ")
        if st["avg_pi_ms"]:
            parts.append(f"Pi xử lý TB {st['avg_pi_ms']:.0f} ms")
        self.stat_avg.configure(text=" · ".join(parts) or "Chưa có số liệu thời gian")
        self.stats_card.right_label.configure(text=f"từ {st['first_time'][:5]}" if st["first_time"] else "chưa có PCB")

    # ============================================================
    # TAB CÀI ĐẶT
    # ============================================================
    def _build_settings_view(self):
        v = ctk.CTkFrame(self.content, fg_color="transparent")
        v.grid_columnconfigure((0, 1, 2), weight=1, uniform="s")
        v.grid_rowconfigure(0, weight=1)

        def section(parent, title):
            ctk.CTkLabel(parent, text=title, font=(FB, 11), text_color=DIM, anchor="w").pack(fill="x", pady=(10, 0))

        def choice(parent, label, values, value, refresh=None):
            """Ô chọn (cổng COM, baud...) thẳng cột với khối Robot SCARA; refresh: nút ⟳ quét lại cổng COM."""
            r = ctk.CTkFrame(parent, fg_color="transparent")
            r.pack(fill="x", pady=4)
            ctk.CTkLabel(r, text=label, font=(F, 12), text_color=TEXT).pack(side="left")
            if refresh:
                ctk.CTkButton(r, text="⟳", width=30, height=30, corner_radius=8, font=(F, 13), fg_color=BTN_SOFT,
                              hover_color=BTN_SOFT_HOVER, command=lambda: refresh(m)).pack(side="right")
            else:
                ctk.CTkFrame(r, fg_color="transparent", width=30, height=30).pack(side="right")
            m = ctk.CTkOptionMenu(r, values=values, width=150, height=30, corner_radius=8, fg_color=INPUT,
                                  button_color=BTN_SOFT, button_hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                                  font=(F, 12))
            m.set(value)
            m.pack(side="right", padx=(0, 4))
            return m

        conn = Card(v, "Kết nối thiết bị", "🔌")
        conn.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        # PLC nối với PC qua RS422 (cáp USB–RS422 → 1 cổng COM, KHÁC cổng COM của robot) — THẬT (ui/master_plc.py)
        self._build_plc_connection(conn.body)
        self._build_pi_connection(conn.body)              # THẬT: TCP tới Raspberry Pi (comm/pi_link.py)
        self.robot.build_connection_section(conn.body)     # THẬT: cổng COM + Connect STM32 (ui/settings_tab/connection.py)
        ctk.CTkButton(conn.body, text="Connect tất cả", height=32, corner_radius=8, font=(FB, 12),
                      fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER,
                      command=self._connect_all).pack(fill="x", pady=(14, 0))

        # ---- khay chứa (xếp chồng): THẬT — lưu ngay vào data/stack_state.json khi Enter / rời ô ----
        to = Card(v, "Khay chứa (Stacking)", "📦")
        to.grid(row=0, column=1, sticky="nsew", padx=6)
        head = ctk.CTkFrame(to.body, fg_color="transparent")
        head.pack(fill="x")
        head.grid_columnconfigure(0, weight=1)
        for col, text in ((1, "Cao 1 tầng (mm)"), (2, "Tối đa (tầng)")):
            ctk.CTkLabel(head, text=text, font=(F, 10), text_color=DIM, width=96).grid(row=0, column=col, padx=(4, 0))
        self.bin_entries = {}
        for key in BINS:
            r = ctk.CTkFrame(to.body, fg_color="transparent")
            r.pack(fill="x", pady=2)
            r.grid_columnconfigure(0, weight=1)
            pill(r, BIN_LABELS[key], BIN_KIND[key], width=110, font_size=10).grid(row=0, column=0, sticky="w")
            entries = []
            for col, what in ((1, "layer"), (2, "max")):
                e = ctk.CTkEntry(r, width=96, height=28, corner_radius=8, fg_color=INPUT, border_color=BORDER,
                                 text_color=TEXT, font=(F, 12), justify="center")
                e.grid(row=0, column=col, padx=(4, 0))
                for ev in ("<Return>", "<FocusOut>"):
                    e.bind(ev, lambda _e, k=key, w=what, en=e: self._apply_bin_setting(k, w, en))
                entries.append(e)
            self.bin_entries[key] = tuple(entries)
        ctk.CTkLabel(to.body, text="Teach Point đặt khay ở TẦNG 1 (khay chứa trống). Trong Program Editor, Step MOVE "
                                   "chọn 'Stack: Khay …' → robot tự cộng Z = cao 1 tầng × số khay đã có. Nhấn Enter "
                                   "để lưu. Số khay / 'Đã thay khay' ở tab Vận hành.",
                     font=(F, 10), text_color=DISABLED, wraplength=320, justify="left").pack(anchor="w", pady=(6, 0))

        ctk.CTkButton(to.body, text="💾  Lưu cài đặt", height=38, corner_radius=10, font=(FB, 13), fg_color=ACCENT,
                      hover_color=ACCENT_HOVER, command=self._save_bin_settings).pack(fill="x", side="bottom")

        # ---- quản lý chương trình robot: THẬT — đọc data/programs.json, gán chương trình cho từng loại PCB ----
        pg = Card(v, "Quản lý chương trình robot", "📝")
        pg.grid(row=0, column=2, sticky="nsew", padx=(6, 0))
        # thư mục dữ liệu robot (cố định = UI/data, dùng chung với tab Robot); 📁 mở bằng Explorer
        r = ctk.CTkFrame(pg.body, fg_color="transparent")
        r.pack(fill="x", pady=(0, 4))
        ctk.CTkLabel(r, text="Thư mục", font=(F, 12), text_color=TEXT).pack(side="left")
        ctk.CTkButton(r, text="📁", width=30, height=30, corner_radius=8, font=(F, 12), fg_color=BTN_SOFT,
                      hover_color=BTN_SOFT_HOVER, command=self._pm_open_folder).pack(side="right")
        e = ctk.CTkEntry(r, height=30, corner_radius=8, fg_color=INPUT, border_color=BORDER, text_color=DIM, font=(F, 11))
        e.insert(0, os.path.relpath(DATA_DIR, os.path.dirname(ROOT_DIR)))
        e.configure(state="disabled")
        e.pack(side="right", fill="x", expand=True, padx=(8, 4))

        # chương trình gán cho từng kết quả phân loại (lưu ngay khi chọn)
        section(pg.body, "Gán chương trình theo kết quả")
        self.pm_assign = {}
        for t, res, kind in SORT_TYPES:
            r = ctk.CTkFrame(pg.body, fg_color="transparent")
            r.pack(fill="x", pady=3)
            pill(r, res, kind, width=140).pack(side="left")
            m = ctk.CTkOptionMenu(r, values=["(chưa có)"], width=150, height=30, corner_radius=8, fg_color=INPUT,
                                  button_color=BTN_SOFT, button_hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                                  font=(F, 12), dynamic_resizing=False, command=lambda name, t=t: self._pm_assign(t, name))
            m.pack(side="right")
            self.pm_assign[t] = m

        # danh sách chương trình đang có (bấm 1 dòng để chọn cho Chạy thử / Xem step)
        section(pg.body, "Chương trình có trong thư mục")
        self.pm_list = ctk.CTkScrollableFrame(pg.body, fg_color=INPUT, corner_radius=10, height=150)
        self.pm_list.pack(fill="x", pady=(4, 0))
        btns = ctk.CTkFrame(pg.body, fg_color="transparent")
        btns.pack(fill="x", pady=(8, 0))
        btns.grid_columnconfigure((0, 1, 2), weight=1)
        for k, (text, col, hov, cmd) in enumerate((("⟳ Tải lại", BTN_SOFT, BTN_SOFT_HOVER, self._pm_reload),
                                                    ("▶ Chạy thử", ACCENT, ACCENT_HOVER, self._pm_test_run),
                                                    ("👁 Xem step", BTN_SOFT, BTN_SOFT_HOVER, self._pm_show_steps))):
            ctk.CTkButton(btns, text=text, height=32, corner_radius=8, font=(FB, 11), fg_color=col, hover_color=hov,
                          command=cmd).grid(row=0, column=k, sticky="ew", padx=(0 if k == 0 else 3, 0))
        ctk.CTkLabel(pg.body, text="Soạn / sửa chương trình và Teach điểm ở tab Robot. Sửa file bằng mô phỏng 3D "
                                   "thì bấm Tải lại. Chạy thử: robot chạy THẬT (cần Connect + HOME).",
                     font=(F, 10), text_color=DISABLED, wraplength=320, justify="left").pack(anchor="w", pady=(8, 0))
        self._pm_refresh()
        return v

    def _connect_all(self):
        if not self.plc.connected:
            self._plc_connect()
        if not self.pi.connected and not self.pi.busy():
            self._pi_toggle_connect()
        if not self.robot._connected():
            self.robot._connect_uart()

    # ---------------- Raspberry Pi: khối kết nối trong tab Cài đặt ----------------
    def _build_pi_connection(self, parent):
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(fill="x", pady=(12, 2))
        ctk.CTkLabel(r, text="Raspberry Pi · TCP/IP", font=(FB, 12), text_color=TEXT, anchor="w").pack(side="left")
        self.pi_pill = pill(r, "OFFLINE", "gray", font_size=10)
        self.pi_pill.pack(side="left", padx=(8, 0))
        self.pi_btn = ctk.CTkButton(r, text="Connect", width=96, height=28, corner_radius=8, font=(FB, 11),
                                    fg_color=ACCENT, hover_color=ACCENT_HOVER, command=self._pi_toggle_connect)
        self.pi_btn.pack(side="right")
        self.pi_ping_btn = ctk.CTkButton(r, text="Ping", width=52, height=28, corner_radius=8, font=(FB, 11),
                                         fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                                         command=self._pi_ping)
        self.pi_ping_btn.pack(side="right", padx=(0, 4))
        self.pi_entries = {}
        for key, label, value in (("host", "Địa chỉ IP", PI_HOST), ("port", "Cổng", str(PI_PORT))):
            row = ctk.CTkFrame(parent, fg_color="transparent")
            row.pack(fill="x", pady=4)
            ctk.CTkLabel(row, text=label, font=(F, 12), text_color=TEXT, anchor="w").pack(side="left")
            ctk.CTkFrame(row, fg_color="transparent", width=30, height=30).pack(side="right")   # thẳng cột ô COM
            e = ctk.CTkEntry(row, width=150, height=30, corner_radius=8, fg_color=INPUT, border_color=BORDER,
                             text_color=TEXT, font=(F, 12))
            e.insert(0, value)
            e.pack(side="right", padx=(0, 4))
            self.pi_entries[key] = e
        self._refresh_pi_ui()

    def _refresh_pi_ui(self):
        if not hasattr(self, "pi_btn"):
            return
        on, busy = self.pi.connected, self.pi.busy()
        if on:
            host, port = self.pi.peer
            self.pi_pill.configure(text=f"ONLINE · {host}", fg_color=PILL["green"][0], text_color=PILL["green"][1])
            self.pi_btn.configure(text="Disconnect", fg_color=BTN_SOFT, hover_color=BTN_SOFT_HOVER, text_color=TEXT)
        else:
            text = "ĐANG KẾT NỐI" if busy else "OFFLINE"
            kind = "amber" if busy else "gray"
            self.pi_pill.configure(text=text, fg_color=PILL[kind][0], text_color=PILL[kind][1])
            self.pi_btn.configure(text="Connect", fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#ffffff")
        self.pi_ping_btn.configure(state="normal" if on else "disabled")
        for e in self.pi_entries.values():
            e.configure(state="disabled" if on or busy else "normal")

    def _pi_toggle_connect(self):
        if self.pi.connected:
            self.pi.disconnect()
            return
        if self.pi.busy():
            self.log("Pi: đang kết nối, đợi một chút.", "WARN")
            return
        host = self.pi_entries["host"].get().strip()
        try:
            port = int(self.pi_entries["port"].get())
            if not host or not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            self.log("Pi: địa chỉ IP hoặc cổng không hợp lệ.", "ERROR")
            return
        self.log(f"Pi: đang kết nối {host}:{port}...")

        def done(ok, message):
            if not ok:
                self.log(f"Pi: {message}. Kiểm tra Pi đã chạy server, cùng mạng LAN, đúng IP / cổng, tường lửa.", "ERROR")
            self._refresh_pi_ui()
        self.pi.connect(host, port, done)
        self._refresh_pi_ui()

    def _pi_ping(self):
        def done(reply, img, rtt, err):
            ok = not err and reply and reply.get("status") == "ok"
            self.log(f"Pi: ping {'OK' if ok else 'LỖI'} — " + (f"khứ hồi {rtt:.0f} ms" if ok else str(err or reply)),
                     "OK" if ok else "ERROR")
        if self._pi_ready("Ping"):
            self.pi.request("ping", done)

    # ============================================================
    # LOG
    # ============================================================
    def _build_log(self):
        frame = ctk.CTkFrame(self, fg_color=PANEL, border_color=BORDER, border_width=1, corner_radius=14, height=104)
        frame.grid(row=2, column=0, sticky="ew", padx=16, pady=12)
        frame.grid_propagate(False)
        frame.grid_columnconfigure(0, weight=1)
        frame.grid_rowconfigure(1, weight=1)
        head = ctk.CTkFrame(frame, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=14, pady=(8, 0))
        ctk.CTkLabel(head, text="📜  Log", font=(FB, 12), text_color=TEXT).pack(side="left")
        ctk.CTkButton(head, text="Xóa", width=56, height=24, corner_radius=8, font=(F, 11), fg_color=BTN_SOFT,
                      hover_color=BTN_SOFT_HOVER, text_color=TEXT,
                      command=lambda: self.log_box.delete("1.0", "end")).pack(side="right")
        self.log_box = ctk.CTkTextbox(frame, fg_color=INPUT, text_color=TEXT, corner_radius=8,
                                      font=("Consolas", 11), wrap="none")
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=14, pady=(4, 10))
        for lvl, col in LOG_COLOR.items():
            self.log_box.tag_config(lvl, foreground=col)

    def log(self, msg, level="INFO"):
        self.runlog.write(level, msg)
        self.log_box.insert("end", f"{datetime.now():%H:%M:%S}  ")
        self.log_box.insert("end", f"[{level:<5}] ", level)
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
