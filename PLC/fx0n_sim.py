"""
fx0n_sim.py - PLC FX0N gia lap (mac dinh chuong trinh v13) cho thu_bo_phan.py.
Chuong trinh v6, v7 (ten file co "_v6"/"_v7"): X5 la nut Stop, robot gap xong la M21 (v4/v5: M201).
v8 tro di: may gia lap nhu may that - van chan khong dien = chan RA (vstop_inv).
Them (01/12): lay_pallet_b2() = nguoi lay pallet o vi tri gap; giu_reset(giay) = giu nut Reset (xac nhan goc).

Dung bo thong dich + mo hinh may trong ..\\FX0N\\kiem_thu_v4 (plc.py, sim.py). Mo hinh may do Claude
dat (bang 60 mm/s, chan 0,4 s, tiep diem 0,5 s), KHONG phai so do tu may that. Chi de thu giao dien.
Giao dien giong lop FX trong fx0n_pc.py: read_bytes, read_bit, write_bit, close.
"""
import os, re, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KT = os.path.join(ROOT, "FX0N", "kiem_thu_v4")
PROGRAM = os.path.join(ROOT, "FX0N", "M1M2M3_FX0N_v13.csv")
sys.path.insert(0, KT)
import plc, sim                      # noqa: E402  (tu kiem_thu_v4)
import fx0n_pc as P                  # noqa: E402


class SimFX:
    def __init__(self, program=PROGRAM, speed=1.0):
        _, rungs = plc.parse(program)
        m = re.search(r"_v(\d+)", os.path.basename(program))
        self.v6 = bool(m and int(m.group(1)) >= 6)        # v6 tro di: X5 = nut Stop, dia chi PC M10-M52
        self.s = sim.Sim(rungs, v6=self.v6)
        self.s.hb = False            # nhip do giao dien gui, khong tu gui
        self.s.vstop_inv = bool(m and int(m.group(1)) >= 8)   # may that: van chan khong dien = chan RA
        self.s.b1_nc = bool(m and int(m.group(1)) >= 10)      # may that: cam bien B1 thuong dong
        self.robot_done = "M21" if self.v6 else "M201"
        self.lock = threading.RLock()
        self.speed = speed
        self.running = True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        t_next = time.time()
        while self.running:
            with self.lock:
                self.s.step()
            t_next += self.s.dt / self.speed
            time.sleep(max(0.0, t_next - time.time()))

    def _bit(self, name):
        return self.s.p.g(name)      # plc.norm doi X13 (bat phan) -> chi so ben trong

    def read_bytes(self, addr, count):
        if not 1 <= count <= P.MAX_DOC:                  # giong PLC that: moi lenh doc toi da 64 byte
            raise ValueError(f"Moi lenh doc toi da {P.MAX_DOC} byte (xin {count})")
        out = []
        with self.lock:
            for a in range(addr, addr + count):
                if a >= 0x1000:                                  # thanh ghi D, byte thap truoc
                    n, hi = divmod(a - 0x1000, 2)
                    v = self.s.reg(f"D{n}") & 0xFFFF
                    out.append(v >> 8 if hi else v & 0xFF)
                    continue
                for t, (base, den) in P.BIT_IMAGE.items():
                    span = 3 if t == "X" else 2 if t == "Y" else 64
                    if base <= a < base + span and t in "XYM":
                        k = a - base
                        if t == "M":
                            names = [f"M{k * 8 + b}" for b in range(8)]
                        else:
                            names = [f"{t}{b}" if k == 0 else f"{t}{k}{b}" for b in range(8)]
                        out.append(sum(self._bit(nm) << b for b, nm in enumerate(names)))
                        break
                else:
                    out.append(0)
        return bytes(out)

    def read_bit(self, name):
        with self.lock:
            return bool(self._bit(name))

    def write_bit(self, name, value):
        t, _ = P.parse_name(name)
        if t not in P.WRITABLE:
            raise ValueError("Chi cho ghi bit M va Y")
        with self.lock:
            self.s.wr(name, 1 if value else 0)
            if name == self.robot_done and value:        # robot lay pallet khoi vi tri gap
                self.s.pallets = [x for x in self.s.pallets if x < 700]

    def write_word(self, name, value):
        t, num = P.parse_name(name)
        if t != "D":
            raise ValueError("write_word chi ghi thanh ghi D")
        with self.lock:
            self.s.p.reg[f"D{num}"] = int(value)

    def close(self):
        self.running = False

    # ---- chi dung khi gia lap (thay thao tac tay cua nguoi tren may that) ----
    def lay_pallet_b2(self):
        """Nguoi (thay robot) lay pallet dang o vi tri gap B2."""
        with self.lock:
            self.s.pallets = [x for x in self.s.pallets if x < 700]

    def giu_reset(self, giay=3.3):
        """Giu nut Reset X2 (xac nhan goc cap phoi khi Dung: giu >= 3 s)."""
        def _chay():
            with self.lock:
                self.s.btn_reset = 1
            time.sleep(giay / self.speed)
            with self.lock:
                self.s.btn_reset = 0
        threading.Thread(target=_chay, daemon=True).start()

    def nhan_nut(self, ten, giay=0.3):
        """Nhan nhanh mot nut tren tu: 'btn_start', 'btn_reset', 'btn_stop'."""
        def _chay():
            with self.lock:
                setattr(self.s, ten, 1)
            time.sleep(giay / self.speed)
            with self.lock:
                setattr(self.s, ten, 0)
        threading.Thread(target=_chay, daemon=True).start()

    def dat_dung_khan(self, nhan):
        with self.lock:
            self.s.estop_ok = 0 if nhan else 1
