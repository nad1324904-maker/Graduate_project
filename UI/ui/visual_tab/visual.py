"""visual.py — Tab GIÁM SÁT: đồ thị bám quỹ đạo (PID) của 1 trục (đã bỏ hình robot 2D nhìn từ trên xuống).

Hiệu năng (máy yếu):
  - Vẽ bằng tk.Canvas (không dùng matplotlib), chỉ khi tab đang mở, 10 lần/giây (theo DISPLAY_EVERY trong ui/perf.py).
  - Telemetry T 50 Hz (SEL <trục>) GHI NGẦM LIÊN TỤC từ lúc kết nối, ở mọi tab: JOG ở tab Vận hành rồi sang đây vẫn thấy
    đủ đoạn vừa chạy (giữ 60 s gần nhất). Chỉ phần vẽ là chỉ chạy khi tab mở.
  - Đồ thị chỉ vẽ cửa sổ thời gian đang xem, tối đa ~600 điểm mỗi đường.
"""

import csv
import math
import os
import tkinter as tk
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk

from comm.errors import UartError
from core import robot_config
from core.paths import PID_DIR
from ui.theme import (
    AXES, COL_ACCENT, COL_ACCENT_HOVER, COL_AMBER, COL_BG, COL_BTN_DARK, COL_BTN_DARK_HOVER, COL_CANVAS, COL_GREEN,
    COL_GRID_MAJOR, COL_INPUT, COL_PANEL_BORDER, COL_PLOT_BAND, COL_TEXT, COL_TEXT_DIM, COL_TEXT_DISABLED,
    SEGMENTED_STYLE, UNITS
)
from ui.widgets import Card

FONT = ("Segoe UI", 9)
FONT_B = ("Segoe UI Semibold", 10)
PLOT_WINDOWS = {"5 s": 5.0, "10 s": 10.0, "30 s": 30.0}
JOG_STEPS = {"°": ("1", "5", "10", "30", "90"), "mm": ("1", "5", "10", "50")}   # bước JOG mini (tab Giám sát)
PID_KEYS = (("kp", "Kp"), ("ki", "Ki"), ("kd", "Kd"), ("deadband", "DB"))
MAX_PLOT_POINTS = 600


class VisualMixin:
    # ============================================================
    # Dựng giao diện
    # ============================================================
    def _build_visual_view(self):
        view = ctk.CTkFrame(self, fg_color=COL_BG, corner_radius=0)
        view.grid(row=1, column=0, sticky="nsew")
        view.grid_columnconfigure(0, weight=1)
        view.grid_rowconfigure(0, weight=1)
        self.visual_view = view

        self._trace_axis_choice = "J1"
        self._plot_frozen = None             # None = đang cập nhật; list = dữ liệu đã "dừng hình"
        self._visual_cfg = robot_config.get_default_config()

        self._build_plot_card(view).grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

    def _build_plot_card(self, parent):
        card = Card(parent, "ĐỒ THỊ BÁM QUỸ ĐẠO (PID)", "📈")
        body = card.body
        bar = ctk.CTkFrame(body, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 6))
        seg_kw = dict(height=28, font=("Segoe UI Semibold", 11), **SEGMENTED_STYLE)
        self.plot_axis_seg = ctk.CTkSegmentedButton(bar, values=list(AXES), command=self._on_trace_axis_change,
                                                    **seg_kw)
        self.plot_axis_seg.set(self._trace_axis_choice)
        self.plot_axis_seg.pack(side="left")
        self.plot_window_seg = ctk.CTkSegmentedButton(bar, values=list(PLOT_WINDOWS), **seg_kw)
        self.plot_window_seg.set("10 s")
        self.plot_window_seg.pack(side="left", padx=10)
        self.plot_csv_btn = ctk.CTkButton(bar, text="💾 Lưu CSV", width=92, height=28, corner_radius=8,
                                          fg_color=COL_BTN_DARK, hover_color=COL_BTN_DARK_HOVER,
                                          font=("Segoe UI", 11), command=self._on_export_trace_csv)
        self.plot_csv_btn.pack(side="right")
        self.plot_freeze_btn = ctk.CTkButton(bar, text="⏸ Dừng hình", width=100, height=28, corner_radius=8,
                                             fg_color=COL_BTN_DARK, hover_color=COL_BTN_DARK_HOVER,
                                             font=("Segoe UI", 11), command=self._on_toggle_plot_freeze)
        self.plot_freeze_btn.pack(side="right", padx=6)
        self._build_plot_tools(body)

        self.plot_canvas = tk.Canvas(body, bg=COL_CANVAS, highlightthickness=0, width=520, height=300)
        self.plot_canvas.pack(fill="both", expand=True)
        self.plot_stats = ctk.CTkLabel(body, text="", font=("Consolas", 11), text_color=COL_TEXT_DIM, anchor="w")
        self.plot_stats.pack(fill="x", pady=(6, 0))
        return card

    def _build_plot_tools(self, body):
        """Hàng công cụ test PID ngay trên đồ thị (khỏi đổi tab): JOG mini cho trục đang xem + ô PID + Apply."""
        tools = ctk.CTkFrame(body, fg_color=COL_INPUT, corner_radius=10)
        tools.pack(fill="x", pady=(0, 6))
        btn_kw = dict(height=28, corner_radius=8, fg_color=COL_BTN_DARK, hover_color=COL_BTN_DARK_HOVER,
                      font=("Segoe UI Semibold", 12))
        # ---- JOG mini: dùng đúng _on_jog_request của tab Vận hành (cùng kiểm tra an toàn) ----
        self.plot_jog_label = ctk.CTkLabel(tools, text="", font=("Segoe UI Semibold", 11), text_color=COL_TEXT)
        self.plot_jog_label.pack(side="left", padx=(10, 6), pady=6)
        ctk.CTkButton(tools, text="−", width=34, command=lambda: self._on_plot_jog(-1), **btn_kw).pack(side="left")
        self.plot_step_seg = ctk.CTkSegmentedButton(tools, values=list(JOG_STEPS["°"]), height=28,
                                                    font=("Segoe UI", 11), **SEGMENTED_STYLE)
        self.plot_step_seg.pack(side="left", padx=4)
        ctk.CTkButton(tools, text="+", width=34, command=lambda: self._on_plot_jog(+1), **btn_kw).pack(side="left")
        self.plot_step_unit = ctk.CTkLabel(tools, text="", font=("Segoe UI", 11), text_color=COL_TEXT_DIM)
        self.plot_step_unit.pack(side="left", padx=(4, 0))
        # ---- PID của trục đang xem: ghi vào ô PID tab Settings rồi gọi đúng nút Apply ở đó ----
        ctk.CTkButton(tools, text="✓ Apply PID", width=96, height=28, corner_radius=8, fg_color=COL_ACCENT,
                      hover_color=COL_ACCENT_HOVER, font=("Segoe UI Semibold", 11),
                      command=self._on_plot_apply_pid).pack(side="right", padx=(6, 10))
        self.plot_pid_entries = {}
        for key, label in reversed(PID_KEYS):
            e = ctk.CTkEntry(tools, width=58, height=28, justify="center", font=("Segoe UI", 11))
            e.pack(side="right", padx=(0, 6))
            ctk.CTkLabel(tools, text=label, font=("Segoe UI", 11), text_color=COL_TEXT_DIM).pack(side="right", padx=(6, 3))
            self.plot_pid_entries[key] = e
        self._refresh_plot_tools()

    def _refresh_plot_tools(self):
        """Đổi trục đang xem: nhãn JOG, bộ bước (° / mm), và nạp PID của trục đó vào các ô."""
        axis = self._trace_axis_choice
        unit = UNITS[axis]
        steps = JOG_STEPS["mm" if unit == "mm" else "°"]
        self.plot_jog_label.configure(text=f"JOG {axis}")
        self.plot_step_unit.configure(text=unit)
        self.plot_step_seg.configure(values=list(steps))
        if self.plot_step_seg.get() not in steps:
            self.plot_step_seg.set("10")
        values = self._pid_values(axis)
        for key, e in self.plot_pid_entries.items():
            e.delete(0, "end")
            e.insert(0, values.get(key, ""))

    def _pid_values(self, axis):
        """PID của trục (chuỗi): lấy từ ô PID tab Settings nếu đã dựng, không thì từ robot_config.json."""
        rows = getattr(self, "set_entries", {}).get("pid", {}).get(axis)
        if rows:
            return {key: rows[key].get().strip() for key, _ in PID_KEYS}
        try:
            pid = robot_config.load_config()["pid"][axis]
        except (robot_config.ConfigError, KeyError):
            return {}
        return {key: f"{pid[key]:g}" for key, _ in PID_KEYS if key in pid}

    def _on_plot_jog(self, direction):
        self._plot_frozen = None                     # đang "dừng hình" thì cho chạy lại để thấy chuyển động mới
        self.plot_freeze_btn.configure(text="⏸ Dừng hình")
        self._on_jog_request(self._trace_axis_choice, direction, float(self.plot_step_seg.get()))

    def _on_plot_apply_pid(self):
        axis = self._trace_axis_choice
        rows = getattr(self, "set_entries", {}).get("pid", {}).get(axis)
        if not rows:
            self._log("Apply PID: chưa dựng được bảng Settings.", "ERROR")
            return
        for key, label in PID_KEYS:
            text = self.plot_pid_entries[key].get().strip()
            try:
                float(text)
            except ValueError:
                self._log(f"Apply PID: {label} của {axis} = '{text}' không phải số.", "ERROR")
                return
            rows[key].delete(0, "end")
            rows[key].insert(0, text)
        self._log(f"Apply PID {axis}: " + ", ".join(f"{label} {self.plot_pid_entries[k].get().strip()}"
                                                    for k, label in PID_KEYS) + " (ghi vào Settings → Apply).")
        self._on_settings_apply()                    # kiểm tra hợp lệ, lưu robot_config.json, gửi xuống STM32

    # ============================================================
    # Mở / rời tab
    # ============================================================
    def _on_visual_show(self):
        try:
            self._visual_cfg = robot_config.load_config()
        except robot_config.ConfigError:
            self._visual_cfg = robot_config.get_default_config()
        self._set_trace(self._trace_axis_choice)
        self._refresh_plot_tools()               # PID có thể vừa sửa ở tab Settings
        self._refresh_visual()

    def _on_visual_hide(self):
        pass                                 # telemetry vẫn ghi ngầm (60 s gần nhất); chỉ ngừng vẽ

    def _set_trace(self, axis):
        if not self._connected():
            return
        try:
            self.backend.set_trace_axis(axis)
        except UartError as e:
            self._log(str(e), "ERROR")

    def _on_trace_axis_change(self, axis):
        self._trace_axis_choice = axis
        self._plot_frozen = None
        self.plot_freeze_btn.configure(text="⏸ Dừng hình")
        self._set_trace(axis)
        self._refresh_plot_tools()

    def _on_toggle_plot_freeze(self):
        if self._plot_frozen is None:
            self._plot_frozen = self._current_trace()[1]
            self.plot_freeze_btn.configure(text="▶ Tiếp tục")
        else:
            self._plot_frozen = None
            self.plot_freeze_btn.configure(text="⏸ Dừng hình")

    def _current_trace(self):
        if self._connected() and hasattr(self.backend, "get_trace"):
            return self.backend.get_trace()
        return None, []

    def _refresh_visual(self):
        """Gọi từ vòng _tick (10 lần/giây) khi tab Giám sát đang mở."""
        self._draw_plot()

    # ============================================================
    # Đồ thị bám quỹ đạo
    # ============================================================
    def _draw_plot(self):
        c = self.plot_canvas
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 80 or h < 80:
            return
        axis = self._trace_axis_choice
        unit = UNITS[axis]
        if not self._connected():
            c.create_text(w / 2, h / 2, text="Chưa kết nối STM32 — tab Cài đặt → Kết nối thiết bị → Robot SCARA → Connect.",
                          fill=COL_TEXT_DIM, font=FONT_B)
            self.plot_stats.configure(text="")
            return
        live_axis, data = self._current_trace()
        if self._plot_frozen is not None:
            data = self._plot_frozen
        elif live_axis != axis:
            data = []
        if len(data) < 2:
            c.create_text(w / 2, h / 2, text=f"Đang chờ dữ liệu telemetry của {axis} (50 Hz)...",
                          fill=COL_TEXT_DIM, font=FONT_B)
            self.plot_stats.configure(text="")
            return
        span = PLOT_WINDOWS.get(self.plot_window_seg.get(), 10.0)
        t_end = data[-1][0]
        data = [r for r in data if r[0] >= t_end - span]
        stride = max(1, len(data) // MAX_PLOT_POINTS)
        pts = data[::stride]
        if pts[-1] is not data[-1]:
            pts.append(data[-1])

        db_counts = float(self._visual_cfg["pid"][axis]["deadband"])
        db = db_counts / robot_config.counts_per_unit(axis, self._visual_cfg["encoder"][axis])

        left, right, gap = 64, 14, 26
        top_h = (h - 3 * gap) * 0.62
        bot_h = (h - 3 * gap) - top_h
        top = (gap, gap + top_h)
        bot = (2 * gap + top_h, 2 * gap + top_h + bot_h)

        def xt(t):
            return left + (t - (t_end - span)) / span * (w - left - right)

        # ---- Khung trên: vị trí đặt / thực / đích ----
        vals = [v for r in pts for v in (r[2], r[3])]
        self._plot_panel(c, xt, left, w - right, top, min(vals), max(vals), f"Vị trí {axis} ({unit})",
                         [(1, COL_TEXT_DISABLED, (2, 3), 1, "đích"), (2, COL_ACCENT, None, 2, "đặt (quỹ đạo)"),
                          (3, COL_GREEN, None, 2, "thực (encoder)")], pts, t_end, span)
        # ---- Khung dưới: sai số bám = đặt − thực, kèm vùng chết ----
        err = [(r[0], r[2] - r[3]) for r in pts]
        emax = max(abs(e) for _, e in err)
        lim = max(emax, db * 1.5, 1e-6)
        self._plot_panel(c, xt, left, w - right, bot, -lim, lim, f"Sai số bám = đặt − thực ({unit})",
                         [(1, COL_AMBER, None, 2, "sai số")], err, t_end, span, band=db)

        all_err = [r[2] - r[3] for r in data]
        rms = math.sqrt(sum(e * e for e in all_err) / len(all_err))
        self.plot_stats.configure(text=(
            f"{axis}  sai số hiện tại {all_err[-1]:+.4f}{unit}   |sai số| lớn nhất {max(abs(e) for e in all_err):.4f}{unit}"
            f"   RMS {rms:.4f}{unit}   vùng chết ±{db:.4f}{unit} ({db_counts:g} counts)"
            + ("   ⏸ ĐANG DỪNG HÌNH" if self._plot_frozen is not None else "")))

    def _plot_panel(self, c, xt, x0, x1, ybounds, vmin, vmax, title, series, rows, t_end, span, band=None):
        """Vẽ 1 khung đồ thị: lưới, nhãn trục, các đường. series = [(chỉ số cột, màu, dash, độ dày, chú thích)]."""
        y0, y1 = ybounds
        if vmax - vmin < 1e-9:
            vmin, vmax = vmin - 0.5, vmax + 0.5
        pad = (vmax - vmin) * 0.08
        vmin, vmax = vmin - pad, vmax + pad

        def yv(v):
            return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
        c.create_rectangle(x0, y0, x1, y1, outline=COL_PANEL_BORDER)
        if band:
            c.create_rectangle(x0, yv(band), x1, yv(-band), fill=COL_PLOT_BAND, outline="")
            c.create_text(x1 - 4, yv(band) - 2, text="vùng chết", fill=COL_TEXT_DISABLED, font=FONT, anchor="se")
        for k in range(5):                                         # lưới ngang + nhãn giá trị
            v = vmin + (vmax - vmin) * k / 4
            y = yv(v)
            c.create_line(x0, y, x1, y, fill=COL_GRID_MAJOR)
            c.create_text(x0 - 6, y, text=f"{v:.3f}" if abs(vmax - vmin) < 10 else f"{v:.1f}",
                          fill=COL_TEXT_DISABLED, font=FONT, anchor="e")
        tick = 1.0 if span <= 10 else 5.0                          # lưới dọc theo thời gian
        k = 0
        while k * tick <= span + 1e-9:
            x = xt(t_end - k * tick)
            c.create_line(x, y0, x, y1, fill=COL_GRID_MAJOR)
            c.create_text(x, y1 + 10, text="0" if k == 0 else f"-{k * tick:g}s", fill=COL_TEXT_DISABLED, font=FONT)
            k += 1
        c.create_text(x0 + 6, y0 + 4, text=title, fill=COL_TEXT, font=FONT_B, anchor="nw")
        lx = x1 - 8
        for col, color, dash, width, label in reversed(series):   # chú thích góc phải
            c.create_text(lx, y0 + 6, text=label, fill=color, font=FONT, anchor="ne")
            lx -= 7 * len(label) + 18
        for col, color, dash, width, _ in series:
            line = []
            for r in rows:
                line.extend((xt(r[0]), yv(r[col])))
            if len(line) >= 4:
                c.create_line(*line, fill=color, width=width, dash=dash)

    # ============================================================
    # Xuất CSV
    # ============================================================
    def _trace_file_name(self, axis):
        """Tên gợi ý: trace_J1_Kp4.2_Ki1.2_Kd0.01_DB10_<giờ>.csv — PID lấy từ robot_config.json (bộ đã Apply/Save)."""
        stamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        try:
            pid = robot_config.load_config()["pid"][axis]
            tag = "_".join(f"{label}{float(pid[key]):g}" for key, label in PID_KEYS)
        except (robot_config.ConfigError, KeyError, TypeError, ValueError):
            return f"trace_{axis}_{stamp}.csv"
        return f"trace_{axis}_{tag}_{stamp}.csv"

    def _on_export_trace_csv(self):
        axis, data = self._current_trace()
        if self._plot_frozen is not None:
            axis, data = self._trace_axis_choice, self._plot_frozen
        if not data:
            self._log("Chưa có dữ liệu đồ thị để lưu (cần kết nối và mở tab Giám sát).", "WARN")
            return
        unit = UNITS[axis]
        os.makedirs(PID_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(
            title="Lưu dữ liệu đồ thị", defaultextension=".csv", initialdir=PID_DIR,
            initialfile=self._trace_file_name(axis),
            filetypes=[("CSV", "*.csv")])
        if not path:
            return
        t0 = data[0][0]
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:      # utf-8-sig: Excel đọc đúng tiếng Việt
                wr = csv.writer(f)
                wr.writerow(["t (s)", f"dich ({unit})", f"dat ({unit})", f"thuc ({unit})", f"sai so ({unit})",
                             f"v dat ({unit}/s)", f"v thuc ({unit}/s)"])
                for t, goal, sp, pos, sv, v in data:
                    wr.writerow([f"{t - t0:.3f}", f"{goal:.5f}", f"{sp:.5f}", f"{pos:.5f}", f"{sp - pos:.5f}",
                                 f"{sv:.4f}", f"{v:.4f}"])
        except OSError as e:
            self._log(f"Không ghi được file CSV: {e}", "ERROR")
            return
        self._log(f"Đã lưu {len(data)} mẫu ({data[-1][0] - t0:.1f} s) của {axis} vào {os.path.basename(path)}.", "OK")
