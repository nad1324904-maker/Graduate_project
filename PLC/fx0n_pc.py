"""
fx0n_pc.py - Doc/ghi bit cua PLC Mitsubishi FX0N-40MT qua cong lap trinh (day USB-SC09).

Giao thuc: giao thuc cong lap trinh FX (FX-232AW), ASCII, 9600 baud 7E1.
Khung lenh va dia chi lay theo thu vien ma nguon mo fxplc (Krystian Duzynski, giay phep MIT,
https://github.com/KrystianD/fxplc), doi chieu voi vi du Y23 cua industrialmonitordirect.com.
Da dung voi PLC FX0N-40MT that (chuong trinh M1M2M3_FX0N_v10 tro di) qua thu_bo_phan.py.

Cach dung (Command Prompt):
    pip install pyserial
    python fx0n_pc.py                 -> doc 1 lan (mac dinh COM5)
    python fx0n_pc.py --lap           -> doc lien tuc moi 1 s (Ctrl+C de dung)
    python fx0n_pc.py --ghi M10 1 --cho-phep-ghi   -> bat M10 (chi M/Y, can co --cho-phep-ghi)
    python fx0n_pc.py --lap --nhip --cho-phep-ghi  -> doc lien tuc va gui nhip M14 moi 1 s

Dia chi theo chuong trinh M1M2M3_FX0N_v13 (xem dia_chi_v13.py). Khi M10 = 1 (PC cho phep chay) ma PC
khong gui nhip M14 trong 5 s (T3) thi PLC xoa M10 va bao loi D0 = 2, D1 = 3 (mat nhip PC). Muon bat M10
bang dong lenh thi chay kem --lap --nhip, hoac ghi M404 = 1 (tat giam sat nhip, chi de thu, nho tra ve 0).

Luu y: GX Works2 phai ngat ket noi (dong cua so Online/Monitor) truoc khi chay,
vi moi luc chi mot phan mem dung duoc COM5.
"""
import argparse, binascii, struct, sys, time

STX, ETX, ACK, NAK = b"\x02", b"\x03", b"\x06", b"\x15"
CMD_READ, CMD_WRITE, CMD_FORCE_ON, CMD_FORCE_OFF = 0, 1, 7, 8

# Dia chi vung "anh bit" de doc (byte_goc, he so) va vung bit de ep ON/OFF
BIT_IMAGE = {"S": (0x0000, 8), "X": (0x0080, 10), "Y": (0x00A0, 10), "T": (0x00C0, 8), "M": (0x0100, 8)}
FORCE_BITS = {"S": (0x0000, 8), "X": (0x0400, 10), "Y": (0x0500, 10), "T": (0x0600, 8), "M": (0x0800, 8)}
DATA = {"T": 0x0800, "C": 0x0A00, "D": 0x1000}

# Bien can xem (dia chi theo chuong trinh M1M2M3_FX0N_v13, xem dia_chi_v13.py)
# PC->PLC M10-M25, PLC->PC M30-M52 lien nhau: doc ca khoi trong 1 lenh.
DEFAULT_BITS = ["X0", "X1", "X2", "X4", "X5", "X11",          # X3, X13: du phong o v10
                "Y0", "Y1", "Y2", "Y3", "Y4", "Y5", "Y6", "Y7",
                "M10", "M11",
                "M30", "M31", "M32", "M33", "M34", "M35", "M36", "M37", "M38", "M39", "M40", "M41", "M42", "M43",
                "M44", "M45", "M46", "M47", "M48", "M384", "M404"]
DEFAULT_WORDS = ["D0", "D1", "D2", "D3"]
WRITABLE = ("M", "Y")
HEARTBEAT_BIT, HEARTBEAT_S = "M14", 1.0   # PLC v10: mat nhip sau 5 s (T3)


def checksum(payload: bytes) -> bytes:
    """Tong cac byte (sau STX, ke ca ETX), lay 2 ky tu hex cuoi."""
    return f"{sum(payload) & 0xFF:02X}".encode("ascii")


def build_frame(cmd: int, data: bytes) -> bytes:
    payload = bytes([ord("0") + cmd]) + binascii.hexlify(data).upper()
    return STX + payload + ETX + checksum(payload + ETX)


def parse_name(name: str):
    t, n = name[0].upper(), name[1:]
    if t in "XY":                      # X/Y danh so bat phan
        if any(c in "89" for c in n):
            raise ValueError(f"{name}: X/Y la so bat phan, khong co chu so 8, 9")
    return t, int(n)


def bit_image_addr(name: str):
    t, num = parse_name(name)
    base, den = BIT_IMAGE[t]
    return base + num // den, num % den


def force_addr(name: str) -> int:
    t, num = parse_name(name)
    base, den = FORCE_BITS[t]
    return base + num // den * 8 + num % den


class FX:
    def __init__(self, port: str, timeout: float = 1.0):
        import serial
        self.s = serial.Serial(port=port, baudrate=9600, bytesize=serial.SEVENBITS,
                               parity=serial.PARITY_EVEN, stopbits=serial.STOPBITS_ONE,
                               timeout=timeout, write_timeout=timeout)

    def close(self):
        self.s.close()

    def _cmd(self, cmd: int, data: bytes) -> bytes:
        self.s.reset_input_buffer()
        self.s.write(build_frame(cmd, data))
        code = self.s.read(1)
        if code == ACK:
            return b""
        if code == NAK:
            raise RuntimeError("PLC tra NAK (khong chap nhan lenh)")
        if code != STX:
            raise TimeoutError("Khong co tra loi tu PLC (kiem tra COM, day, nguon PLC, GX Works2 da ngat chua)")
        data_hex = b""
        while True:
            c = self.s.read(1)
            if not c:
                raise TimeoutError("Tra loi bi cat giua chung")
            if c == ETX:
                break
            data_hex += c
        cs = self.s.read(2)
        if cs != checksum(data_hex + ETX):
            raise ValueError("Sai checksum o tra loi")
        return binascii.unhexlify(data_hex)

    def read_bytes(self, addr: int, count: int) -> bytes:
        if not 1 <= count <= MAX_DOC:
            raise ValueError(f"Moi lenh doc toi da {MAX_DOC} byte (xin {count})")
        r = self._cmd(CMD_READ, struct.pack(">HB", addr, count))
        if len(r) != count:
            raise ValueError("So byte tra ve khong dung")
        return r

    def read_bit(self, name: str) -> bool:
        a, b = bit_image_addr(name)
        return bool(self.read_bytes(a, 1)[0] >> b & 1)

    def read_word(self, name: str) -> int:
        t, num = parse_name(name)
        return struct.unpack("<h", self.read_bytes(DATA[t] + num * 2, 2))[0]

    def write_word(self, name: str, value: int):
        """Ghi 1 thanh ghi D (16 bit co dau), vd write_word('D200', 30). Dung lenh ghi (CMD 1), byte thap truoc."""
        t, num = parse_name(name)
        if t != "D":
            raise ValueError("write_word chi ghi thanh ghi D")
        if not -32768 <= int(value) <= 32767:
            raise ValueError("Gia tri ngoai 16 bit")
        self._cmd(CMD_WRITE, struct.pack(">HB", DATA["D"] + num * 2, 2) + struct.pack("<h", int(value)))

    def write_bit(self, name: str, value: bool):
        t, _ = parse_name(name)
        if t not in WRITABLE:
            raise ValueError("Chi cho ghi bit M va Y (X la ngo vao, chi doc)")
        self._cmd(CMD_FORCE_ON if value else CMD_FORCE_OFF, struct.pack("<H", force_addr(name)))


MAX_DOC = 64                    # FX0N: toi da 64 byte moi lenh doc (truong so byte cua giao thuc chi 1 byte)


def _runs(addrs, toi_da=MAX_DOC):
    """Gom cac dia chi byte thanh doan lien nhau [(dau, so_byte)], moi doan <= toi_da byte."""
    out = []
    for a in sorted(set(addrs)):
        if out and a == out[-1][0] + out[-1][1] and out[-1][1] < toi_da:
            out[-1][1] += 1
        else:
            out.append([a, 1])
    return out


def read_many(fx, bits, words=()):
    """Doc nhieu bit/thanh ghi: moi doan byte lien nhau chi 1 lenh doc (nhanh o 9600 baud)."""
    cache = {}
    for a, n in _runs(bit_image_addr(b)[0] for b in bits):
        for k, v in enumerate(fx.read_bytes(a, n)):
            cache[a + k] = v
    vb = {}
    for b in bits:
        a, i = bit_image_addr(b)
        vb[b] = cache[a] >> i & 1
    vw = {}
    # thanh ghi D: gom doan lien nhau (vd D0-D1 va D200-D201 la 2 lenh doc), KHONG doc lien tu D0 toi D201
    dw = {}
    for a, n in _runs(DATA["D"] + parse_name(w)[1] * 2 + k for w in words for k in (0, 1)):
        for k, v in enumerate(fx.read_bytes(a, n)):
            dw[a + k] = v
    for w in words:
        a = DATA["D"] + parse_name(w)[1] * 2
        vw[w] = struct.unpack("<h", bytes((dw[a], dw[a + 1])))[0]
    return vb, vw


def show(fx: FX):
    vb, vw = read_many(fx, DEFAULT_BITS, DEFAULT_WORDS)
    line = [f"{n}={vb[n]}" for n in DEFAULT_BITS] + [f"{n}={vw[n]}" for n in DEFAULT_WORDS]
    print(time.strftime("%H:%M:%S"), " ".join(line), flush=True)


def selftest():
    # Vi du doc lap: Y23 ep ON -> dia chi 0x0513, gui little-endian "1305" (khop vi du industrialmonitordirect)
    assert force_addr("Y23") == 0x0513
    assert build_frame(CMD_FORCE_ON, struct.pack("<H", 0x0513))[1:6] == b"71305"
    assert bit_image_addr("M384") == (0x0130, 0)
    assert bit_image_addr("X13") == (0x0081, 3)
    assert force_addr("M21") == 0x0815


def main():
    selftest()
    ap = argparse.ArgumentParser(description="Doc/ghi bit PLC FX0N qua cong lap trinh")
    ap.add_argument("--port", default="COM5")
    ap.add_argument("--lap", action="store_true", help="doc lien tuc moi 1 s")
    ap.add_argument("--ghi", nargs=2, metavar=("BIT", "GIA_TRI"), help="vi du: --ghi M10 1 (cho phep chay)")
    ap.add_argument("--nhip", action="store_true", help="kem --lap: gui nhip M14 moi 1 s (can --cho-phep-ghi)")
    ap.add_argument("--cho-phep-ghi", action="store_true", help="bat buoc khi dung --ghi hoac --nhip")
    a = ap.parse_args()
    if a.nhip and not (a.lap and a.cho_phep_ghi):
        sys.exit("--nhip chi dung kem --lap va --cho-phep-ghi.")
    fx = FX(a.port)
    try:
        if a.ghi:
            if not a.cho_phep_ghi:
                sys.exit("Can them --cho-phep-ghi de xac nhan ban muon ghi vao PLC.")
            name, val = a.ghi[0].upper(), a.ghi[1] in ("1", "on", "ON")
            fx.write_bit(name, val)
            print(f"Da gui lenh ghi {name}={int(val)}; doc lai: {name}={int(fx.read_bit(name))}")
            return
        if a.lap:
            while True:
                t0 = time.time()
                if a.nhip:
                    fx.write_bit(HEARTBEAT_BIT, True)
                show(fx)
                time.sleep(max(0.0, HEARTBEAT_S - (time.time() - t0)))
        else:
            show(fx)
    except KeyboardInterrupt:
        pass
    finally:
        fx.close()


if __name__ == "__main__":
    main()
