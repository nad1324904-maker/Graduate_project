"""
master_plc.py — PLC THẬT trong app master (mixin của MasterApp, ui/master_app.py).

Kiểu "PC chỉ huy, PLC khóa an toàn" (PLC M1M2M3_FX0N_v13, địa chỉ ở ../PLC/dia_chi_v13.py):
  AUTO   chuỗi bước chạy trên luồng giao diện (generator, mỗi 50 ms bước 1 nhịp — không chặn cửa sổ):
         Start → cấp PCB (M16) → băng tới CB1 (M17) → Pi kiểm tra → hạ XL2 (M19) … → nâng XL2 + thả chặn (M20)
         → băng tới CB2 (M18, không chờ robot) → chờ robot xong PCB trước → robot gắp; CB2 tắt (PCB đã được nhấc) thì gửi M21 NGAY
         để PLC cho cấp PCB kế tiếp trong lúc robot còn đi thả khay (gối đầu). STOP = dừng sau PCB hiện tại (M11).
         Pi kiểm tra 2 lần: inspect stage=visual (PASS / FAIL1); ĐẠT mới hạ XL2 rồi stage=function (PASS / FAIL2).
         Pi lỗi / không chắc chắn / chưa kết nối: tạm dừng ở bước đó (băng đứng chờ), hiện nút "Kiểm tra lại" và
         nút chọn kết quả tay. Chưa kết nối robot: chờ người lấy PCB ở CB2.
  MANUAL thử tay M22 (băng, giữ nút), M23 (thả chặn), M24 (hạ XL2), M25 (cấp 1 PCB) — PLC chỉ nhận khi đang Dừng.
  An toàn PLC tự lo (E-Stop, nút Stop X5, băng quá giờ, mất nhịp PC). PLC báo E-Stop thì PC E-STOP luôn robot.
  RESET (tab Vận hành) = M13 cho PLC + RESET robot (có hộp xác nhận).
"""

import json
import os
import time

import customtkinter as ctk

import ui.master_app as M                       # màu / widget dùng chung (import vòng: chỉ dùng lúc chạy)
from comm.plc_link import PROGRAM, PlcError, PlcLink
from comm.uart_backend import list_available_ports
from core.history_store import HistoryError
from core.paths import DATA_DIR
from core.program_executor import ExecState

SETTINGS_FILE = os.path.join(DATA_DIR, "master_settings.json")   # cổng COM PLC (mỗi máy 1 khác)

AUTO_STEPS = ("Start — PLC vào Tự động", "Cấp PCB (step quay 1 vòng)", "Băng tải đưa PCB tới CB1",
              "Pi kiểm tra ngoại quan", "Hạ XL2 cấp nguồn PCB", "Pi kiểm tra chức năng", "Nâng XL2, thả chặn",
              "Băng tải đưa PCB tới CB2", "Chờ robot xong PCB trước", "Robot gắp PCB khỏi CB2", "Dừng cuối chu kỳ")
(S_START, S_FEED, S_B1, S_VIS, S_DOWN, S_FUNC, S_REL, S_B2, S_ROBOT_WAIT, S_PICK, S_STOP) = range(len(AUTO_STEPS))
PI_STAGE_CODES = {"visual": ("PASS", "FAIL1"), "function": ("PASS", "FAIL2")}
STAGE_TEXT = {"visual": "ngoại quan", "function": "chức năng"}
VISUAL_MAX_AGE_S = 290      # Pi dùng lại căn chỉnh của lần ngoại quan trong 300 s (ALIGNMENT_MAX_AGE_S), chừa 10 s
CODE_OF_TYPE = {"ĐẠT": "PASS", "LỖI 1": "FAIL1", "LỖI 2": "FAIL2"}

T_FEED, T_FLAG, T_BELT, T_CYL, T_ROBOT_PREV, T_ROBOT_PICK = 15, 5, 30, 5, 180, 90     # giây chờ tối đa


class AutoAbort(Exception):
    """Chuỗi AUTO dừng vì lỗi. pc_fault=True: lỗi phía PC (Pi / robot / quá giờ) -> báo PLC dừng (M15)."""

    def __init__(self, message, pc_fault=False):
        super().__init__(message)
        self.pc_fault = pc_fault


class PanelStop(Exception):
    """PLC về Dừng do nút Stop trên tủ (X5) — không phải lỗi."""


class PlcMixin:
    # ============================================================
    # Khởi tạo / cài đặt
    # ============================================================
    def _plc_init(self):
        self.plc = PlcLink()
        self.settings = self._load_settings()
        self._auto_gen = None                 # generator chuỗi AUTO đang chạy (None = không chạy)
        self._auto_step = None
        self._auto_step_t = 0.0
        self._auto_stop_req = False           # STOP app: dừng sau PCB hiện tại
        self._auto_entered = False            # chuỗi đã thấy PLC vào Tự động
        self._auto_stopping = False           # chuỗi đang chủ động đưa PLC về Dừng (M11)
        self._auto_pi = None                  # (code, info) kết quả Pi / chọn tay của bước đang chờ
        self._auto_ask = None                 # stage đang chờ "Kiểm tra lại" / chọn kết quả tay (None = không hỏi)
        self._auto_resend = False             # _wait_pi cần gửi (lại) lệnh inspect
        self._auto_pi_seq = 0                 # số lệnh inspect của AUTO (bỏ kết quả trễ của lệnh cũ)
        self._auto_count = 0
        self._auto_last_done = None           # thời điểm M21 trước (tính chu kỳ)
        self._auto_robot_err = None
        self._plc_prev = {}                   # bit lần đọc trước (bắt sườn E-Stop, Start trên tủ)
        self._plc_seen = -1                   # n_read đã vẽ
        self._plc_logged = {}                 # snapshot PLC đã ghi vào file log (so để ghi bit vừa đổi)
        self._man_pending = {}                # MANUAL: lệnh đang chờ PLC báo xong (xi lanh) -> callback
        self._belt_held = False               # MANUAL: đang giữ nút chạy băng tải

    def _load_settings(self):
        d = {"plc_port": ""}
        try:
            with open(SETTINGS_FILE, encoding="utf-8") as f:
                d.update(json.load(f))
        except (OSError, ValueError):
            pass
        return d

    def _save_settings(self):
        try:
            os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, ensure_ascii=False, indent=2)
        except OSError as e:
            self.log(f"Không lưu được {SETTINGS_FILE}: {e}", "ERROR")

    # ============================================================
    # Tab Cài đặt: khối kết nối PLC
    # ============================================================
    def _build_plc_connection(self, parent):
        r = ctk.CTkFrame(parent, fg_color="transparent")
        r.pack(fill="x", pady=(12, 2))
        ctk.CTkLabel(r, text="PLC FX0N · RS422", font=(M.FB, 12), text_color=M.TEXT, anchor="w").pack(side="left")
        self.plc_pill = M.pill(r, "OFFLINE", "gray", font_size=10)
        self.plc_pill.pack(side="left", padx=(8, 0))
        self.plc_btn = ctk.CTkButton(r, text="Connect", width=96, height=28, corner_radius=8, font=(M.FB, 11),
                                     fg_color=M.ACCENT, hover_color=M.ACCENT_HOVER, command=self._plc_toggle_connect)
        self.plc_btn.pack(side="right")

        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", pady=4)
        ctk.CTkLabel(row, text="Cổng COM", font=(M.F, 12), text_color=M.TEXT).pack(side="left")
        ctk.CTkButton(row, text="⟳", width=30, height=30, corner_radius=8, font=(M.F, 13), fg_color=M.BTN_SOFT,
                      hover_color=M.BTN_SOFT_HOVER, command=self._plc_refresh_ports).pack(side="right")
        ports = list_available_ports() or ["(không có cổng)"]
        self.plc_port_menu = ctk.CTkOptionMenu(row, values=ports, width=150, height=30, corner_radius=8,
                                               fg_color=M.INPUT, button_color=M.BTN_SOFT,
                                               button_hover_color=M.BTN_SOFT_HOVER, text_color=M.TEXT, font=(M.F, 12))
        self.plc_port_menu.set(self.settings["plc_port"] if self.settings["plc_port"] in ports else ports[0])
        self.plc_port_menu.pack(side="right", padx=(0, 4))
        ctk.CTkLabel(parent, text=f"9600 baud · 7E1 (cố định, cổng lập trình FX) · chương trình {PROGRAM}",
                     font=(M.F, 10), text_color=M.DISABLED, anchor="w").pack(fill="x")

    def _plc_refresh_ports(self):
        ports = list_available_ports() or ["(không có cổng)"]
        self.plc_port_menu.configure(values=ports)
        if self.plc_port_menu.get() not in ports:
            self.plc_port_menu.set(ports[0])
        self.log(f"PLC: đã quét lại cổng COM: {ports}")

    def _plc_toggle_connect(self):
        if self.plc.connected:
            self._plc_disconnect()
        else:
            self._plc_connect()

    def _plc_connect(self):
        port = self.plc_port_menu.get()
        if port.startswith("("):
            self.log("PLC: không có cổng COM nào.", "ERROR")
            return
        robot_port = getattr(getattr(self.robot, "backend", None), "port_name", None)
        if self.robot._connected() and robot_port == port:
            self.log(f"PLC: {port} đang dùng cho robot — chọn cổng của cáp RS422.", "ERROR")
            return
        self.plc_pill.configure(text="ĐANG KẾT NỐI", fg_color=M.PILL["amber"][0], text_color=M.PILL["amber"][1])
        self.update_idletasks()
        try:
            self.plc.connect(port)
        except PlcError as e:
            self.log(f"PLC: {e} (đóng GX Works / tool khác đang dùng cổng; kiểm tra cáp, nguồn PLC).", "ERROR")
            self._plc_refresh_conn_ui()
            return
        self.settings["plc_port"] = port
        self._save_settings()
        self._plc_seen = -1
        self.log(f"PLC: đã kết nối {port} (9600 7E1), nhịp M14 mỗi 1 s.", "OK")
        self._plc_refresh_conn_ui()

    def _plc_disconnect(self):
        if self._auto_gen:
            self.log("PLC: đang chạy AUTO — bấm STOP và chờ dừng hẳn rồi mới ngắt.", "WARN")
            return
        self.plc.disconnect()
        self.log("PLC: đã ngắt kết nối.")
        self._plc_refresh_conn_ui()
        self._plc_refresh_ui(force=True)

    def _plc_refresh_conn_ui(self):
        on = self.plc.connected
        kind, text = ("green", "ONLINE") if on else ("gray", "OFFLINE")
        if on and self.plc.error:
            kind, text = "red", "LỖI ĐỌC"
        self.plc_pill.configure(text=text, fg_color=M.PILL[kind][0], text_color=M.PILL[kind][1])
        self.plc_btn.configure(text="Disconnect" if on else "Connect",
                               fg_color=M.BTN_SOFT if on else M.ACCENT,
                               hover_color=M.BTN_SOFT_HOVER if on else M.ACCENT_HOVER,
                               text_color=M.TEXT if on else "#ffffff")
        self.plc_port_menu.configure(state="disabled" if on else "normal")

    # ============================================================
    # Poll (mỗi 50 ms, từ _poll_devices)
    # ============================================================
    def _plc_poll(self):
        for ev in self.plc.poll():
            if ev[0] == "log":
                self.log(ev[2], ev[1])
            elif ev[0] == "lost":
                self.log(f"PLC: {ev[1]} Kiểm tra cáp / nguồn PLC rồi Connect lại.", "ERROR")
                self.plc.disconnect(safe=False)
                self._plc_refresh_conn_ui()
        p = self.plc
        on = p.connected and bool(p.snap)
        if not on or p.n_read != self._plc_seen:
            self._plc_log_changes()          # ghi bit đổi TRƯỚC khi AUTO xử lý, để file log đúng thứ tự thời gian
        if on:
            # M10 (PC cho phép chạy): AUTO + (đang chạy, hoặc đủ điều kiện) — ở MANUAL M10 = 0 nên nút START trên tủ
            # không làm PLC vào Tự động
            plc_run = p.b("ST_AUTO") or p.b("ST_CYCLE_STOP")
            ready = (not p.b("FAULT") and not p.b("ESTOP_ACTIVE") and p.b("HOME_OK") and not p.b("HAS_PALLET"))
            p.enable = self.mode_seg.get() == "AUTO" and (plc_run or self._auto_gen is not None or ready)
            self._plc_edges()
        if self._auto_gen is not None:
            self._auto_tick()
        self._man_tick()
        if not on or p.n_read != self._plc_seen:
            self._plc_seen = p.n_read
            self._plc_refresh_ui()
        self._refresh_steps()

    def _plc_log_changes(self):
        """Ghi vào FILE log (không hiện Log) các bit / mã lỗi PLC vừa đổi, vd 'X_B2 1→0 · B2_SEEN 1→0' — để xem lại
        cảm biến có nhấp nháy không, PLC báo gì trước khi dừng."""
        snap = self.plc.snap if self.plc.connected else {}
        old = self._plc_logged
        if snap and not old:
            on = [k for k, v in snap.items() if k not in ("ERR_CODE", "ERR_SUB") and v]
            self.runlog.write("INFO", f"trạng thái đầu: D0={snap.get('ERR_CODE')} D1={snap.get('ERR_SUB')} · ON: "
                              + (", ".join(on) or "(không có)"), "PLC")
        elif snap:
            diff = [f"{k} {old.get(k, 0)}→{v}" for k, v in snap.items() if old.get(k, 0) != v]
            if diff:
                self.runlog.write("INFO", " · ".join(diff), "PLC")
        self._plc_logged = dict(snap)

    def _plc_edges(self):
        """Sườn lên: E-Stop (-> E-STOP robot), PLC vào Tự động do nút START trên tủ (-> chạy chuỗi AUTO)."""
        p, prev = self.plc, self._plc_prev
        if p.b("ESTOP_ACTIVE") and not prev.get("ESTOP_ACTIVE"):
            self.log("PLC: E-STOP trên tủ đang tác động.", "ERROR")
            if self.robot._connected() and not self.robot.backend.is_estop():
                self.robot._on_estop("nút E-Stop trên tủ điện (PLC)")
        if p.b("ST_AUTO") and not prev.get("ST_AUTO") and self._auto_gen is None and self.mode_seg.get() == "AUTO":
            self.log("START từ nút trên tủ (X1) → chạy chu trình AUTO.")
            self._auto_begin(from_panel=True)
        if p.b("STOPPED_BY_BUTTON") and not prev.get("STOPPED_BY_BUTTON"):
            self.log("PLC: dừng bằng nút STOP trên tủ (X5).", "WARN")
        self._plc_prev = dict(p.snap)

    # ============================================================
    # Hiển thị trạng thái PLC (tab Vận hành + header)
    # ============================================================
    def _plc_state(self):
        """(chữ, loại màu) của hệ thống cho header + thẻ Điều khiển."""
        p = self.plc
        if not p.connected:
            return "PLC CHƯA KẾT NỐI", "gray"
        if p.error or not p.snap:
            return "PLC KHÔNG TRẢ LỜI", "red"
        if p.b("ESTOP_ACTIVE"):
            return "E-STOP", "red"
        if p.b("FAULT"):
            return "LỖI PLC", "red"
        if p.b("RETRACTING"):
            return "RESET · THU XI LANH", "amber"
        if p.b("ST_AUTO"):
            return "AUTO · ĐANG CHẠY", "green"
        if p.b("ST_CYCLE_STOP"):
            return "DỪNG CUỐI CHU KỲ", "amber"
        return ("MANUAL" if self.mode_seg.get() == "MANUAL" else "AUTO · DỪNG"), "blue"

    def _plc_refresh_ui(self, force=False):
        p = self.plc
        on = p.connected and bool(p.snap)
        text, kind = self._plc_state()
        self.sys_badge.value.configure(text=text, text_color=M.PILL[kind][1] if kind != "gray" else M.DIM)
        self.dev_dots["PLC"].configure(text_color=(M.RED if p.error else M.GREEN) if p.connected else M.DISABLED)
        if p.connected and hasattr(self, "plc_pill"):
            self._plc_refresh_conn_ui()

        # E-STOP
        es = on and p.b("ESTOP_ACTIVE")
        self.estop_box.configure(fg_color=M.RED_SOFT if es else (M.GREEN_SOFT if on else M.INPUT))
        self.estop_lbl.configure(text="● ĐANG NHẤN" if es else ("● Bình thường" if on else "● —"),
                                 text_color=M.RED if es else (M.GREEN if on else M.DIM))
        # nút trên tủ + đèn tháp
        for key, pl in self.panel_pills.items():
            pressed = on and p.b(key)
            pl.configure(text=("● " if pressed else "○ ") + pl.cget("text")[2:],
                         fg_color=M.PILL["blue" if pressed else "gray"][0],
                         text_color=M.PILL["blue" if pressed else "gray"][1])
        lamps = [(n, c) for k, n, c in (("Y_LAMP_ERR", "ĐỎ — lỗi", M.RED), ("Y_LAMP_RUN", "XANH — đang chạy", M.GREEN),
                                         ("Y_LAMP_STOP", "VÀNG — dừng", M.AMBER)) if on and p.b(k)]
        self.lamp_lbl.configure(text="● " + " · ".join(n for n, _ in lamps) if lamps else "○ tắt",
                                text_color=lamps[0][1] if lamps else M.DIM)
        # lý do / lỗi / gợi ý
        self.auto_hint.configure(text=self._auto_hint_text())
        # nút
        running = self._auto_gen is not None
        self.mode_seg.configure(state="disabled" if running or (on and (p.b("ST_AUTO") or p.b("ST_CYCLE_STOP")))
                                else "normal")
        self.clear_pallet_btn.configure(state="normal" if on and p.b("HAS_PALLET") and p.b("ST_STOP")
                                        and not running else "disabled")
        self._refresh_manual_ui()

    def _auto_hint_text(self):
        p = self.plc
        if not p.connected:
            return "Kết nối PLC ở tab Cài đặt → Kết nối thiết bị → PLC FX0N."
        if p.error or not p.snap:
            return f"PLC không trả lời: {p.error or 'đang đọc...'}"
        if p.b("ESTOP_ACTIVE"):
            return "E-STOP đang nhấn: nhả nút E-Stop trên tủ rồi bấm RESET."
        if p.b("FAULT"):
            return f"Lỗi PLC: {p.error_text()}. Xử lý xong bấm RESET."
        if self._auto_gen is not None:
            s = AUTO_STEPS[self._auto_step] if self._auto_step is not None else "..."
            return f"Đang chạy PCB thứ {self._auto_count + 1}: {s}." + (" Sẽ dừng sau PCB này." if self._auto_stop_req
                                                                         else "")
        if self.mode_seg.get() == "AUTO":
            why = self._auto_start_block()
            return why or "Sẵn sàng: bấm START (trên app hoặc trên tủ)."
        return "MANUAL: thử từng bộ phận (PLC phải đang Dừng)."

    # ============================================================
    # AUTO: START / STOP / RESET
    # ============================================================
    def _auto_start_block(self):
        """Lý do chưa START được (None = được)."""
        p = self.plc
        if not p.connected or not p.snap:
            return "Chưa kết nối PLC."
        if self.mode_seg.get() != "AUTO":
            return "Chuyển sang AUTO trước."
        if self._auto_gen is not None:
            return "Đang chạy."
        if p.b("ESTOP_ACTIVE"):
            return "Đang E-STOP: nhả nút rồi RESET."
        if p.b("FAULT"):
            return f"PLC đang lỗi ({p.error_text()}): bấm RESET."
        if p.b("RETRACTING"):
            return "PLC đang đưa xi lanh về an toàn..."
        if not p.b("HOME_OK"):
            return "Chưa xác nhận gốc cấp phôi: chỉnh đĩa cấp về gốc rồi GIỮ nút RESET trên tủ 3 s."
        if p.b("HAS_PALLET"):
            return "Còn PCB trên băng: lấy ra rồi bấm 'Xóa cờ PCB trên băng'."
        if not p.b("ST_STOP"):
            return "PLC chưa về Dừng."
        r = self.robot
        if r._connected():
            if r.backend.is_estop() or r.backend.is_homing() or not r._home_ready():
                return "Robot chưa sẵn sàng (E-STOP / đang HOME / chưa HOME): xử lý ở tab Robot."
            if r.executor.state in (ExecState.RUNNING, ExecState.PAUSED) or self._sort_job:
                return "Robot đang chạy chương trình."
        return None

    def _auto_start(self):
        why = self._auto_start_block()
        if why:
            self.log(f"START bị chặn: {why}", "WARN")
            return
        self._auto_begin(from_panel=False)

    def _auto_begin(self, from_panel):
        if not self.pi.connected:
            self.log("AUTO: chưa kết nối Raspberry Pi — tới bước kiểm tra sẽ hiện nút chọn kết quả tay.", "WARN")
        if not self.robot._connected():
            self.log("AUTO: chưa kết nối robot — PCB tới CB2 thì chờ NGƯỜI lấy ra.", "WARN")
        self._auto_stop_req = self._auto_entered = self._auto_stopping = False
        self._auto_robot_err = None
        self._auto_count = 0
        self._auto_last_done = time.monotonic()
        self._auto_gen = self._auto_sequence(from_panel)
        self._auto_set_step(S_START)
        self.log("AUTO: START." + (" (nút trên tủ)" if from_panel else ""), "OK")

    def _auto_stop(self):
        if self._auto_gen is None:
            self.log("STOP: hệ thống không chạy AUTO.")
            return
        if not self._auto_stop_req:
            self._auto_stop_req = True
            self.log("STOP: sẽ dừng sau khi xong PCB hiện tại (dừng ngay: nút STOP trên tủ hoặc E-Stop).", "WARN")

    def _system_reset(self):
        """RESET tab Vận hành: M13 cho PLC (xóa lỗi; đang Dừng thì đưa xi lanh về an toàn) + RESET robot."""
        if self._auto_gen is not None:
            self.log("RESET: đang chạy AUTO — bấm STOP (hoặc STOP trên tủ) trước.", "WARN")
            return
        if self.plc.connected:
            self.plc.pulse("PC_RESET")
            for k in ("CONTACT_DOWN", "MAN_BELT", "MAN_STOPPER", "MAN_CONTACT"):
                self.plc.write(k, False)
            self.log("RESET: gửi M13 cho PLC (xóa lỗi nếu đã nhả E-Stop; đưa chặn RA, XL2 nâng).")
        else:
            self.log("RESET: chưa kết nối PLC — bỏ qua phần PLC.", "WARN")
        if self.robot._connected():
            self.robot._on_reset()                # có hộp xác nhận (RESET robot đặt lại encoder, phải HOME lại)

    def _clear_pallet_flag(self):
        p = self.plc
        if not (p.connected and p.b("HAS_PALLET") and p.b("ST_STOP")) or self._auto_gen is not None:
            return
        p.pulse("ROBOT_DONE")
        self.log("Đã xóa cờ PCB trên băng (M21) — nhớ lấy PCB ra khỏi băng trước.")

    # ============================================================
    # AUTO: chuỗi bước (generator, _auto_tick gọi next() mỗi 50 ms)
    # ============================================================
    def _auto_tick(self):
        try:
            next(self._auto_gen)
        except StopIteration:
            self._auto_finish()
        except PanelStop:
            self.log(f"AUTO: dừng bằng nút STOP trên tủ ở bước '{self._step_name()}'. PCB còn trên băng thì lấy ra "
                     "rồi bấm 'Xóa cờ PCB trên băng' trước khi START lại.", "WARN")
            self._dump_fault("AUTO dừng bằng nút STOP trên tủ")
            self._auto_cleanup(stop_robot=True, why="nút STOP trên tủ điện (AUTO dừng)")
        except AutoAbort as e:
            self.log(f"AUTO dừng ở bước '{self._step_name()}': {e}", "ERROR")
            self._dump_fault(f"AUTO dừng: {e}")
            if e.pc_fault and self.plc.connected:
                self.plc.pulse("PC_FAULT")        # M15: PLC dừng + báo lỗi D1 = 5
            self._auto_cleanup(stop_robot=True, why=f"AUTO dừng vì {e}")

    def _step_name(self):
        return AUTO_STEPS[self._auto_step] if self._auto_step is not None else "—"

    def _auto_finish(self):
        self.log(f"AUTO: đã dừng sau {self._auto_count} PCB.", "OK")
        self._auto_cleanup(stop_robot=False)

    def _auto_cleanup(self, stop_robot, why=""):
        self._auto_gen = None
        self._auto_step = None
        self._auto_ask_result(None)
        if self.plc.connected:
            self.plc.write("CONTACT_DOWN", False)
            self.plc.write("PC_STOP", False)
        if stop_robot and self._sort_job and self._sort_job.get("auto"):
            ex = self.robot.executor
            if ex.state in (ExecState.RUNNING, ExecState.PAUSED):
                ex.stop(why or "AUTO dừng")
        self._plc_refresh_ui()

    def _auto_set_step(self, step):
        if step != self._auto_step:
            self.runlog.write("INFO", f"PCB thứ {self._auto_count + 1}: bước '{AUTO_STEPS[step]}'", "AUTO")
            self._auto_step = step
            self._auto_step_t = time.monotonic()

    def _auto_check(self):
        p = self.plc
        if not p.connected:
            raise AutoAbort("mất kết nối PLC")
        if p.b("ESTOP_ACTIVE"):
            raise AutoAbort("E-STOP trên tủ")
        if p.b("FAULT"):
            raise AutoAbort(f"PLC báo lỗi: {p.error_text()}")
        if self._auto_entered and not self._auto_stopping and p.b("ST_STOP"):
            raise PanelStop()
        if self._auto_robot_err:
            raise AutoAbort(f"robot: {self._auto_robot_err}", pc_fault=True)

    def _wait(self, step, cond, timeout=None, ticket=0):
        """Chờ cond() đúng (chỉ xét snapshot đọc SAU lệnh có số vé ticket)."""
        self._auto_set_step(step)
        t0 = time.monotonic()
        while True:
            self._auto_check()
            if self.plc.fresh(ticket) and cond():
                return
            if timeout and time.monotonic() - t0 > timeout:
                raise AutoAbort(f"quá {timeout:.0f} s", pc_fault=True)
            yield

    def _wait_pi(self, step, stage):
        """Pi kiểm tra 1 lần (stage "visual" / "function"). Pi lỗi / không chắc chắn / chưa kết nối: KHÔNG dừng
        AUTO — tạm dừng ở bước này (băng đứng chờ), hiện nút "Kiểm tra lại" + chọn kết quả tay."""
        self._auto_set_step(step)
        self._auto_pi = None
        self._auto_resend = True
        while True:
            self._auto_check()
            if self._auto_pi is not None:
                code, info = self._auto_pi
                if code is not None:
                    break
                self._auto_pi = None
                self.log(f"AUTO: Pi kiểm tra {STAGE_TEXT[stage]} lỗi ({info}) — bấm 'Kiểm tra lại' hoặc chọn kết quả "
                         "tay; băng tải đang chờ.", "WARN")
                self._auto_ask_result(stage, f"Pi lỗi: {info}")
            if self._auto_resend:
                if self.pi.connected and not self.pi.busy():
                    self._auto_resend = False
                    self._auto_ask_result(None)
                    self._auto_pi_seq += 1
                    self._inspect(stage=stage, record=False,
                                  on_done=lambda c, i, n=self._auto_pi_seq: self._auto_pi_done(n, c, i))
                elif not self.pi.connected and self._auto_ask is None:
                    self._auto_ask_result(stage, "Chưa kết nối Raspberry Pi")
            yield
        self._auto_ask_result(None)
        return code, info

    def _auto_pi_done(self, seq, code, info):
        if seq == self._auto_pi_seq and self._auto_gen is not None:     # bỏ kết quả trễ của lệnh cũ / AUTO đã dừng
            self._auto_pi = (code, info)

    def _contact(self, step, down):
        p = self.plc
        if down:
            yield from self._wait(step, lambda: p.b("OK_CONTACT_DOWN"), T_FLAG)
            t = p.write("CONTACT_DOWN", True)
            yield from self._wait(step, lambda: p.b("CONTACT_IS_DOWN"), T_CYL, t)
        else:
            t = p.write("CONTACT_DOWN", False)
            yield from self._wait(step, lambda: p.b("CONTACT_UP"), T_CYL, t)

    def _auto_sequence(self, from_panel):
        p = self.plc
        if not from_panel:
            p.write("PC_STOP", False)
            p.enable = True
            t = p.pulse("PC_START")
        else:
            t = 0
        yield from self._wait(S_START, lambda: p.b("ST_AUTO"), 5, t)
        self._auto_entered = True
        self.log("AUTO: PLC vào Tự động, băng tải chạy.", "OK")
        while True:
            # ---- cấp PCB + băng tới CB1 ----
            t = p.pulse("FEED")
            yield from self._wait(S_FEED, lambda: p.b("HAS_PALLET"), T_FEED, t)
            yield from self._wait(S_B1, lambda: p.b("OK_BELT_B1"), T_FLAG)
            t = p.pulse("BELT_B1")
            yield from self._wait(S_B1, lambda: p.b("AT_B1"), T_BELT, t)
            t_pcb = time.monotonic()
            # ---- kiểm tra ----
            code, info = yield from self._wait_pi(S_VIS, "visual")
            infos = [info]
            if code == "PASS":
                yield from self._contact(S_DOWN, True)
                code, info = yield from self._wait_pi(S_FUNC, "function")
                infos.append(info)
                yield from self._contact(S_REL, False)
            else:
                self.log("AUTO: ngoại quan LỖI 1 → không cấp nguồn, cho PCB đi qua.", "WARN")
            hid = self._auto_record(code, infos, time.monotonic() - t_pcb)
            # ---- thả chặn, băng tới CB2 ngay (robot có thể còn chạy PCB trước — PLC v13 không ràng buộc M18
            #      theo robot), PCB tới CB2 rồi mới chờ robot xong PCB trước để gắp ----
            yield from self._wait(S_REL, lambda: p.b("OK_RETRACT"), T_FLAG)
            t = p.pulse("RETRACT")
            yield from self._wait(S_REL, lambda: p.b("RETRACTED"), T_CYL, t)
            yield from self._wait(S_B2, lambda: p.b("OK_BELT_B2"), T_FLAG)
            t = p.pulse("BELT_B2")
            yield from self._wait(S_B2, lambda: p.b("AT_B2"), T_BELT, t)
            yield from self._wait(S_ROBOT_WAIT, lambda: not self._sort_job, T_ROBOT_PREV)
            # ---- robot gắp; CB2 tắt (PCB đã nhấc) -> M21 ngay để PLC cho cấp PCB kế tiếp ----
            t_type = {"PASS": "ĐẠT", "FAIL1": "LỖI 1", "FAIL2": "LỖI 2"}[code]
            robot = self.robot._connected()
            if robot:
                ok, why = self._start_sort(t_type, hid, manual=False, auto=True)
                if not ok:
                    raise AutoAbort(f"robot không chạy được: {why}", pc_fault=True)
            else:
                self.log(f"AUTO: PCB {t_type} ở CB2 — robot chưa kết nối, chờ NGƯỜI lấy PCB ra.", "WARN")
            yield from self._wait(S_PICK, lambda: not p.b("B2_SEEN") and not p.b("AT_B2"),
                                  T_ROBOT_PICK if robot else None)
            t = p.pulse("ROBOT_DONE")
            if not robot:
                self._hist_update(hid, robot="người lấy ra (robot chưa kết nối)")
            yield from self._wait(S_PICK, lambda: not p.b("HAS_PALLET"), T_FLAG, t)
            now = time.monotonic()
            cycle = now - self._auto_last_done
            self._auto_last_done = now
            self._auto_count += 1
            self.cycle_badge.value.configure(text=f"{cycle:.1f} s")
            self._hist_update(hid, cycle_s=f"{cycle:.1f}")
            self.log(f"AUTO: xong PCB {self._auto_count} ({t_type}), chu kỳ {cycle:.1f} s.", "OK")
            if self._auto_stop_req:
                break
        # ---- dừng cuối chu kỳ: chờ robot xong rồi M11 ----
        yield from self._wait(S_STOP, lambda: not self._sort_job, T_ROBOT_PREV)
        self._auto_stopping = True
        t = p.write("PC_STOP", True)
        yield from self._wait(S_STOP, lambda: p.b("ST_STOP"), 10, t)
        p.write("PC_STOP", False)

    def _auto_record(self, code, infos, pcb_s):
        """Ghi lịch sử PCB vừa kiểm tra (AUTO); trả mã PCB. infos[0] = ngoại quan, infos[1] (nếu có) = chức năng:
        lưu đủ cả 2 ảnh."""
        img = infos[0].get("img")
        img_func = infos[1].get("img") if len(infos) > 1 else None
        pi_ms = sum(i["pi_ms"] for i in infos if isinstance(i.get("pi_ms"), (int, float))) or None
        total = sum(i.get("rtt", 0) for i in infos) or None
        notes = [i["note"] for i in infos if i.get("note")]
        if any(i.get("manual") for i in infos):
            notes.append("kết quả chọn tay")
        try:
            row = self.history.add(code, source="AUTO", pi_ms=pi_ms, total_ms=total, image=img,
                                   image_func=img_func, note=" · ".join(notes))
        except HistoryError as e:
            self.log(f"Lịch sử: {e}", "ERROR")
            return None
        text = {"PASS": "ĐẠT", "FAIL1": "LỖI 1", "FAIL2": "LỖI 2"}[code]
        kind = {"PASS": "green", "FAIL1": "amber", "FAIL2": "red"}[code]
        self.conclusion.configure(text=f"PCB {text}", text_color={"green": M.GREEN, "amber": M.AMBER, "red": M.RED}[kind])
        # Nguyên nhân: lỗi Pi gửi về; ĐẠT thì ghi cả 2 bước đã qua; có bước chọn tay thì nói rõ
        defects = [str(i["defect"]) for i in infos if i.get("defect")]
        detail = " · ".join(defects)
        if not detail and code == "PASS":
            detail = "ngoại quan đạt · LED đếm đúng 0 → 9" if len(infos) > 1 else "đạt"
        if any(i.get("manual") for i in infos):
            detail = " · ".join(filter(None, [detail, "có bước chọn kết quả tay"]))
        self._set_detail(detail)
        return row["id"]

    # ---- Pi lỗi / chưa có Pi: "Kiểm tra lại" hoặc chọn kết quả tay ----
    def _auto_ask_result(self, stage, reason=""):
        """Hiện hàng nút cho stage "visual" / "function" (chỉ bật nút kết quả hợp lệ của stage); None = ẩn."""
        self._auto_ask = stage
        if stage is None:
            self.result_row.pack_forget()
            return
        valid = PI_STAGE_CODES[stage]
        for code, b in self.result_btns.items():
            b.configure(state="normal" if code in valid else "disabled")
        self.result_lbl.configure(text=f"{reason}\nKiểm tra lại, hoặc chọn kết quả {STAGE_TEXT[stage].upper()}:")
        self.result_row.pack(fill="x", pady=(8, 0), before=self.auto_hint)

    def _auto_pick_result(self, code):
        if self._auto_gen is None or self._auto_ask is None or self._auto_pi is not None:
            return
        if code not in PI_STAGE_CODES[self._auto_ask]:
            return
        self.log(f"AUTO: kết quả {STAGE_TEXT[self._auto_ask]} chọn tay {code}.", "WARN")
        self._auto_pi = (code, {"manual": True, "note": ""})

    def _auto_retry_pi(self):
        if self._auto_gen is None or self._auto_ask is None:
            return
        if not self.pi.connected:
            self.log("Kiểm tra lại: chưa kết nối Raspberry Pi (tab Cài đặt) — hoặc chọn kết quả tay.", "WARN")
            return
        self.log(f"AUTO: gửi lại lệnh kiểm tra {STAGE_TEXT[self._auto_ask]} cho Pi.")
        self._auto_resend = True

    # ============================================================
    # Thẻ "Tiến trình chu kỳ"
    # ============================================================
    def _build_steps_card(self, parent):
        c = M.Card(parent, "Tiến trình chu kỳ", "🧭", right_text="AUTO")
        self.steps_card = c
        self.step_rows = []
        for i, s in enumerate(AUTO_STEPS):
            r = ctk.CTkFrame(c.body, fg_color="transparent", corner_radius=8)
            r.pack(fill="x", pady=0)
            mark = ctk.CTkLabel(r, text=str(i + 1), font=(M.FB, 11), text_color=M.DISABLED, width=22, height=18)
            mark.pack(side="left", padx=(6, 4))
            name = ctk.CTkLabel(r, text=s, font=(M.F, 11), text_color=M.DIM, anchor="w", height=18)
            name.pack(side="left")
            tm = ctk.CTkLabel(r, text="", font=(M.F, 10), text_color=M.ACCENT_TEXT)
            tm.pack(side="right", padx=8)
            self.step_rows.append((r, mark, name, tm))
        self._steps_drawn = (None, None)
        return c

    def _refresh_steps(self):
        cur = self._auto_step if self._auto_gen is not None else None
        el = int(time.monotonic() - self._auto_step_t) if cur is not None else None
        if (cur, el) == self._steps_drawn:
            return
        cur_prev = self._steps_drawn[0]
        self._steps_drawn = (cur, el)
        if cur != cur_prev:
            for i, (r, mark, name, tm) in enumerate(self.step_rows):
                now = i == cur
                done = cur is not None and i < cur
                r.configure(fg_color=M.ACCENT_SOFT if now else "transparent")
                mark.configure(text="✓" if done else ("▶" if now else str(i + 1)),
                               text_color=M.GREEN if done else (M.ACCENT if now else M.DISABLED))
                name.configure(font=(M.FB if now else M.F, 11),
                               text_color=M.ACCENT_TEXT if now else (M.TEXT if done else M.DIM))
                tm.configure(text="")
            self.steps_card.right_label.configure(
                text=f"PCB thứ {self._auto_count + 1}" if cur is not None else "AUTO · chưa chạy")
        if cur is not None:
            self.step_rows[cur][3].configure(text=f"{el} s")

    # ============================================================
    # MANUAL: thử từng bộ phận qua M22–M25 (PLC chỉ nhận khi đang Dừng, không lỗi)
    # ============================================================
    def _man_block(self):
        p = self.plc
        if not p.connected or not p.snap:
            return "Chưa kết nối PLC"
        if p.b("ESTOP_ACTIVE"):
            return "Đang E-STOP — nhả nút rồi RESET"
        if p.b("FAULT"):
            return f"PLC lỗi ({p.error_text()}) — bấm RESET"
        if not p.b("ST_STOP"):
            return "PLC không ở trạng thái Dừng"
        if p.b("RETRACTING"):
            return "PLC đang đưa xi lanh về an toàn"
        return None

    def _man_cmd(self, name, value, what):
        why = self._man_block()
        if why:
            self.log(f"{what}: không gửi — {why}.", "WARN")
            return None
        t = self.plc.write(name, value)
        self.log(f"{what} (gửi PLC {name} = {int(value)}).")
        return t

    def _belt(self, on):
        """Giữ nút = băng chạy (M22 = 1), thả = dừng. PLC khóa khi XL2 đang hạ."""
        if on and self.plc.b("MAN_CONTACT"):
            self.log("Băng tải: khóa — XL2 đang hạ, nâng XL2 trước.", "WARN")
            return
        if on and self.plc.b("B2_SEEN"):
            self.log("Băng tải: khóa — CB2 đang có PCB, lấy PCB ra trước.", "WARN")
            return
        if not on:
            if self.plc.connected and self.plc.b("MAN_BELT") or self._belt_held:
                self.plc.write("MAN_BELT", False)
                self.log("Băng tải: DỪNG (đã thả nút).", "OK")
            self._belt_held = False
            return
        if self._man_cmd("MAN_BELT", True, "Băng tải: CHẠY (đang giữ nút)") is not None:
            self._belt_held = True

    def _feed_one(self):
        if self.plc.b("Y_BELT") or self.plc.b("MAN_BELT"):
            self.log("Cấp 1 PCB: khóa — băng đang chạy.", "WARN")
            return
        if self.plc.b("FEED_BUSY"):
            self.log("Cấp 1 PCB: bộ cấp phôi đang bận.", "WARN")
            return
        self._man_cmd("MAN_FEED", True, "Cấp 1 PCB (step 1 vòng)")

    def _stop_all_manual(self):
        if self.plc.connected:
            for k in ("MAN_BELT", "MAN_STOPPER", "MAN_CONTACT"):
                self.plc.write(k, False)
        self._belt_held = False
        r = self.robot
        if r._connected() and r.executor.state in (ExecState.RUNNING, ExecState.PAUSED):
            r.executor.stop("nút 'Dừng tất cả' (MANUAL)")
        self.log("MANUAL: dừng băng tải, chặn RA, nâng XL2, dừng chương trình robot.", "WARN")

    def _cylinder(self, name, value, on_done=None):
        """Xi lanh 1 (chặn): '■ Chặn RA' / '↧ Thả' -> M23. Xi lanh 2 (cấp nguồn): '▲ Nâng' / '▼ Hạ' -> M24.
        Không có cảm biến hành trình: PLC báo 'đã ra / đã về / đã hạ / đã nâng' theo timer."""
        if name == "Xi lanh 1":
            release = value.startswith("↧")
            bit, what = "MAN_STOPPER", "Xi lanh chặn: " + ("THẢ" if release else "CHẶN RA")
            target, val = ("STOPPER_IN" if release else "STOPPER_OUT"), release
        else:
            down = value.startswith("▼")
            if down and self.plc.b("MAN_BELT"):
                self.log("XL2: khóa — đang giữ chạy băng tải.", "WARN")
                self._refresh_manual_ui(force=True)
                return
            bit, what = "MAN_CONTACT", "Xi lanh cấp nguồn: " + ("HẠ" if down else "NÂNG")
            target, val = ("CONTACT_LOW" if down else "CONTACT_UP"), down
        t = self._man_cmd(bit, val, what)
        if t is None:
            self._refresh_manual_ui(force=True)
            return
        self._man_pending[name] = (t, target, time.monotonic(), on_done, what)

    def _man_tick(self):
        """Chờ PLC báo xi lanh xong (theo timer hành trình) rồi gọi callback. Đang giữ nút băng tải mà CB2 thấy PCB thì
        tự nhả M22 (lớp phụ — PLC đọc mỗi 0,25 s nên dừng trễ hơn AUTO; ladder có ANI M209 thì PLC dừng ngay)."""
        if self._belt_held and self.plc.connected and self.plc.b("B2_SEEN"):
            self.plc.write("MAN_BELT", False)
            self._belt_held = False
            self.log("Băng tải: DỪNG — PCB đã tới CB2.", "OK")
        for name, (t, target, t0, cb, what) in list(self._man_pending.items()):
            if self.plc.fresh(t) and self.plc.b(target):
                del self._man_pending[name]
                self.log(f"{what}: PLC báo xong.", "OK")
                if cb:
                    cb()
            elif time.monotonic() - t0 > T_CYL or not self.plc.connected:
                del self._man_pending[name]
                self.log(f"{what}: PLC không báo xong sau {T_CYL} s (PLC không ở Dừng / bị khóa?).", "ERROR")

    def _func_test(self):
        """Test chức năng (stage=function): cần 'Kiểm tra PCB' (ngoại quan) ĐẠT trong 5 phút trước đó — Pi dùng lại
        căn chỉnh của lần ngoại quan. PLC hạ XL2 cấp nguồn (M24) → PLC báo đã hạ → Pi kiểm tra chức năng."""
        if not self._pi_ready("Test chức năng"):
            return
        lv = self._last_visual
        if lv is None or time.monotonic() - lv[0] > VISUAL_MAX_AGE_S:
            self.log("Test chức năng: bấm 'Kiểm tra PCB' (ngoại quan) trước — Pi cần lần ngoại quan trong 5 phút "
                     "để căn chỉnh.", "WARN")
            return
        if lv[1] != "PASS":
            self.log("Test chức năng: PCB này ngoại quan LỖI 1 — không cần test chức năng.", "WARN")
            return
        if not self.plc.connected:
            self.log("Test chức năng: chưa kết nối PLC — chỉ gửi lệnh kiểm tra cho Pi (XL2 không hạ).", "WARN")
            self._inspect(stage="function")
            return
        self.log("Test chức năng: PLC hạ XL2 để cấp nguồn cho PCB.")
        self._cylinder("Xi lanh 2", "▼ Hạ", on_done=lambda: self._inspect(stage="function"))

    def _refresh_manual_ui(self, force=False):
        p = self.plc
        on = p.connected and bool(p.snap)
        why = self._man_block()
        self.man_hint.configure(text=("⚠ " + why) if why else "PLC đang Dừng — thử từng bộ phận được.",
                                text_color=M.AMBER_TEXT if why else M.GREEN_TEXT)
        st = {
            "Xi lanh 1": ("● đang RA (chặn)", M.ACCENT) if p.b("STOPPER_OUT") else
                         (("● đã THẢ (về)", M.DIM) if p.b("STOPPER_IN") else ("● đang chạy hành trình...", M.AMBER)),
            "Xi lanh 2": ("● đã HẠ (cấp nguồn)", M.ACCENT) if p.b("CONTACT_LOW") else
                         (("● đã NÂNG", M.DIM) if p.b("CONTACT_UP") else ("● đang chạy hành trình...", M.AMBER)),
        }
        for name, lbl in self.cyl_state.items():
            text, col = st[name] if on else ("● —", M.DIM)
            lbl.configure(text=text, text_color=col)
        if on and (force or not self._man_pending):
            self.cyl_seg["Xi lanh 1"].set("↧ Thả" if p.b("MAN_STOPPER") else "■ Chặn RA")
            self.cyl_seg["Xi lanh 2"].set("▼ Hạ" if p.b("MAN_CONTACT") else "▲ Nâng")
        running = on and p.b("Y_BELT")
        self.belt_btn.configure(fg_color=M.GREEN if running else M.ACCENT,
                                text="⏵  Băng tải đang chạy..." if running else "⏵  Giữ để chạy băng tải")
