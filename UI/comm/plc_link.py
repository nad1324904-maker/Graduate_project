"""
plc_link.py — Giao tiếp PC ↔ PLC Mitsubishi FX0N (chương trình M1M2M3_FX0N_v12) cho app master.

Dùng lại file của người làm PLC trong thư mục ../PLC (không chép code):
  fx0n_pc.py      giao thức cổng lập trình FX (9600 7E1): FX, read_many, write_bit
  dia_chi_v12.py  bảng địa chỉ A (tên -> X/Y/M/D), D0_TEXT / D1_TEXT (mã lỗi)

Kiểu "PC chỉ huy, PLC khóa an toàn": PC ghi bit lệnh M10–M25, PLC tự kiểm điều kiện, tự xóa các bit xung
(M12, M13, M15, M16, M17, M18, M20, M21, M25). M11 (Stop cuối chu kỳ), M19 (hạ tiếp điểm), M22–M24 (thử tay)
là bit MỨC: PC tự tắt.

PlcLink chạy 1 luồng riêng giữ cổng COM:
  - đọc toàn bộ bit/thanh ghi cần dùng ~4 lần/giây -> snapshot (dict tên -> 0/1, D0/D1)
  - gửi nhịp M14 mỗi HEARTBEAT_S (PLC mất nhịp 5 s thì xóa M10 và báo lỗi D1 = 3)
  - giữ M10 (PC cho phép chạy) theo self.enable do app đặt
  - thực hiện lệnh ghi từ hàng đợi; mỗi lệnh có số vé (ticket): snapshot mang số vé đã ghi xong trước lúc đọc,
    nên app chờ "snapshot mới hơn lệnh" rồi mới xét kết quả (không đọc nhầm trạng thái cũ).
Mọi hàm public gọi từ luồng giao diện; không gọi Tk trong luồng nền.
"""

import os
import queue
import sys
import threading
import time

from core.paths import ROOT_DIR

PLC_DIR = os.path.join(os.path.dirname(ROOT_DIR), "PLC")
if PLC_DIR not in sys.path:
    sys.path.insert(0, PLC_DIR)
import fx0n_pc as FXP                                          # noqa: E402  (../PLC/fx0n_pc.py)
from dia_chi_v12 import A, D0_TEXT, D1_TEXT, PROGRAM          # noqa: E402  (../PLC/dia_chi_v12.py)

HEARTBEAT_S = 1.0           # nhịp M14 (PLC cho phép tới 5 s)
READ_PERIOD_S = 0.25        # chu kỳ đọc trạng thái
LOST_AFTER = 4              # đọc lỗi liên tiếp bao nhiêu lần thì coi là mất kết nối

# Tên (theo dia_chi_v12.A) cần đọc mỗi chu kỳ
READ_NAMES = (
    "X_ESTOP", "X_START", "X_RESET", "X_STOP", "X_B1", "X_B2",
    "Y_BELT", "Y_STOPPER", "Y_CONTACT", "Y_LAMP_STOP", "Y_LAMP_RUN", "Y_LAMP_ERR",
    "PC_ENABLE", "PC_STOP", "CONTACT_DOWN", "MAN_BELT", "MAN_STOPPER", "MAN_CONTACT",
    "FAULT", "ESTOP_ACTIVE", "READY", "RUNNING", "ST_STOP", "ST_AUTO", "ST_CYCLE_STOP", "HOME_OK", "FEED_READY",
    "FEED_BUSY", "STATION_BUSY", "HAS_PALLET", "RETRACTING", "STOPPED_BY_BUTTON", "BELT_RUNNING", "AT_B1", "AT_B2",
    "CONTACT_IS_DOWN", "RETRACTED", "OK_BELT_B1", "OK_BELT_B2", "OK_RETRACT", "OK_CONTACT_DOWN",
    "B1_SEEN", "B2_SEEN", "STOPPER_OUT", "STOPPER_IN", "CONTACT_LOW", "CONTACT_UP", "CFG_NO_HEARTBEAT",
)
READ_WORDS = ("ERR_CODE", "ERR_SUB")


class PlcError(Exception):
    """Lỗi kết nối / lệnh PLC — GUI bắt và báo Log."""


def error_text(d0, d1):
    """Diễn giải mã lỗi D0 / D1 của PLC v12."""
    if not d0:
        return ""
    t = D0_TEXT.get(d0, f"D0 = {d0}")
    if d0 == 2:
        t += " – " + D1_TEXT.get(d1, f"D1 = {d1}")
    return t


class PlcLink:
    def __init__(self, log=None):
        self.log = log or (lambda level, msg: None)
        self.port = None
        self.enable = False                 # app muốn M10 = ? (luồng nền tự ghi khi khác snapshot)
        self.snap = {}                      # tên -> 0/1 (+ "ERR_CODE", "ERR_SUB"); {} = chưa đọc được
        self.snap_ticket = 0                # số vé lệnh ghi đã xong TRƯỚC lần đọc tạo ra snap hiện tại
        self.n_read = 0
        self.error = None                   # lỗi đọc gần nhất (None = đang đọc tốt)
        self._fx = None
        self._jobs = queue.Queue()
        self._ticket = 0                    # số vé đã phát
        self._done_ticket = 0               # số vé đã ghi xong (luồng nền)
        self._stop = threading.Event()
        self._thread = None
        self._events = queue.Queue()        # ("log", level, msg) | ("lost", msg) -> app lấy trong poll()

    # ---------------- kết nối ----------------
    @property
    def connected(self):
        return self._thread is not None and self._thread.is_alive()

    def connect(self, port):
        """Mở cổng COM (9600 7E1) và thử đọc 1 lần; raise PlcError nếu không được."""
        self.disconnect()
        try:
            fx = FXP.FX(port, timeout=0.5)
        except Exception as e:  # noqa: BLE001 - serial.SerialException, ValueError...
            raise PlcError(f"Không mở được {port}: {e}") from e
        try:
            self._read_all(fx)
        except Exception as e:  # noqa: BLE001
            fx.close()
            raise PlcError(f"PLC không trả lời trên {port}: {e}") from e
        self._fx, self.port = fx, port
        self.error = None
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def disconnect(self, safe=True):
        """safe=True: trước khi đóng, tắt các bit mức (M10, M19, M22–M24) để PLC không báo mất nhịp / giữ lệnh."""
        if self._thread is None:
            return
        if safe and self.connected:
            done = threading.Event()

            def job(fx):
                for k in ("MAN_BELT", "MAN_STOPPER", "MAN_CONTACT", "CONTACT_DOWN", "PC_ENABLE"):
                    fx.write_bit(A[k], False)
                done.set()
            self.enable = False
            self._jobs.put((0, job))
            done.wait(2.0)
        self._stop.set()
        self._thread.join(timeout=2.0)
        self._thread = None
        self.snap = {}

    # ---------------- đọc / ghi (gọi từ giao diện) ----------------
    def b(self, name):
        """Bit theo tên trong dia_chi_v12 (vd "AT_B1") hoặc địa chỉ thô (vd "X11")."""
        return bool(self.snap.get(name, 0))

    def word(self, name):
        return int(self.snap.get(name, 0))

    def write(self, name, value):
        """Ghi 1 bit lệnh (tên trong A). Trả số vé: snapshot có snap_ticket >= vé là đã đọc SAU khi ghi."""
        addr = A[name]
        self._ticket += 1
        t = self._ticket
        self._jobs.put((t, lambda fx: fx.write_bit(addr, bool(value))))
        return t

    def pulse(self, name):
        """Bit xung: PC bật, PLC tự xóa sau khi nhận."""
        return self.write(name, True)

    def fresh(self, ticket):
        """Snapshot hiện tại đã được đọc sau khi lệnh có số vé này ghi xong."""
        return self.snap_ticket >= ticket

    def poll(self):
        """Gọi từ luồng giao diện: trả danh sách sự kiện [("log", level, msg) | ("lost", msg)]."""
        out = []
        while True:
            try:
                out.append(self._events.get_nowait())
            except queue.Empty:
                return out

    def error_text(self):
        return error_text(self.word("ERR_CODE"), self.word("ERR_SUB")) if self.b("FAULT") else ""

    # ---------------- luồng nền ----------------
    def _read_all(self, fx):
        addrs = [A[n] for n in READ_NAMES]
        vb, vw = FXP.read_many(fx, addrs, [A[w] for w in READ_WORDS])
        snap = {n: vb[A[n]] for n in READ_NAMES}
        for w in READ_WORDS:
            snap[w] = vw[A[w]]
        return snap

    def _loop(self):
        fx = self._fx
        t_hb = t_read = 0.0
        fails = 0
        while not self._stop.is_set():
            now = time.monotonic()
            try:
                while True:                                     # lệnh ghi trong hàng đợi
                    try:
                        ticket, job = self._jobs.get_nowait()
                    except queue.Empty:
                        break
                    try:
                        job(fx)
                    except Exception as e:  # noqa: BLE001
                        self._events.put(("log", "ERROR", f"PLC: ghi lệnh lỗi — {e}"))
                    if ticket:
                        self._done_ticket = max(self._done_ticket, ticket)
                    t_read = 0.0                                # vừa ghi: đọc lại ngay
                if now - t_hb >= HEARTBEAT_S:
                    fx.write_bit(A["HEARTBEAT"], True)
                    t_hb = now
                if now - t_read >= READ_PERIOD_S:
                    ticket = self._done_ticket
                    snap = self._read_all(fx)
                    if bool(snap["PC_ENABLE"]) != self.enable:  # giữ M10 theo ý app
                        fx.write_bit(A["PC_ENABLE"], self.enable)
                        snap["PC_ENABLE"] = int(self.enable)
                    self.snap, self.snap_ticket = snap, ticket
                    self.n_read += 1
                    t_read = time.monotonic()
                    if self.error:
                        self._events.put(("log", "OK", "PLC: đọc lại được."))
                    self.error, fails = None, 0
            except Exception as e:  # noqa: BLE001 - lỗi cổng / PLC không trả lời
                fails += 1
                self.error = str(e)
                if fails >= LOST_AFTER:
                    self._events.put(("lost", f"Mất liên lạc với PLC ({e})."))
                    break
                time.sleep(0.1)
            self._stop.wait(0.02)
        try:
            fx.close()
        except Exception:  # noqa: BLE001
            pass
        self._fx = None
