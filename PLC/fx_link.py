"""
fx_link.py — Giao thức FX (cổng lập trình RS422) để PC đọc / ghi / ép bit PLC Mitsubishi FX0N (FX0 / FX1S / FX1N / FX2N
dùng chung bảng địa chỉ). Không phụ thuộc giao diện: plc_tool.py và plc_test_ui.py cùng dùng file này.
9600 baud, 7E1, khung STX ... ETX + tổng kiểm. PLC không cần viết code giao tiếp.
"""

import time

import serial


# ============================================================
# Giao thức FX (cổng lập trình) — FX0N / FX0 / FX1S / FX1N / FX2N dùng chung bảng địa chỉ dưới đây
# ============================================================
STX, ETX, ENQ, ACK, NAK = 0x02, 0x03, 0x05, 0x06, 0x15
BYTE_BASE = {"S": 0x0000, "X": 0x0080, "Y": 0x00A0, "T": 0x00C0, "M": 0x0100, "C": 0x01C0}   # lệnh đọc '0' / ghi '1'
M8000_BYTE_BASE = 0x01E0                                                                      # M8000..M8255
FORCE_BASE = {"S": 0x0000, "X": 0x0400, "Y": 0x0500, "T": 0x0600, "M": 0x0800, "C": 0x0E00}  # lệnh ép bit '7' / '8'
M8000_FORCE_BASE = 0x0F00
D_BASE, D8000_BASE = 0x1000, 0x0E00                                                           # D0.., D8000..
CTRL_NAMES = {STX: "<STX>", ETX: "<ETX>", ENQ: "<ENQ>", ACK: "<ACK>", NAK: "<NAK>"}


class FxError(Exception):
    """Lỗi giao tiếp / dữ liệu với PLC — giao diện bắt và ghi Log, không làm app chết."""


def parse_device(text):
    """'X10' -> ('X', 8) (X/Y bát phân), 'M100' -> ('M', 100), 'D8000' -> ('D', 8000)."""
    t = text.strip().upper()
    dev, num = t[:1], t[1:]
    if dev not in ("X", "Y", "M", "S", "T", "C", "D") or not num.isdigit():
        raise FxError(f"Tên thiết bị không hợp lệ: {text!r} (vd X0, Y3, M100, D10)")
    if dev in ("X", "Y"):
        if any(ch in "89" for ch in num):
            raise FxError(f"{dev} đánh số hệ BÁT PHÂN (chỉ có chữ số 0-7): {text!r}")
        return dev, int(num, 8)
    return dev, int(num)


def device_name(dev, idx):
    return f"{dev}{idx:o}" if dev in ("X", "Y") else f"{dev}{idx}"


def show_bytes(data):
    """Bytes -> chuỗi dễ đọc cho Log: ký tự điều khiển hiện bằng tên, vd <STX>00080 02<ETX>5A."""
    return "".join(CTRL_NAMES.get(b, chr(b) if 32 <= b < 127 else f"<{b:02X}>") for b in data)


def _checksum(body):
    return f"{sum(body) & 0xFF:02X}".encode("ascii")


def build_frame(cmd, payload=b""):
    """STX + lệnh + dữ liệu + ETX + tổng kiểm (2 ký tự hex = byte thấp của tổng các byte SAU STX, gồm cả ETX)."""
    body = cmd + payload + bytes([ETX])
    return bytes([STX]) + body + _checksum(body)


class FxLink:
    """Nói chuyện với FX0N qua cổng lập trình. Mọi hàm chặn (blocking) tối đa `timeout` giây — gọi từ luồng Worker."""

    def __init__(self, port, baud=9600, fmt="7E1", timeout=0.8, trace=None):
        bits = {"7": serial.SEVENBITS, "8": serial.EIGHTBITS}[fmt[0]]
        parity = {"E": serial.PARITY_EVEN, "O": serial.PARITY_ODD, "N": serial.PARITY_NONE}[fmt[1]]
        stop = serial.STOPBITS_TWO if fmt[2] == "2" else serial.STOPBITS_ONE
        try:
            self.ser = serial.Serial(port, baud, bytesize=bits, parity=parity, stopbits=stop, timeout=0.02)
        except serial.SerialException as e:
            raise FxError(f"Không mở được {port}: {e}")
        self.timeout = timeout
        self.trace_fn = trace or (lambda direction, data: None)
        self.quiet = False            # True khi Worker đang đọc giám sát: không ghi TX/RX vào Log cho đỡ ngập

    def trace(self, direction, data):
        if not self.quiet:
            self.trace_fn(direction, data)

    def close(self):
        try:
            self.ser.close()
        except serial.SerialException:
            pass

    # ---------- truyền / nhận ----------
    def _tx(self, data):
        self.ser.reset_input_buffer()
        try:
            self.ser.write(data)
        except serial.SerialException as e:
            raise FxError(f"Lỗi ghi cổng COM: {e}")
        self.trace("TX", data)

    def _rx(self, complete):
        """Đọc tới khi complete(buf) đúng hoặc hết thời gian."""
        buf, t_end = b"", time.time() + self.timeout
        while time.time() < t_end:
            try:
                buf += self.ser.read(64)
            except serial.SerialException as e:
                raise FxError(f"Lỗi đọc cổng COM: {e}")
            if complete(buf):
                self.trace("RX", buf)
                return buf
        if buf:
            self.trace("RX", buf)
        raise FxError("PLC không trả lời (kiểm tra cáp RS422, cổng COM, baud 9600 7E1, PLC đã cấp nguồn)."
                      if not buf else f"Phản hồi không đầy đủ: {show_bytes(buf)}")

    def _expect_ack(self):
        buf = self._rx(lambda b: ACK in b or NAK in b)
        if NAK in buf:
            raise FxError("PLC trả NAK (từ chối lệnh: sai địa chỉ / sai tổng kiểm / thiết bị không tồn tại).")

    # ---------- lệnh cơ bản ----------
    def enq(self):
        """Gửi ENQ, PLC sẵn sàng thì trả ACK — kiểm tra nhanh đường truyền."""
        self._tx(bytes([ENQ]))
        self._expect_ack()

    def read_bytes(self, addr, n):
        """Lệnh '0': đọc n byte từ địa chỉ addr."""
        self._tx(build_frame(b"0", f"{addr:04X}{n:02X}".encode("ascii")))

        def complete(b):
            if NAK in b[:1]:
                return True
            i = b.find(bytes([STX]))
            j = b.find(bytes([ETX]), i + 1) if i >= 0 else -1
            return j >= 0 and len(b) >= j + 3
        buf = self._rx(complete)
        if buf[:1] == bytes([NAK]):
            raise FxError(f"PLC trả NAK khi đọc địa chỉ {addr:04X}h.")
        i = buf.find(bytes([STX]))
        j = buf.find(bytes([ETX]), i + 1)
        if _checksum(buf[i + 1:j + 1]) != buf[j + 1:j + 3]:
            raise FxError(f"Sai tổng kiểm trong phản hồi: {show_bytes(buf)}")
        hexdata = buf[i + 1:j].decode("ascii", "replace")
        if len(hexdata) != 2 * n:
            raise FxError(f"Phản hồi có {len(hexdata) // 2} byte, cần {n}: {show_bytes(buf)}")
        try:
            return bytes.fromhex(hexdata)
        except ValueError:
            raise FxError(f"Dữ liệu không phải hex: {show_bytes(buf)}")

    def write_bytes(self, addr, data):
        """Lệnh '1': ghi các byte vào địa chỉ addr."""
        payload = f"{addr:04X}{len(data):02X}".encode("ascii") + data.hex().upper().encode("ascii")
        self._tx(build_frame(b"1", payload))
        self._expect_ack()

    def force(self, dev, idx, on):
        """Lệnh '7' (ép ON) / '8' (ép OFF) một bit. Địa chỉ gửi đảo byte: byte thấp trước."""
        if dev not in FORCE_BASE:
            raise FxError(f"Không ép bit được thiết bị {dev}.")
        base = M8000_FORCE_BASE + (idx - 8000) if dev == "M" and idx >= 8000 else FORCE_BASE[dev] + idx
        a = f"{base:04X}"
        self._tx(build_frame(b"7" if on else b"8", (a[2:] + a[:2]).encode("ascii")))
        self._expect_ack()

    # ---------- tiện ích ----------
    @staticmethod
    def _byte_addr(dev, idx):
        if dev == "M" and idx >= 8000:
            return M8000_BYTE_BASE + (idx - 8000) // 8, (idx - 8000) % 8
        if dev not in BYTE_BASE:
            raise FxError(f"{dev} không phải thiết bị bit.")
        return BYTE_BASE[dev] + idx // 8, idx % 8

    def read_bit(self, dev, idx):
        addr, bit = self._byte_addr(dev, idx)
        return (self.read_bytes(addr, 1)[0] >> bit) & 1

    def read_bits(self, dev, start, count):
        """Đọc count bit liên tiếp từ start (1 lần đọc) -> list 0/1."""
        a0, _ = self._byte_addr(dev, start)
        a1, _ = self._byte_addr(dev, start + count - 1)
        data = self.read_bytes(a0, a1 - a0 + 1)
        out = []
        for k in range(count):
            a, bit = self._byte_addr(dev, start + k)
            out.append((data[a - a0] >> bit) & 1)
        return out

    @staticmethod
    def _d_addr(n):
        return D8000_BASE + 2 * (n - 8000) if n >= 8000 else D_BASE + 2 * n

    def read_d(self, n):
        lo, hi = self.read_bytes(self._d_addr(n), 2)
        v = lo | (hi << 8)
        return v - 0x10000 if v >= 0x8000 else v

    def write_d(self, n, value):
        if not -32768 <= value <= 65535:
            raise FxError("Giá trị D phải trong -32768..65535 (16 bit).")
        v = value & 0xFFFF
        self.write_bytes(self._d_addr(n), bytes([v & 0xFF, v >> 8]))
