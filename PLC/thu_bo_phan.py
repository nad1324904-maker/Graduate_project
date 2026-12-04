#!/usr/bin/env python3
"""Giao diện VẬN HÀNH băng tải kiểm tra PCB – PLC FX0N-40MT, chương trình M1M2M3_FX0N_v14.

AUTO (vận hành): START → băng chạy ngay → cấp PCB → băng tới B1 (+2 s) → CHỜ KẾT QUẢ NGOẠI QUAN:
     ĐẠT  → hạ xi lanh cấp nguồn → CHỜ KẾT QUẢ CHỨC NĂNG (Đạt / Lỗi 2, có giới hạn giờ) → nâng nguồn
     LỖI 1 → không cấp nguồn
     → thả chặn → băng tới B2 (chặn RA lại) → chờ người lấy pallet → lặp. STOP = dừng sau PCB hiện tại.
     Kết quả hiện nhập bằng nút; May.dat_ket_qua("OK"|"NG1"|"NG2") để sau gắn tin từ Raspberry Pi.
MANUAL: băng tải, cấp 1 PCB, xi lanh chặn, xi lanh cấp nguồn – chỉ khi PLC đang DỪNG, không lỗi.
NÚT TRÊN TỦ: START X1 = chạy chu trình (chỉ khi đang ở AUTO và đủ điều kiện – giao diện giữ M10 làm khóa),
     STOP X5 = dừng ngay, RESET X2 = xóa lỗi / giữ 3 s xác nhận gốc. Ở MANUAL, M10 = 0 nên PLC không nhận START.

Kiến trúc: MỘT luồng PLC giữ kết nối, đọc trạng thái theo khối, gửi nhịp PC và thực hiện lệnh từ hàng đợi.
Nút bấm chỉ đẩy lệnh vào hàng đợi → cửa sổ không bao giờ đơ. Mọi thao tác đi qua bit lệnh của PLC (không ép Y).
Địa chỉ lấy từ dia_chi_v14.py. B1 (X4) là cảm biến THƯỜNG ĐÓNG – PLC v10–v14 tự xử lý (M202 = có PCB). Chặn MẶC ĐỊNH RA (van không điện); M23 = 1 là THẢ chặn. Đèn: vàng Y5 Dừng, xanh Y6, đỏ Y7.

Chạy:  python thu_bo_phan.py            (cần: pip install customtkinter pyserial)
Cần cùng thư mục: fx0n_pc.py, fx0n_sim.py, dia_chi_v14.py; chế độ Giả lập cần thêm ..\\FX0N (v14.csv + kiem_thu_v4).
Mỗi lúc chỉ MỘT chương trình dùng cổng COM (đóng GX Works2 / công cụ khác trước).
"""
from __future__ import annotations

import os
import queue
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fx0n_pc as P                       # noqa: E402
from dia_chi_v14 import A, D0_TEXT, D1_TEXT, GIOI_HAN, PROGRAM   # noqa: E402

PROGRAM_PATH = os.path.join(os.path.dirname(HERE), "FX0N", PROGRAM)
HB_GIAY = 0.5
X_HIEN = [("X0", "Dừng khẩn OK"), ("X1", "Start"), ("X2", "Reset"), (A["B1_SEEN"], "X4 B1 có PCB"),
          ("X5", "Stop"), ("X11", "B2 gắp")]
Y_HIEN = [("Y0", "Xung step"), ("Y2", "Băng"), ("Y3", "Thả chặn"), ("Y4", "Van nguồn"), ("Y5", "Đèn vàng"),
          ("Y6", "Đèn xanh"), ("Y7", "Đèn đỏ")]
TRANG_THAI = ["FAULT", "ESTOP_ACTIVE", "READY", "RUNNING", "ST_STOP", "ST_AUTO", "ST_CYCLE_STOP", "HOME_OK", "FEED_BUSY",
              "HAS_PALLET", "RETRACTING", "STOPPED_BY_BUTTON", "BELT_RUNNING", "AT_B1", "AT_B2", "CONTACT_IS_DOWN",
              "RETRACTED", "OK_BELT_B1", "OK_BELT_B2", "OK_RETRACT", "OK_CONTACT_DOWN",
              "PC_ENABLE", "MAN_BELT", "MAN_STOPPER", "MAN_CONTACT", "EARLY_BELT", "CFG_INV_B1", "B1_SEEN", "B2_SEEN", "FOREIGN_SEEN", "FOREIGN_PALLET", "PC_STOP",
              "FEED_PUSH", "FEED_MANUAL", "STOPPER_OUT", "STOPPER_IN", "CONTACT_LOW", "CONTACT_UP"]
BITS = [x for x, _ in X_HIEN] + [y for y, _ in Y_HIEN] + [A[k] for k in TRANG_THAI]
WORDS = [A["ERR_CODE"], A["ERR_SUB"], A["B1_EXTRA_T"], A["BELT_TIMEOUT_T"]]
BUOC_TU_DONG = ["Start – Tự động, băng chạy ngay", "Cấp phôi", "Băng tới B1 (+2 s)", "Chờ kết quả ngoại quan",
                "Hạ nguồn PCB", "Chờ kết quả chức năng", "Nâng nguồn + thả chặn", "Băng tới B2", "Chờ lấy pallet ở B2",
                "Xóa cờ pallet"]
KQ_TEN = {"OK": "ĐẠT", "NG1": "Lỗi 1 (ngoại quan)", "NG2": "Lỗi 2 (chức năng)"}


class Loi(Exception):
    pass


class DungNut(Loi):
    """PLC về Dừng do nút Stop trên tủ (X5) – không phải lỗi."""


# =====================================================================================
# Luồng PLC: kết nối + đọc + nhịp + hàng đợi lệnh
# =====================================================================================
class LuongPLC(threading.Thread):
    def __init__(self, fx, gia_lap):
        super().__init__(daemon=True)
        self.fx, self.gia_lap = fx, gia_lap
        self.q: queue.Queue = queue.Queue()
        self.dung = threading.Event()
        self.snap: dict = {}
        self.words: dict = {}
        self.n_doc = 0
        self.loi_doc = None
        self._hb = 0.0
        self._co_viec = threading.Event()
        self.sau_doc = None                    # hàm(fx) gọi trong luồng PLC sau mỗi lần đọc

    def gui(self, job, cho=False, toi_da=5.0):
        """Đẩy job(fx) vào hàng đợi. cho=True: chờ kết quả (chỉ gọi từ luồng phụ, KHÔNG từ giao diện)."""
        xong, kq = threading.Event(), {}

        def chay(fx):
            try:
                kq["v"] = job(fx)
            except Exception as e:                              # noqa: BLE001
                kq["e"] = e
            xong.set()
        self.q.put(chay)
        self._co_viec.set()
        if not cho:
            return None
        if not xong.wait(toi_da):
            raise Loi("PLC không trả lời")
        if "e" in kq:
            raise kq["e"]
        return kq.get("v")

    def doc_ngay(self, fx, ten):
        """Đọc MỚI vài bit (trong luồng PLC) – dùng để kiểm điều kiện ngay trước khi ghi."""
        dc = [A.get(t, t) for t in ten]
        vb, _ = P.read_many(fx, dc)
        return {t: bool(vb[d]) for t, d in zip(ten, dc)}

    def run(self):
        chu_ky = 0.15 if self.gia_lap else 0.25
        t_doc = 0.0
        while not self.dung.is_set():
            co_lenh = False
            try:
                while True:
                    self.q.get_nowait()(self.fx)
                    co_lenh = True
            except queue.Empty:
                pass
            now = time.monotonic()
            if now - self._hb >= HB_GIAY:
                try:
                    self.fx.write_bit(A["HEARTBEAT"], True)
                except Exception:                               # noqa: BLE001
                    pass
                self._hb = now
            if co_lenh or now - t_doc >= chu_ky:
                try:
                    vb, vw = P.read_many(self.fx, BITS, WORDS)
                    self.snap, self.words = vb, vw
                    self.n_doc += 1
                    if self.sau_doc:
                        self.sau_doc(self.fx)
                    self.loi_doc = None
                except Exception as e:                          # noqa: BLE001
                    self.loi_doc = str(e)
                t_doc = time.monotonic()
            self._co_viec.wait(0.03)
            self._co_viec.clear()
        try:
            self.fx.close()
        except Exception:                                       # noqa: BLE001
            pass


# =====================================================================================
# Bộ điều khiển (không phụ thuộc giao diện)
# =====================================================================================
class May:
    def __init__(self, on_log=None, on_ket_qua=None):
        self.luong: LuongPLC | None = None
        self.gia_lap = False
        self.lien_ket = False
        self.auto_chay = False
        self.dung_sau_chu_ky = False
        self.buoc = "—"
        self.buoc_loi = None
        self.chu_ky = 0
        self.gioi_han_b2 = 60.0               # giây chờ tối đa kết quả chức năng (bước 2)
        self.tu_lay_pallet = False
        self.cho_kq = None                    # None | "ngoai_quan" | "chuc_nang"
        self._kq = None
        self._ev_kq = threading.Event()
        self.dem = {"OK": 0, "NG1": 0, "NG2": 0}
        self._dong = False                    # đang đóng/ngắt: không tự bật lại M10
        self._auto_truoc = False              # PLC Tự động ở lần đọc trước (bắt sườn START trên tủ)
        self._da_vao_auto = False             # chuỗi đã thấy PLC vào Tự động
        self._dang_ve_dung = False            # chuỗi đang chủ động đưa PLC về Dừng (STOP giao diện)
        self.log = on_log or (lambda muc, s: print(f"[{muc}] {s}"))
        self.ket_qua = on_ket_qua or (lambda ma, ok, s: None)     # (ô điều khiển, thành công?, thông báo)

    # ---------------- kết nối ----------------
    def ket_noi(self, port=None, gia_lap=False, toc_do=1.0, fx=None):
        self.ngat()
        if fx is not None:
            gia_lap = True
        elif gia_lap:
            import fx0n_sim
            fx = fx0n_sim.SimFX(program=PROGRAM_PATH, speed=toc_do)
        else:
            fx = P.FX(port)
        self.gia_lap = gia_lap
        self._dong = False
        self._auto_truoc = False
        self.luong = LuongPLC(fx, gia_lap)
        self.luong.sau_doc = self._giu_m10
        self.luong.start()
        self.log("INFO", f"Giả lập {PROGRAM} (bộ thông dịch Python, không phải PLC thật)." if gia_lap
                 else f"Đã mở {port}, 9600 7E1.")

    def ngat(self):
        self.auto_chay = False
        if self.luong is not None:
            self.luong.dung.set()
            self.luong = None
        self.lien_ket = False

    @property
    def da_ket_noi(self):
        return self.luong is not None

    @property
    def fx(self):
        return self.luong.fx if self.luong else None

    @property
    def snap(self):
        return self.luong.snap if self.luong else {}

    def b(self, ten):
        return bool(self.snap.get(A.get(ten, ten), 0))

    def loi_text(self):
        if not self.luong or not self.b("FAULT"):
            return ""
        w = self.luong.words
        d0, d1 = w.get(A["ERR_CODE"], 0), w.get(A["ERR_SUB"], 0)
        t = D0_TEXT.get(d0, f"D0 = {d0}")
        if d0 == 2:
            t += " – " + D1_TEXT.get(d1, f"D1 = {d1}")
        return t

    def trang_thai(self):
        """(chữ, màu: green/amber/red/blue/gray)."""
        if not self.da_ket_noi:
            return "CHƯA KẾT NỐI", "gray"
        if self.luong.loi_doc:
            return "MẤT KẾT NỐI PLC", "red"
        if not self.snap:
            return "ĐANG ĐỌC…", "gray"
        if self.b("ESTOP_ACTIVE"):
            return "DỪNG KHẨN", "red"
        if self.b("FAULT"):
            return "LỖI: " + self.loi_text(), "red"
        if self.b("RETRACTING"):
            return "ĐANG THU XI LANH", "amber"
        if self.b("ST_AUTO"):
            return "TỰ ĐỘNG", "green"
        if self.b("ST_CYCLE_STOP"):
            return "DỪNG CUỐI CHU KỲ", "amber"
        if not self.b("HOME_OK"):
            return "DỪNG · chưa xác nhận gốc", "amber"
        return "DỪNG", "blue"

    def lenh_bat(self, ma):
        """Bit lệnh thử tay theo nghĩa người dùng: băng chạy / chặn RA / nguồn hạ."""
        if ma == "chan":
            return not self.b("MAN_STOPPER")
        return self.b({"bang": "MAN_BELT", "nguon": "MAN_CONTACT"}[ma])

    def ly_do_khoa_manual(self):
        """Vì sao cả bảng MANUAL không dùng được (None nếu dùng được)."""
        if not self.da_ket_noi:
            return "Chưa kết nối PLC"
        if self.lien_ket:
            return "Đang ở AUTO – chuyển sang MANUAL để điều khiển tay"
        if not self.snap:
            return "Đang đọc PLC…"
        if self.b("ESTOP_ACTIVE"):
            return "Đang dừng khẩn – nhả nút rồi RESET"
        if self.b("FAULT"):
            return "PLC đang lỗi – bấm RESET"
        if not self.b("ST_STOP"):
            return "PLC không ở trạng thái DỪNG"
        return None

    # ---------------- lệnh MANUAL (đi qua hàng đợi, kiểm điều kiện bằng đọc mới) ----------------
    def _lenh(self, ma, ten_bit, gia_tri, kiem, thong_bao):
        if not self.da_ket_noi:
            self.ket_qua(ma, False, "Chưa kết nối PLC"); return
        lg = self.luong

        ten = ["ST_STOP", "FAULT", "ESTOP_ACTIVE", "MAN_BELT", "MAN_CONTACT", "Y2", "CONTACT_UP", "FEED_BUSY"]

        def job(fx):
            s = lg.doc_ngay(fx, ten)
            if s["Y2"] and not s["MAN_BELT"]:          # vừa dừng băng: Y2 còn 1 trong 1 vòng quét – đọc lại
                time.sleep(0.1 if self.gia_lap else 0.05)
                s = lg.doc_ngay(fx, ten)
            if self.lien_ket:
                ly_do = "Đang ở AUTO"
            elif s["ESTOP_ACTIVE"]:
                ly_do = "Đang dừng khẩn"
            elif s["FAULT"]:
                ly_do = "PLC đang lỗi – bấm RESET"
            elif not s["ST_STOP"]:
                ly_do = "PLC không ở trạng thái DỪNG"
            else:
                ly_do = kiem(s) if kiem else None
            if ly_do:
                self.ket_qua(ma, False, ly_do); self.log("WARN", f"{thong_bao}: không gửi – {ly_do}")
                return
            fx.write_bit(A[ten_bit], gia_tri)
            self.ket_qua(ma, True, "")
            self.log("OK", f"{thong_bao} ({A[ten_bit]} = {int(gia_tri)})")
        lg.gui(job)

    def thu_chan(self, ra: bool):
        # v8/v9: M23 = 1 là THẢ chặn (Y3 có điện); M23 = 0 là chặn RA (mặc định, van không điện)
        self._lenh("chan", "MAN_STOPPER", not ra, None, f"Xi lanh chặn: {'RA' if ra else 'VỀ (thả)'}")

    def thu_nguon(self, ha: bool):
        # giống khóa trong PLC v7/v8: xét BIT LỆNH M22 (không xét Y2 – Y2 tắt trễ 1 vòng quét sau khi dừng băng)
        kiem = (lambda s: "Khóa: đang có lệnh chạy băng – dừng băng trước" if s["MAN_BELT"] else None) if ha else None
        self._lenh("nguon", "MAN_CONTACT", ha, kiem, f"Xi lanh nguồn PCB: {'HẠ' if ha else 'NÂNG'}")

    def thu_bang(self, chay: bool):
        # giống PLC: xét bit lệnh M24; nếu tiếp điểm còn đang nâng, PLC tự cho băng chạy khi nâng xong (~1 s)
        kiem = (lambda s: "Khóa: xi lanh nguồn PCB đang hạ – nâng trước" if s["MAN_CONTACT"] else None) if chay else None
        self._lenh("bang", "MAN_BELT", chay, kiem, f"Băng tải: {'CHẠY' if chay else 'DỪNG'}")

    def thu_cap_phoi(self):
        def kiem(s):
            if s["MAN_BELT"] or s["Y2"]:
                return "Khóa: băng đang chạy – không cấp phôi"
            if s["FEED_BUSY"]:
                return "Bộ cấp phôi đang bận"
            return None
        self._lenh("cap", "MAN_FEED", True, kiem, "Cấp 1 PCB (1600 xung)")

    def dung_tat_ca(self, cho=False):
        if not self.da_ket_noi:
            return

        def job(fx):
            for k in ("MAN_BELT", "MAN_STOPPER", "MAN_CONTACT"):
                fx.write_bit(A[k], False)
        self.luong.gui(job, cho=cho)
        self.log("INFO", "Dừng tất cả lệnh thử riêng (M22–M24 = 0).")

    # ---------------- thời gian chỉnh được (v13: D200, D201, đơn vị 0,1 s, PLC giữ khi mất điện) ----------------
    def thoi_gian_plc(self):
        """(chạy thêm sau B1, băng quá giờ) theo giây, đọc từ PLC; None nếu chưa đọc được."""
        w = self.luong.words if self.luong else {}
        a, b = w.get(A["B1_EXTRA_T"]), w.get(A["BELT_TIMEOUT_T"])
        return (a / 10, b / 10) if a is not None and b is not None else None

    def t_cho_bang(self):
        """Giao diện chờ băng tới B1/B2 lâu hơn thời gian báo lỗi của PLC 5 s (PLC báo lỗi trước)."""
        tg = self.thoi_gian_plc()
        return max(30.0, (tg[1] + 5) if tg else 30.0)

    def ghi_thoi_gian(self, chay_them_s, qua_gio_s):
        """Ghi D200/D201 (chỉ khi PLC đang Dừng). Trả lý do nếu không ghi, None nếu đã gửi."""
        if not self.da_ket_noi:
            return "Chưa kết nối PLC"
        if self.auto_chay or not self.b("ST_STOP"):
            return "Chỉ ghi khi PLC đang Dừng"
        v = {}
        for ten, giay in (("B1_EXTRA_T", chay_them_s), ("BELT_TIMEOUT_T", qua_gio_s)):
            lo, hi, _ = GIOI_HAN[ten]
            k = int(round(giay * 10))
            if not lo <= k <= hi:
                return f"{'Chạy thêm sau B1' if ten == 'B1_EXTRA_T' else 'Băng quá giờ'}: {lo / 10:g}–{hi / 10:g} s"
            v[ten] = k

        def job(fx):
            for ten, k in v.items():
                fx.write_word(A[ten], k)
        self.luong.gui(job)
        self.log("OK", f"Ghi PLC: chạy thêm sau B1 = {v['B1_EXTRA_T'] / 10:g} s (D200), "
                       f"băng quá giờ = {v['BELT_TIMEOUT_T'] / 10:g} s (D201).")
        return None

    def dong_an_toan(self):
        """Trước khi thoát: dừng chuỗi tự động, PC Stop, xóa lệnh thử tay, tắt M10 (PLC không báo mất nhịp PC),
        rồi trả M11 = 0: M10 = 0 đã đủ chặn chạy, để M11 lại sẽ làm nút Start X1 không ăn khi mở app khác (app master)."""
        self._dong = True
        self.auto_chay = False
        self._ev_kq.set()

        def job(fx):
            fx.write_bit(A["PC_STOP"], True)
            for k in ("MAN_BELT", "MAN_STOPPER", "MAN_CONTACT", "CONTACT_DOWN"):
                fx.write_bit(A[k], False)
            fx.write_bit(A["PC_ENABLE"], False)
            fx.write_bit(A["PC_STOP"], False)
        try:
            self.luong.gui(job, cho=True, toi_da=3.0)
        except Exception:                                       # noqa: BLE001
            pass

    def _xung(self, ten, cho=False):
        self.luong.gui(lambda fx: fx.write_bit(A[ten], True), cho=cho)

    def _ghi(self, ten, v, cho=False):
        self.luong.gui(lambda fx: fx.write_bit(A[ten], v), cho=cho)

    def reset(self):
        if self.da_ket_noi:
            self._xung("PC_RESET")
            self.log("INFO", "RESET (M13): xóa lỗi khi đã nhả dừng khẩn; đang Dừng thì PLC đưa xi lanh về an toàn (chặn RA, nguồn nâng).")

    def xoa_co_pallet(self):
        if self.da_ket_noi:
            self._xung("ROBOT_DONE")
            self.log("INFO", "Xóa cờ có pallet (M21).")

    # ---------------- AUTO ----------------
    def dat_lien_ket(self, bat: bool):
        if not self.da_ket_noi:
            raise Loi("Chưa kết nối PLC")
        if not bat and self.auto_chay:
            raise Loi("Đang chạy tự động – bấm STOP và chờ dừng hẳn")
        if bat == self.lien_ket:
            return
        if bat:
            self.dung_tat_ca()
        self.lien_ket = bat
        self.buoc, self.buoc_loi = "—", None
        self.log("INFO", "Chuyển AUTO (vận hành)." if bat else "Chuyển MANUAL.")

    def ly_do_khong_start(self):
        if not self.da_ket_noi:
            return "Chưa kết nối PLC"
        if not self.lien_ket:
            return "Chuyển sang AUTO trước"
        if self.auto_chay:
            return "Đang chạy"
        if self.b("ESTOP_ACTIVE"):
            return "Đang dừng khẩn"
        if self.b("FAULT"):
            return "PLC đang lỗi – bấm RESET"
        if not self.b("HOME_OK"):
            return "Chưa xác nhận gốc cấp phôi: chỉnh đĩa về gốc, GIỮ nút RESET 3 s"
        if self.b("HAS_PALLET"):
            return "Còn cờ pallet: lấy pallet khỏi băng rồi bấm 'Xóa cờ pallet'"
        if self.b("FOREIGN_SEEN"):
            return "Có vật ở B1/B2 nhưng không có cờ pallet: lấy ra rồi mới START"
        if self.b("RETRACTING"):
            return "Đang đưa xi lanh về an toàn sau RESET – chờ 1–2 s"
        return None

    def bat_dau_tu_dong(self, tu_tu=False):
        """tu_tu=True: PLC đã vào Tự động do nút START trên tủ – không gửi M12, chỉ chạy chuỗi bước."""
        if not tu_tu:
            ly_do = self.ly_do_khong_start()
            if ly_do:
                raise Loi(ly_do)
        self.auto_chay, self.dung_sau_chu_ky, self.chu_ky, self.buoc_loi = True, False, 0, None
        self._da_vao_auto = self._dang_ve_dung = False
        threading.Thread(target=self._chuoi_tu_dong, args=(tu_tu,), daemon=True).start()

    def _giu_m10(self, fx):
        """Trong luồng PLC, sau mỗi lần đọc: M10 làm khóa nút START trên tủ; bắt sườn PLC vào Tự động."""
        s = self.luong.snap if self.luong else {}

        def b(k):
            return bool(s.get(A[k], 0))
        plc_chay = b("ST_AUTO") or b("ST_CYCLE_STOP")
        san_sang = (self.lien_ket and not b("FAULT") and not b("ESTOP_ACTIVE") and b("HOME_OK")
                    and not b("HAS_PALLET"))
        muon = plc_chay or self.auto_chay or san_sang
        if not self._dong and muon != b("PC_ENABLE"):
            fx.write_bit(A["PC_ENABLE"], muon)
        # M11 (PC Stop) do lần Ngắt / đóng giao diện trước để lại: PLC đã Dừng thì xóa, nếu không nút X1 trên tủ bị bỏ qua
        if (not self._dong and self.lien_ket and not self.auto_chay and b("PC_STOP") and b("ST_STOP")
                and not plc_chay):
            fx.write_bit(A["PC_STOP"], False)
        sau = b("ST_AUTO")
        if sau and not self._auto_truoc and self.lien_ket and not self.auto_chay and not self._dong:
            self.log("INFO", "START từ nút trên tủ (X1) → chạy chu trình.")
            self.bat_dau_tu_dong(tu_tu=True)
        self._auto_truoc = sau

    def dung_sau(self):
        if self.auto_chay:
            self.dung_sau_chu_ky = True
            self.log("INFO", "STOP: sẽ dừng sau khi xong pallet hiện tại.")

    def dat_ket_qua(self, kq):
        """Kết quả kiểm tra (nút bấm; sau này tin từ Raspberry Pi). Gọi được từ mọi luồng.
        Bước ngoại quan nhận 'OK' | 'NG1'; bước chức năng nhận 'OK' | 'NG2'. Sai bước thì bỏ qua (trả False)."""
        hop_le = {"ngoai_quan": ("OK", "NG1"), "chuc_nang": ("OK", "NG2")}.get(self.cho_kq, ())
        if kq not in hop_le or self._ev_kq.is_set():
            return False
        self._kq = kq
        self._ev_kq.set()
        return True

    def _cho_kq(self, ten_buoc, loai, toi_da=None):
        """Chờ kết quả kiểm tra; trả 'OK'/'NG1'/'NG2' hoặc 'HET_GIO'."""
        self.buoc = ten_buoc
        self._kq = None
        self._ev_kq.clear()
        self.cho_kq = loai
        t0 = time.time()
        try:
            while True:
                if not self.luong or not self.auto_chay:
                    raise Loi("đã ngắt")
                if self.b("FAULT") or self.b("ESTOP_ACTIVE"):
                    raise Loi("PLC báo lỗi: " + (self.loi_text() or "dừng khẩn"))
                self._kiem_dung_nut()
                if self._ev_kq.wait(0.05):
                    return self._kq
                if toi_da and time.time() - t0 > toi_da:
                    return "HET_GIO"
        finally:
            self.cho_kq = None

    def _cho(self, ten_buoc, dieu_kien, toi_da=None):
        self.buoc = ten_buoc
        t0 = time.time()
        n0 = self.luong.n_doc
        while self.luong and self.luong.n_doc < n0 + 2 and time.time() - t0 < 3:
            time.sleep(0.02)
        while True:
            if not self.luong or not self.auto_chay:
                raise Loi("đã ngắt")
            if self.b("FAULT") or self.b("ESTOP_ACTIVE"):
                raise Loi("PLC báo lỗi: " + (self.loi_text() or "dừng khẩn"))
            if dieu_kien():
                return
            self._kiem_dung_nut()
            if toi_da and time.time() - t0 > toi_da:
                raise Loi(f"quá {toi_da:.0f} s ở bước '{ten_buoc}'")
            time.sleep(0.05)

    def _kiem_dung_nut(self):
        if self._da_vao_auto and not self._dang_ve_dung and self.b("ST_STOP") and not self.b("ST_CYCLE_STOP"):
            raise DungNut("nút Stop trên tủ (X5)")

    def _chuoi_tu_dong(self, tu_tu=False):
        try:
            def _bat_dau(fx):                                   # 1 lần gửi: băng chạy ngay sau START (M222)
                fx.write_bit(A["PC_STOP"], False)
                fx.write_bit(A["PC_ENABLE"], True)
                fx.write_bit(A["PC_START"], True)
            if not tu_tu:
                self.luong.gui(_bat_dau, cho=True)
            self._cho(BUOC_TU_DONG[0], lambda: self.b("ST_AUTO"), 5)
            self._da_vao_auto = True
            self.log("OK", "PLC vào Tự động.")
            while True:
                self._xung("FEED", cho=True)
                self._cho(BUOC_TU_DONG[1], lambda: self.b("HAS_PALLET"), 15)
                self._cho(BUOC_TU_DONG[2], lambda: self.b("OK_BELT_B1"), 5)
                self._xung("BELT_B1", cho=True)
                self._cho(BUOC_TU_DONG[2], lambda: self.b("AT_B1"), self.t_cho_bang())
                self.log("INFO", "PCB ở trạm camera: chờ kết quả NGOẠI QUAN (Đạt / Lỗi 1).")
                kq = self._cho_kq(BUOC_TU_DONG[3], "ngoai_quan")
                if kq == "OK":
                    self.log("OK", "Ngoại quan ĐẠT → hạ xi lanh cấp nguồn PCB.")
                    self._cho(BUOC_TU_DONG[4], lambda: self.b("OK_CONTACT_DOWN"), 5)
                    self._ghi("CONTACT_DOWN", True, cho=True)
                    self._cho(BUOC_TU_DONG[4], lambda: self.b("CONTACT_IS_DOWN"), 5)
                    self.log("INFO", "Đã cấp nguồn PCB: chờ kết quả CHỨC NĂNG (Đạt / Lỗi 2).")
                    kq = self._cho_kq(BUOC_TU_DONG[5], "chuc_nang", self.gioi_han_b2)
                    if kq == "HET_GIO":
                        self.log("WARN", f"Quá {self.gioi_han_b2:.0f} s không có kết quả chức năng → tính Lỗi 2.")
                        kq = "NG2"
                    self._ghi("CONTACT_DOWN", False, cho=True)
                else:
                    self.log("WARN", "Lỗi 1 (ngoại quan NG): KHÔNG cấp nguồn, thả PCB đi qua.")
                self.dem[kq] += 1
                self._xung("RETRACT", cho=True)
                self._cho(BUOC_TU_DONG[6], lambda: self.b("RETRACTED"), 5)
                self._cho(BUOC_TU_DONG[7], lambda: self.b("OK_BELT_B2"), 5)
                self._xung("BELT_B2", cho=True)
                self._cho(BUOC_TU_DONG[7], lambda: self.b("AT_B2"), self.t_cho_bang())
                self.log("INFO", f"Pallet ở B2 ({KQ_TEN[kq]}): chờ người lấy pallet ra.")
                if self.gia_lap and self.tu_lay_pallet and hasattr(self.fx, "lay_pallet_b2"):
                    time.sleep(1.0)
                    self.fx.lay_pallet_b2()
                self._cho(BUOC_TU_DONG[8], lambda: not self.b("AT_B2") and not self.b("X11"))
                self._xung("ROBOT_DONE", cho=True)
                self._cho(BUOC_TU_DONG[9], lambda: not self.b("HAS_PALLET"), 5)
                self.chu_ky += 1
                self.log("OK", f"Xong PCB {self.chu_ky}: {KQ_TEN[kq]}.")
                if self.dung_sau_chu_ky:
                    break
            self._dang_ve_dung = True
            self._ghi("PC_STOP", True, cho=True)
            self._cho("Về Dừng", lambda: self.b("ST_STOP"), 10)
            self._ghi("PC_STOP", False, cho=True)
            self.log("OK", f"Đã dừng sau {self.chu_ky} chu kỳ.")
            self.buoc = "—"
        except DungNut:
            self.log("WARN", f"Dừng bằng nút Stop trên tủ (X5) ở bước '{self.buoc}'. PCB còn trên băng: lấy ra rồi bấm "
                             "'Xóa cờ pallet' trước khi Start lại.")
            self.buoc = "—"
            try:
                self._ghi("CONTACT_DOWN", False, cho=True)
            except Exception:                                   # noqa: BLE001
                pass
        except Loi as e:
            self.buoc_loi = self.buoc
            self.log("ERROR", f"Tự động dừng ở bước '{self.buoc}': {e}")
            try:
                self._ghi("CONTACT_DOWN", False, cho=True)
            except Exception:                                   # noqa: BLE001
                pass
        finally:
            self.auto_chay = False


# =====================================================================================
# Giao diện (màu và bố cục theo bảng MANUAL của mo_phong_he_thong.html)
# =====================================================================================
C = dict(bg="#eef2f7", panel="#ffffff", border="#dbe3ee", input="#f1f5f9", text="#1e293b", dim="#64748b", dis="#94a3b8",
         accent="#2563eb", accent_h="#1d4ed8", accent_soft="#dbeafe", accent_text="#1e40af",
         green="#16a34a", green_h="#15803d", green_soft="#dcfce7", green_text="#166534",
         amber="#d97706", amber_soft="#fef3c7", amber_text="#92400e",
         red="#dc2626", red_h="#b91c1c", red_soft="#fee2e2", red_text="#991b1b",
         soft="#e8eef6", soft_h="#d9e2ee", gray="#64748b", off="#cbd5e1")
PILL = {"green": ("green_soft", "green_text"), "amber": ("amber_soft", "amber_text"), "red": ("red_soft", "red_text"),
        "blue": ("accent_soft", "accent_text"), "gray": ("input", "dim")}


class UI:
    def __init__(self, may: May | None = None):
        import customtkinter as ctk
        self.ctk = ctk
        ctk.set_appearance_mode("light")
        self.app = ctk.CTk(fg_color=C["bg"])
        self.app.title(f"Vận hành băng tải kiểm tra PCB – PLC FX0N ({PROGRAM})")
        # màn hình Windows phóng to chữ (125 %, 150 %…): customtkinter nhân kích thước theo hệ số này,
        # nên phải chia kích thước màn hình cho hệ số trước khi chọn cỡ cửa sổ (không thì cửa sổ tràn màn hình)
        try:
            he_so = ctk.ScalingTracker.get_window_scaling(self.app)
        except Exception:                                       # noqa: BLE001
            he_so = 1.0
        sw, sh = self.app.winfo_screenwidth() / he_so, self.app.winfo_screenheight() / he_so
        w, h = int(min(1360, sw - 30)), int(min(800, sh - 80))
        self.app.geometry(f"{w}x{h}+{max(0, int((sw - w) / 2))}+5")
        self.app.minsize(min(1100, w), min(660, h))
        self._q_gui: queue.Queue = queue.Queue()
        self.may = may or May()
        self.may.log = lambda muc, s: self._q_gui.put(("log", muc, s))
        self.may.ket_qua = lambda ma, ok, s: self._q_gui.put(("kq", ma, ok, s))
        self._cu: dict = {}                 # giá trị đã đặt cho widget (chỉ cập nhật khi đổi)
        self._cho_xac_nhan: dict = {}       # ô -> (giá trị mong muốn, hạn giờ)
        self._ghi_chu: dict = {}            # ô -> (chữ, màu, hạn giờ)
        self._fonts = {}

        def F(size=12, weight="normal"):
            k = (size, weight)
            if k not in self._fonts:
                self._fonts[k] = ctk.CTkFont(family="Segoe UI", size=size, weight=weight)
            return self._fonts[k]
        self.F = F
        self._dung_giao_dien()
        self.app.protocol("WM_DELETE_WINDOW", self.dong)
        self.app.after(150, self._cap_nhat)

    # ---------------- tiện ích widget ----------------
    def dat(self, w, **kw):
        """configure chỉ khi giá trị đổi (tránh nháy, không nuốt cú bấm)."""
        k = id(w)
        cu = self._cu.setdefault(k, {})
        moi = {a: v for a, v in kw.items() if cu.get(a) != v}
        if moi:
            w.configure(**moi)
            cu.update(moi)

    def card(self, cha, tieu_de, phai=None):
        ctk = self.ctk
        f = ctk.CTkFrame(cha, fg_color=C["panel"], corner_radius=12, border_width=1, border_color=C["border"])
        h = ctk.CTkFrame(f, fg_color="transparent"); h.pack(fill="x", padx=12, pady=(10, 4))
        ctk.CTkLabel(h, text=tieu_de, font=self.F(13, "bold"), text_color=C["text"]).pack(side="left")
        if phai is not None:
            lab = ctk.CTkLabel(h, text=phai, font=self.F(11), text_color=C["dim"]); lab.pack(side="right")
            f.phai = lab
        return f

    def nut(self, cha, chu, kieu="soft", lenh=None, **kw):
        nen = {"soft": (C["soft"], C["soft_h"], C["text"]), "primary": (C["accent"], C["accent_h"], "#ffffff"),
               "green": (C["green"], C["green_h"], "#ffffff"), "red": (C["red"], C["red_h"], "#ffffff"),
               "gray": (C["gray"], "#475569", "#ffffff"), "on": (C["accent_soft"], C["accent_soft"], C["accent_text"])}[kieu]
        b = self.ctk.CTkButton(cha, text=chu, command=lenh, fg_color=nen[0], hover_color=nen[1], text_color=nen[2],
                               text_color_disabled=C["dis"], corner_radius=8, height=kw.pop("height", 32),
                               font=self.F(12, "bold"), **kw)
        b.kieu = kieu
        return b

    def kieu_nut(self, b, kieu):
        nen = {"soft": (C["soft"], C["soft_h"], C["text"]), "primary": (C["accent"], C["accent_h"], "#ffffff"),
               "green": (C["green"], C["green_h"], "#ffffff"), "red": (C["red"], C["red_h"], "#ffffff"),
               "on": (C["accent_soft"], C["accent_soft"], C["accent_text"]),
               "off": ("#eef1f5", "#eef1f5", C["dis"])}[kieu]
        self.dat(b, fg_color=nen[0], hover_color=nen[1], text_color=nen[2])

    def pill(self, cha, chu="—"):
        return self.ctk.CTkLabel(cha, text=chu, font=self.F(11, "bold"), corner_radius=8, fg_color=C["input"],
                                 text_color=C["dim"], padx=9, height=22)

    def dat_pill(self, p, chu, mau):
        bg, fg = PILL[mau]
        self.dat(p, text=chu, fg_color=C[bg], text_color=C[fg])

    def den(self, cha):
        return self.ctk.CTkFrame(cha, width=14, height=14, corner_radius=7, fg_color=C["off"])

    # ---------------- dựng giao diện ----------------
    def _dung_giao_dien(self):
        ctk = self.ctk
        app = self.app
        # ===== thanh trên =====
        hd = ctk.CTkFrame(app, fg_color=C["panel"], corner_radius=0, height=60, border_width=0)
        hd.pack(fill="x"); hd.pack_propagate(False)
        tt = ctk.CTkFrame(hd, fg_color="transparent"); tt.pack(side="left", padx=16)
        ctk.CTkLabel(tt, text="VẬN HÀNH BĂNG TẢI KIỂM TRA PCB", font=self.F(15, "bold"), text_color=C["text"]).pack(anchor="w")
        ctk.CTkLabel(tt, text=f"PLC Mitsubishi FX0N-40MT · chương trình {PROGRAM}", font=self.F(11),
                     text_color=C["dim"]).pack(anchor="w")
        self.p_tt = ctk.CTkLabel(hd, text="CHƯA KẾT NỐI", font=self.F(14, "bold"), corner_radius=10, fg_color=C["input"],
                                 text_color=C["dim"], padx=14, height=34, width=330)
        self.p_tt.pack(side="right", padx=16)
        kn = ctk.CTkFrame(hd, fg_color="transparent"); kn.pack(side="right", padx=6)
        try:
            from serial.tools import list_ports
            cong = [p.device for p in list_ports.comports()]
        except Exception:                                       # noqa: BLE001
            cong = []
        ds = [f"COM{i}" for i in range(1, 11)]
        ds += [c for c in cong if c not in ds]                   # COM1–COM10 + cổng khác đang có trong máy
        self.cbo = ctk.CTkComboBox(kn, values=ds, width=100, font=self.F(12), fg_color=C["input"],
                                   border_color=C["border"], button_color=C["soft_h"], text_color=C["text"],
                                   dropdown_fg_color=C["panel"], dropdown_text_color=C["text"])
        self.cbo.set("COM5" if ("COM5" in cong or not cong) else cong[0]); self.cbo.pack(side="left", padx=4)
        self.b_kn = self.nut(kn, "Kết nối PLC", "primary", self._ket_noi_that, width=110); self.b_kn.pack(side="left", padx=3)
        self.b_gl = self.nut(kn, "Giả lập", "soft", self._ket_noi_gia_lap, width=90); self.b_gl.pack(side="left", padx=3)
        self.b_ngat = self.nut(kn, "Ngắt", "soft", self._ngat, width=70); self.b_ngat.pack(side="left", padx=3)
        self.p_kn = self.pill(kn, "● PLC"); self.p_kn.configure(width=120); self.p_kn.pack(side="left", padx=8)

        # ===== thân: 3 cột =====
        than = ctk.CTkFrame(app, fg_color="transparent"); than.pack(fill="both", expand=True, padx=10, pady=10)
        # cột trái/phải RỘNG CỐ ĐỊNH: đổi chữ/nút không làm cả cửa sổ sắp xếp lại (đỡ giật, bố cục không nhảy)
        than.grid_columnconfigure(1, weight=1)
        than.grid_rowconfigure(0, weight=1)
        # --- cột trái: lưu đồ bước ---
        trai = self.card(than, "🧭 Lưu đồ bước (AUTO)")
        trai.configure(width=230); trai.pack_propagate(False)
        trai.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        trai.phai = ctk.CTkLabel(trai, text="Đã xong: 0 PCB", font=self.F(12, "bold"), text_color=C["accent_text"], anchor="w")
        trai.phai.pack(fill="x", padx=14, pady=(0, 4))
        self.l_buoc = []
        for i, t in enumerate(BUOC_TU_DONG):
            l = ctk.CTkLabel(trai, text=f"{i + 1}. {t}", anchor="w", font=self.F(12), corner_radius=8, fg_color="transparent",
                             text_color=C["dim"], height=30, padx=8)
            l.pack(fill="x", padx=10, pady=2)
            self.l_buoc.append(l)
        self.l_che_do = ctk.CTkLabel(trai, text="", font=self.F(11), text_color=C["dis"], wraplength=200, justify="left")
        self.l_che_do.pack(fill="x", padx=14, pady=10)
        # --- cột giữa: sơ đồ + tín hiệu + log ---
        giua = ctk.CTkFrame(than, fg_color="transparent"); giua.grid(row=0, column=1, sticky="nsew")
        sd = self.card(giua, "🛤 Sơ đồ băng tải", "theo tín hiệu PLC"); sd.pack(fill="x")
        self.cv = ctk.CTkCanvas(sd, height=210, bg=C["panel"], highlightthickness=0); self.cv.pack(fill="x", padx=12, pady=(0, 10))
        tn = self.card(giua, "🔌 Tín hiệu PLC"); tn.pack(fill="x", pady=10)
        self.dens = {}
        for hang, ds in (("Vào", X_HIEN), ("Ra", Y_HIEN)):
            r = ctk.CTkFrame(tn, fg_color="transparent"); r.pack(fill="x", padx=12, pady=3)
            ctk.CTkLabel(r, text=hang, width=34, anchor="w", font=self.F(11, "bold"), text_color=C["dim"]).pack(side="left")
            for d, chu in ds:
                o = ctk.CTkFrame(r, fg_color="transparent"); o.pack(side="left", padx=(0, 9))
                dd = self.den(o); dd.pack(side="left", padx=(0, 4))
                ctk.CTkLabel(o, text=chu if d.startswith("M") else f"{d} {chu}", font=self.F(11), text_color=C["text"]).pack(side="left")
                self.dens[d] = dd
        r = ctk.CTkFrame(tn, fg_color="transparent"); r.pack(fill="x", padx=12, pady=(3, 10))
        ctk.CTkLabel(r, text="Mã lỗi", width=34, anchor="w", font=self.F(11, "bold"), text_color=C["dim"]).pack(side="left")
        self.p_loi = self.pill(r, "Không lỗi"); self.p_loi.pack(side="left")
        lg = self.card(giua, "📜 Log"); lg.pack(fill="both", expand=True)
        self.log_box = ctk.CTkTextbox(lg, font=self.F(11), fg_color=C["input"], text_color=C["text"], corner_radius=8,
                                      border_width=0, wrap="word")
        self.log_box.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        # --- cột phải: điều khiển ---
        phai = self.card(than, "🎛 Điều khiển hệ thống")
        phai.configure(width=410); phai.pack_propagate(False)
        phai.grid(row=0, column=2, sticky="nsew", padx=(10, 0))
        self.p_estop = ctk.CTkLabel(phai, text="● Dừng khẩn: bình thường", font=self.F(13, "bold"), corner_radius=10,
                                    fg_color=C["green_soft"], text_color=C["green_text"], height=40)
        self.p_estop.pack(fill="x", padx=12, pady=(2, 8))
        seg = ctk.CTkFrame(phai, fg_color=C["soft"], corner_radius=9); seg.pack(fill="x", padx=12)
        self.b_auto = self.nut(seg, "AUTO  (vận hành)", "soft", lambda: self._doi_che_do(True))
        self.b_man = self.nut(seg, "MANUAL", "on", lambda: self._doi_che_do(False))
        self.b_auto.pack(side="left", expand=True, fill="x", padx=3, pady=3)
        self.b_man.pack(side="left", expand=True, fill="x", padx=3, pady=3)
        self.ve_auto = ctk.CTkFrame(phai, fg_color="transparent")
        self.ve_man = ctk.CTkFrame(phai, fg_color="transparent")
        self._dung_auto(self.ve_auto)
        self._dung_manual(self.ve_man)
        self.ve_man.pack(fill="x", padx=12, pady=6)
        # chung: reset, xóa cờ pallet
        cp = ctk.CTkFrame(phai, fg_color="transparent"); cp.pack(fill="x", padx=12, pady=(4, 0), side="bottom")
        self.ve_gl = ctk.CTkFrame(phai, fg_color="transparent")
        self._dung_gia_lap(self.ve_gl)
        cp2 = ctk.CTkFrame(cp, fg_color="transparent"); cp2.pack(fill="x", pady=(0, 10))
        cp2.grid_columnconfigure((0, 1), weight=1)
        self.b_reset = self.nut(cp2, "⟳ RESET", "gray", self.may.reset); self.b_reset.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.b_xoa = self.nut(cp2, "Xóa cờ pallet", "soft", self.may.xoa_co_pallet); self.b_xoa.grid(row=0, column=1, sticky="ew", padx=(3, 0))

    def _sec(self, cha, chu):
        self.ctk.CTkLabel(cha, text=chu.upper(), font=self.F(11, "bold"), text_color=C["dim"], anchor="w").pack(fill="x", pady=(10, 3))

    def _ghi_chu_lbl(self, cha):
        return self.ctk.CTkLabel(cha, text="", font=self.F(11), text_color=C["dis"], anchor="w", justify="left",
                                 wraplength=330, height=16)

    def _dung_manual(self, f):
        ctk = self.ctk
        self._sec(f, "PLC — băng tải & xi lanh")
        self.l_man = self._ghi_chu_lbl(f); self.l_man.pack(fill="x")
        self.hang = {}

        def dong_dk(ma, ten):
            r = ctk.CTkFrame(f, fg_color=C["input"], corner_radius=10); r.pack(fill="x", pady=4)
            tr = ctk.CTkFrame(r, fg_color="transparent"); tr.pack(fill="x", padx=10, pady=(8, 0))
            ctk.CTkLabel(tr, text=ten, font=self.F(12, "bold"), text_color=C["text"], anchor="w").pack(side="left")
            p = self.pill(tr); p.pack(side="left", padx=8)
            b = self.nut(tr, "", "primary", lambda: self._bam(ma), width=104, height=30); b.pack(side="right")
            gc = self._ghi_chu_lbl(r); gc.pack(fill="x", padx=10, pady=(2, 6))
            self.hang[ma] = (p, b, gc)
        dong_dk("bang", "Băng tải")
        r = ctk.CTkFrame(f, fg_color="transparent"); r.pack(fill="x", pady=4)
        r.grid_columnconfigure((0, 1), weight=1)
        self.b_cap = self.nut(r, "⇥ Cấp 1 PCB", "soft", lambda: self._bam("cap")); self.b_cap.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.b_dtc = self.nut(r, "⏹ Dừng tất cả", "red", self._dung_tat_ca); self.b_dtc.grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self.gc_cap = self._ghi_chu_lbl(f); self.gc_cap.pack(fill="x")
        dong_dk("chan", "Xi lanh 1 · chặn (mặc định RA)")
        dong_dk("nguon", "Xi lanh 2 · cấp nguồn PCB")
        self.ctk.CTkLabel(f, text="Khóa an toàn (trong PLC): băng không chạy khi đang hạ nguồn PCB; không hạ nguồn khi "
                          "băng chạy; không cấp PCB khi băng chạy. Dừng khẩn luôn cắt.", font=self.F(11),
                          text_color=C["dis"], wraplength=340, justify="left", anchor="w").pack(fill="x", pady=(6, 0))

    def _dung_auto(self, f):
        ctk = self.ctk
        self._sec(f, "Chế độ tự động")
        self.b_start = self.nut(f, "▶ START", "green", self._start, height=40); self.b_start.pack(fill="x", pady=(2, 4))
        r = ctk.CTkFrame(f, fg_color="transparent"); r.pack(fill="x")
        r.grid_columnconfigure((0, 1), weight=1)
        self.b_stop = self.nut(r, "■ STOP (sau chu kỳ)", "red", self.may.dung_sau); self.b_stop.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ctk.CTkLabel(r, text="Chờ bước 2 tối đa (s)", font=self.F(11), text_color=C["dim"]).grid(row=0, column=1, sticky="w", padx=(6, 0))
        self.e_n = ctk.CTkEntry(r, width=50, font=self.F(12), fg_color=C["input"], border_color=C["border"], text_color=C["text"])
        self.e_n.insert(0, "60"); self.e_n.grid(row=0, column=1, sticky="e")
        self.l_auto = self._ghi_chu_lbl(f); self.l_auto.pack(fill="x", pady=(6, 0))
        # --- kết quả kiểm tra (nút tay; sau này tin từ Raspberry Pi) ---
        self._sec(f, "Kết quả kiểm tra PCB")
        kq = ctk.CTkFrame(f, fg_color=C["input"], corner_radius=10); kq.pack(fill="x")
        self.l_kq = ctk.CTkLabel(kq, text="", font=self.F(12, "bold"), text_color=C["dim"], anchor="w")
        self.l_kq.pack(fill="x", padx=10, pady=(8, 4))
        r2 = ctk.CTkFrame(kq, fg_color="transparent"); r2.pack(fill="x", padx=10, pady=(0, 6))
        r2.grid_columnconfigure((0, 1), weight=1)
        self.b_dat = self.nut(r2, "✔ ĐẠT", "green", lambda: self._ket_qua(True), height=44)
        self.b_dat.grid(row=0, column=0, sticky="ew", padx=(0, 3))
        self.b_ng = self.nut(r2, "✖ LỖI", "red", lambda: self._ket_qua(False), height=44)
        self.b_ng.grid(row=0, column=1, sticky="ew", padx=(3, 0))
        self.l_dem = ctk.CTkLabel(kq, text="", font=self.F(12), text_color=C["text"], anchor="w")
        self.l_dem.pack(fill="x", padx=10, pady=(0, 8))
        ctk.CTkLabel(f, text="LỖI 1: thả PCB, không cấp nguồn · chờ bước 2 quá giờ tính Lỗi 2 · nút tủ: START chạy, "
                     "STOP dừng ngay, RESET xóa lỗi (ở MANUAL START bị khóa).",
                     font=self.F(11), text_color=C["dis"], wraplength=380, justify="left", anchor="w").pack(fill="x", pady=(4, 0))
        # --- cài đặt thời gian (v13: lưu trong PLC D200/D201) – một hàng cho gọn ---
        self._sec(f, "Thời gian (lưu trong PLC)")
        tg = ctk.CTkFrame(f, fg_color=C["input"], corner_radius=10); tg.pack(fill="x")
        self.e_tg = {}
        for k, (ten, chu) in enumerate((("B1_EXTRA_T", "Thêm sau B1"), ("BELT_TIMEOUT_T", "Quá giờ băng"))):
            ctk.CTkLabel(tg, text=chu, font=self.F(11), text_color=C["text"]).grid(row=0, column=2 * k, padx=(8, 2), pady=6)
            e = ctk.CTkEntry(tg, width=46, font=self.F(12), fg_color=C["panel"], border_color=C["border"], text_color=C["text"])
            e.insert(0, f"{GIOI_HAN[ten][2] / 10:g}"); e.grid(row=0, column=2 * k + 1, pady=6)
            self.e_tg[ten] = e
        self.b_tg = self.nut(tg, "Ghi", "primary", self._ghi_tg, height=28, width=52)
        self.b_tg.grid(row=0, column=4, padx=(8, 8), pady=6)
        self.l_tg = self._ghi_chu_lbl(f); self.l_tg.pack(fill="x")
        self._tg_da_nap = False

    def _dung_gia_lap(self, f):
        ctk = self.ctk
        self._sec(f, "Giả lập (thay thao tác tay trên máy)")
        r = ctk.CTkFrame(f, fg_color="transparent"); r.pack(fill="x")
        r.grid_columnconfigure((0, 1), weight=1)
        self.b_gl_goc = self.nut(r, "Giữ RESET 3 s (gốc)", "soft", lambda: self._gl("giu_reset", 3.3), height=28)
        self.b_gl_goc.grid(row=0, column=0, sticky="ew", padx=(0, 3), pady=2)
        self.b_gl_lay = self.nut(r, "Lấy pallet ở B2", "soft", lambda: self._gl("lay_pallet_b2"), height=28)
        self.b_gl_lay.grid(row=0, column=1, sticky="ew", padx=(3, 0), pady=2)
        self.b_gl_es = self.nut(r, "Nhấn / nhả dừng khẩn", "soft", self._gl_estop, height=28)
        self.b_gl_es.grid(row=1, column=0, sticky="ew", padx=(0, 3), pady=2)
        self.v_tu_lay = ctk.BooleanVar(value=False)
        ctk.CTkCheckBox(r, text="Tự lấy pallet ở B2", variable=self.v_tu_lay, font=self.F(11), text_color=C["text"],
                        command=lambda: setattr(self.may, "tu_lay_pallet", self.v_tu_lay.get()),
                        checkbox_width=18, checkbox_height=18).grid(row=1, column=1, sticky="w", padx=(6, 0))

    # ---------------- hành động ----------------
    def _ket_noi_that(self):
        try:
            self.may.ket_noi(self.cbo.get())
        except Exception as e:                                  # noqa: BLE001
            self._q_gui.put(("log", "ERROR", f"Không mở được {self.cbo.get()}: {e}"))

    def _ket_noi_gia_lap(self):
        try:
            self.may.ket_noi(gia_lap=True)
        except Exception as e:                                  # noqa: BLE001
            self._q_gui.put(("log", "ERROR", f"Không chạy được giả lập: {e}"))

    def _ngat(self):
        m = self.may

        def lam():                                             # luồng phụ: không chặn giao diện
            if m.da_ket_noi:
                m.dong_an_toan()                               # PLC về Dừng, tắt M10 → không báo mất nhịp PC
            m.ngat()
            self._q_gui.put(("log", "INFO", "Đã đưa PLC về Dừng và ngắt kết nối."))
        threading.Thread(target=lam, daemon=True).start()

    def _doi_che_do(self, auto):
        try:
            self.may.dat_lien_ket(auto)
        except Loi as e:
            self._q_gui.put(("log", "WARN", str(e)))
        self._doi_bang()                                       # đổi bảng ngay, không chờ vòng cập nhật

    def _doi_bang(self):
        m = self.may
        if m.lien_ket and not self.ve_auto.winfo_ismapped():
            self.ve_man.pack_forget(); self.ve_auto.pack(fill="x", padx=12, pady=6)
        if not m.lien_ket and not self.ve_man.winfo_ismapped():
            self.ve_auto.pack_forget(); self.ve_man.pack(fill="x", padx=12, pady=6)

    def _dung_tat_ca(self):
        self.may.dung_tat_ca()
        for ma in ("bang", "chan", "nguon"):
            self._cho_xac_nhan.pop(ma, None)

    def _start(self):
        try:
            self.may.gioi_han_b2 = max(5.0, float(self.e_n.get().replace(",", ".")))
        except ValueError:
            self.may.gioi_han_b2 = 60.0
            self._q_gui.put(("log", "WARN", "Số giây không hợp lệ – dùng 60 s."))
        try:
            self.may.bat_dau_tu_dong()
        except Loi as e:
            self._q_gui.put(("log", "WARN", f"Không START: {e}"))

    def _ghi_tg(self):
        try:
            a = float(self.e_tg["B1_EXTRA_T"].get().replace(",", "."))
            b = float(self.e_tg["BELT_TIMEOUT_T"].get().replace(",", "."))
        except ValueError:
            self._q_gui.put(("log", "WARN", "Thời gian không hợp lệ – nhập số giây, ví dụ 2 hoặc 2,5")); return
        ly = self.may.ghi_thoi_gian(a, b)
        if ly:
            self._q_gui.put(("log", "WARN", f"Không ghi thời gian: {ly}"))

    def _ket_qua(self, dat):
        m = self.may
        kq = "OK" if dat else ("NG1" if m.cho_kq == "ngoai_quan" else "NG2")
        if not m.dat_ket_qua(kq):
            self._q_gui.put(("log", "WARN", "Chưa tới bước chờ kết quả – nút không có tác dụng."))

    def _gl(self, ham, *a):
        fx = self.may.fx
        if self.may.gia_lap and fx is not None and hasattr(fx, ham):
            getattr(fx, ham)(*a)

    def _gl_estop(self):
        fx = self.may.fx
        if self.may.gia_lap and fx is not None:
            self._gl("dat_dung_khan", self.may.b("X0"))

    def _trang_thai_dong(self, ma):
        """(đang bật thật?, đang chuyển?) theo tín hiệu PLC."""
        m = self.may
        if ma == "bang":
            return m.b("Y2"), False
        if ma == "chan":
            if m.b("STOPPER_OUT"):
                return True, False
            if m.b("STOPPER_IN"):
                return False, False
            return not m.b("Y3"), True                      # v8/v9: Y3 có điện = đang thả (về)
        if ma == "nguon":
            if m.b("CONTACT_LOW"):
                return True, False
            if m.b("CONTACT_UP"):
                return False, False
            return m.b("Y4"), True
        return False, False

    def _bam(self, ma):
        m = self.may
        if ma == "cap":
            self._cho_xac_nhan["cap"] = (True, time.time() + 3.0)
            self._ghi_chu["cap"] = ("Đang gửi lệnh cấp…", C["dim"], time.time() + 3)
            m.thu_cap_phoi()
            return
        # mục tiêu = ngược với mục tiêu đang chờ (nếu có) hoặc ngược trạng thái lệnh hiện tại
        if ma in self._cho_xac_nhan:
            muc_tieu = not self._cho_xac_nhan[ma][0]
        else:
            muc_tieu = not m.lenh_bat(ma)
        self._cho_xac_nhan[ma] = (muc_tieu, time.time() + 2.5)
        self._ghi_chu[ma] = ("Đang gửi…", C["dim"], time.time() + 2.5)
        {"bang": m.thu_bang, "chan": m.thu_chan, "nguon": m.thu_nguon}[ma](muc_tieu)
        self._ve_manual()                                      # nút liên quan mở/khóa ngay, không chờ vòng 120 ms

    # ---------------- vòng cập nhật (luồng giao diện, không chặn) ----------------
    def _cap_nhat(self):
        m = self.may
        now = time.time()
        # kết quả lệnh + log
        try:
            while True:
                ev = self._q_gui.get_nowait()
                if ev[0] == "log":
                    self.log_box.insert("end", f"{time.strftime('%H:%M:%S')}  {ev[1]:5}  {ev[2]}\n")
                    self.log_box.see("end")
                else:
                    _, ma, ok, s = ev
                    if not ok:
                        self._cho_xac_nhan.pop(ma, None)
                        self._ghi_chu[ma] = (s, C["red_text"], now + 6)
        except queue.Empty:
            pass
        # thanh trên
        chu, mau = m.trang_thai()
        bg, fg = PILL[mau]
        self.dat(self.p_tt, text=chu, fg_color=C[bg], text_color=C[fg])
        if not m.da_ket_noi:
            self.dat_pill(self.p_kn, "○ chưa kết nối", "gray")
        else:
            self.dat_pill(self.p_kn, "● Giả lập" if m.gia_lap else f"● PLC {self.cbo.get()}",
                          "red" if (m.luong and m.luong.loi_doc) else ("amber" if m.gia_lap else "green"))
        # dừng khẩn
        if m.da_ket_noi and m.snap and not m.b("X0"):
            self.dat(self.p_estop, text="⛔ DỪNG KHẨN ĐANG TÁC ĐỘNG", text_color="#ffffff",
                     fg_color=C["red"] if int(now * 2.5) % 2 else C["red_h"])
        else:
            self.dat(self.p_estop, text="● Dừng khẩn: bình thường", fg_color=C["green_soft"], text_color=C["green_text"])
        # chế độ
        self.kieu_nut(self.b_auto, "on" if m.lien_ket else "soft")
        self.kieu_nut(self.b_man, "soft" if m.lien_ket else "on")
        self._doi_bang()
        if m.gia_lap and not self.ve_gl.winfo_ismapped():
            self.ve_gl.pack(fill="x", padx=12, side="bottom")
        if not m.gia_lap and self.ve_gl.winfo_ismapped():
            self.ve_gl.pack_forget()
        self._ve_manual(now)
        # AUTO
        ly = m.ly_do_khong_start()
        self.dat(self.b_start, state="disabled" if ly else "normal", text="▶ START" if not m.auto_chay else "● ĐANG CHẠY…")
        self.kieu_nut(self.b_start, "off" if ly else "green")
        self.dat(self.b_stop, state="normal" if (m.auto_chay and not m.dung_sau_chu_ky) else "disabled")
        self.kieu_nut(self.b_stop, "red" if (m.auto_chay and not m.dung_sau_chu_ky) else "off")
        if m.auto_chay:
            t = f"Đang chạy: {m.buoc}" + (" · sẽ dừng sau chu kỳ này" if m.dung_sau_chu_ky else "")
            self.dat(self.l_auto, text=t, text_color=C["green_text"])
        elif m.buoc_loi:
            self.dat(self.l_auto, text=f"Đã dừng do lỗi ở bước '{m.buoc_loi}' – xem Log, bấm RESET", text_color=C["red_text"])
        else:
            self.dat(self.l_auto, text=("⚠ " + ly) if (ly and m.lien_ket) else "Sẵn sàng – bấm START.",
                     text_color=C["amber_text"] if ly else C["green_text"])
        # cài đặt thời gian: hiện giá trị trong PLC; lần đầu đọc được thì nạp vào ô nhập
        tg = m.thoi_gian_plc() if m.da_ket_noi else None
        if tg:
            if not self._tg_da_nap:
                for ten, giay in zip(("B1_EXTRA_T", "BELT_TIMEOUT_T"), tg):
                    self.e_tg[ten].delete(0, "end"); self.e_tg[ten].insert(0, f"{giay:g}")
                self._tg_da_nap = True
            self.dat(self.l_tg, text=f"Trong PLC: chạy thêm {tg[0]:g} s · quá giờ {tg[1]:g} s", text_color=C["dim"])
        else:
            self._tg_da_nap = False
            self.dat(self.l_tg, text="Chưa đọc được từ PLC", text_color=C["dis"])
        cho_ghi = m.da_ket_noi and m.b("ST_STOP") and not m.auto_chay
        self.dat(self.b_tg, state="normal" if cho_ghi else "disabled"); self.kieu_nut(self.b_tg, "primary" if cho_ghi else "off")
        # kết quả kiểm tra
        ck = m.cho_kq if m.auto_chay else None
        if ck == "ngoai_quan":
            self.dat(self.l_kq, text="▶ PCB ở trạm camera – nhập kết quả NGOẠI QUAN", text_color=C["accent_text"])
            self.dat(self.b_dat, text="✔ Ngoại quan ĐẠT → cấp nguồn"); self.dat(self.b_ng, text="✖ LỖI 1 → thả PCB")
        elif ck == "chuc_nang":
            self.dat(self.l_kq, text="▶ Đang cấp nguồn PCB – nhập kết quả CHỨC NĂNG", text_color=C["accent_text"])
            self.dat(self.b_dat, text="✔ Chức năng ĐẠT"); self.dat(self.b_ng, text="✖ LỖI 2 (chức năng)")
        else:
            self.dat(self.l_kq, text="Chưa có PCB chờ kết quả", text_color=C["dim"])
            self.dat(self.b_dat, text="✔ ĐẠT"); self.dat(self.b_ng, text="✖ LỖI")
        self.dat(self.b_dat, state="normal" if ck else "disabled"); self.kieu_nut(self.b_dat, "green" if ck else "off")
        self.dat(self.b_ng, state="normal" if ck else "disabled"); self.kieu_nut(self.b_ng, "red" if ck else "off")
        d = m.dem
        self.dat(self.l_dem, text=f"Đạt: {d['OK']}   ·   Lỗi 1: {d['NG1']}   ·   Lỗi 2: {d['NG2']}")
        # chung
        for b in (self.b_reset, self.b_xoa):
            self.dat(b, state="normal" if m.da_ket_noi else "disabled")
        for b in (self.b_gl_goc, self.b_gl_lay, self.b_gl_es):
            self.dat(b, state="normal" if m.gia_lap else "disabled")
        self.dat(self.b_kn, state="disabled" if m.da_ket_noi else "normal")
        self.dat(self.b_gl, state="disabled" if m.da_ket_noi else "normal")
        self.kieu_nut(self.b_kn, "off" if m.da_ket_noi else "primary")
        # lưu đồ bước
        dang = m.buoc if m.auto_chay else None
        for i, l in enumerate(self.l_buoc):
            ten = BUOC_TU_DONG[i]
            if dang and dang.startswith(ten.split(" (")[0]) or (dang and ten in dang):
                self.dat(l, fg_color=C["green_soft"], text_color=C["green_text"], font=self.F(12, "bold"))
            elif m.buoc_loi and not m.auto_chay and (m.buoc_loi.startswith(ten.split(" (")[0]) or ten in m.buoc_loi):
                self.dat(l, fg_color=C["red_soft"], text_color=C["red_text"], font=self.F(12, "bold"))
            else:
                self.dat(l, fg_color="transparent", text_color=C["dim"] if m.lien_ket else C["dis"], font=self.F(12))
        self.dat(self.card_phai_text(), text=f"Đã xong: {m.chu_ky} PCB")
        self.dat(self.l_che_do, text="Đang ở MANUAL: lưu đồ chỉ chạy ở AUTO." if not m.lien_ket else
                 "Bước đang chạy tô xanh; bước lỗi tô đỏ.")
        # tín hiệu
        for d, dd in self.dens.items():
            on = m.b(d)
            if d == "X0":
                mau = C["green"] if on else (C["red"] if m.snap else C["off"])
            elif d == "Y7":
                mau = C["red"] if on else C["off"]
            elif d == "Y5":
                mau = C["amber"] if on else C["off"]
            else:
                mau = C["green"] if on else C["off"]
            self.dat(dd, fg_color=mau)
        lt = m.loi_text()
        self.dat_pill(self.p_loi, lt if lt else "Không lỗi", "red" if lt else "gray")
        self._ve_so_do()
        self.app.after(120, self._cap_nhat)

    def card_phai_text(self):
        return self.l_buoc[0].master.phai

    def _ve_manual(self, now=None):
        m = self.may
        now = now or time.time()
        # MANUAL
        khoa = m.ly_do_khoa_manual()
        if khoa:
            chu_man, mau_man = "⚠ " + khoa, C["amber_text"]
        elif m.b("CFG_INV_B1"):
            chu_man, mau_man = "⚠ M400 = 1: PLC đang hiểu B1 là cảm biến THƯỜNG MỞ – đặt M400 = 0 trong GX Works2", C["red_text"]
        else:
            chu_man, mau_man = "PLC đang DỪNG, không lỗi – điều khiển tay được. Chặn mặc định RA. (START trên tủ bị khóa)", C["green_text"]
        self.dat(self.l_man, text=chu_man, text_color=mau_man)
        for ma, (p, b, gc) in self.hang.items():
            bat, chuyen = self._trang_thai_dong(ma)
            cho = self._cho_xac_nhan.get(ma)
            if cho and m.lenh_bat(ma) == cho[0] and (bat == cho[0] and not chuyen):
                self._cho_xac_nhan.pop(ma, None); self._ghi_chu.pop(ma, None); cho = None
            elif cho and now > cho[1]:
                self._cho_xac_nhan.pop(ma, None)
                self._ghi_chu[ma] = ("PLC chưa làm theo: " + (khoa or self._ly_do_khoa(ma) or "kiểm tra PLC / dây"),
                                     C["red_text"], now + 6)
                cho = None
            if ma == "bang":
                self.dat_pill(p, "ĐANG CHẠY" if bat else "DỪNG", "green" if bat else "gray")
                muc = not m.b("MAN_BELT")
                chu_nut, kieu = ("⏵ Chạy", "primary") if muc else ("⏹ Dừng", "red")
            elif ma == "chan":
                self.dat_pill(p, ("đang chạy…" if chuyen else ("ĐÃ RA" if bat else "ĐÃ VỀ")),
                              "amber" if chuyen else ("green" if bat else "gray"))
                muc = not m.lenh_bat("chan")                    # True: lệnh hiện là 'về' -> nút đưa RA
                chu_nut, kieu = ("▼ Ra (chặn)", "primary") if muc else ("▲ Về (thả)", "on")
            else:
                self.dat_pill(p, ("đang chạy…" if chuyen else ("ĐÃ HẠ" if bat else "ĐÃ NÂNG")),
                              "amber" if chuyen else ("green" if bat else "gray"))
                muc = not m.b("MAN_CONTACT")
                chu_nut, kieu = ("▼ Hạ", "primary") if muc else ("▲ Nâng", "on")
            if cho:
                chu_nut = "… đang gửi"
            khoa_dong = khoa or (None if cho else self._ly_do_khoa(ma))
            self.dat(b, text=chu_nut)
            self.kieu_nut(b, "off" if khoa_dong else kieu)
            self.dat(b, state="disabled" if khoa_dong else "normal")
            g = self._ghi_chu.get(ma)
            if g and now > g[2]:
                self._ghi_chu.pop(ma, None); g = None
            if g:
                self.dat(gc, text=g[0], text_color=g[1])
            else:
                lk = None if khoa else self._ly_do_khoa(ma)
                self.dat(gc, text=("Khóa: " + lk) if lk else "", text_color=C["amber_text"])
        # cấp PCB
        cap_khoa = khoa or self._ly_do_khoa("cap")
        self.dat(self.b_cap, state="disabled" if cap_khoa else "normal")
        self.kieu_nut(self.b_cap, "off" if cap_khoa else "primary")
        self.dat(self.b_dtc, state="disabled" if not m.da_ket_noi or m.lien_ket else "normal")
        self.kieu_nut(self.b_dtc, "off" if (not m.da_ket_noi or m.lien_ket) else "red")
        cho = self._cho_xac_nhan.get("cap")
        if cho and m.b("FEED_BUSY"):
            self._cho_xac_nhan.pop("cap", None); self._ghi_chu["cap"] = ("Đang cấp PCB (phát xung)…", C["green_text"], now + 30)
        if "cap" in self._ghi_chu and self._ghi_chu["cap"][0].startswith("Đang cấp") and not m.b("FEED_BUSY") \
                and "cap" not in self._cho_xac_nhan:
            self._ghi_chu["cap"] = ("Đã cấp 1 PCB.", C["green_text"], now + 4)
        g = self._ghi_chu.get("cap")
        if g and now > g[2]:
            self._ghi_chu.pop("cap", None); g = None
        if g:
            self.dat(self.gc_cap, text=g[0], text_color=g[1])
        else:
            lk = None if khoa else self._ly_do_khoa("cap")
            self.dat(self.gc_cap, text=("Khóa: " + lk) if lk else "", text_color=C["amber_text"])

    def _lenh_hien(self, ma):
        """Bit lệnh M22/M23/M24 theo ý người bấm: lệnh đang chờ xác nhận được tính là đã có."""
        cho = self._cho_xac_nhan.get(ma)
        if cho:
            return cho[0]
        return self.may.lenh_bat(ma)

    def _ly_do_khoa(self, ma):
        m = self.may
        if ma == "bang" and not self._lenh_hien("bang") and self._lenh_hien("nguon"):
            return "xi lanh nguồn PCB đang hạ – nâng trước khi chạy băng"
        if ma == "bang" and not self._lenh_hien("bang") and m.b("B2_SEEN"):
            return "CB2 đang có PCB – lấy ra trước khi chạy băng (PLC v14 tự dừng băng ở CB2)"
        if ma == "nguon" and not self._lenh_hien("nguon") and self._lenh_hien("bang"):
            return "băng đang chạy – dừng băng trước khi hạ nguồn"
        if ma == "cap":
            if not m.da_ket_noi or m.lien_ket:
                return None
            if self._lenh_hien("bang") or (m.b("Y2") and "bang" not in self._cho_xac_nhan):
                return "băng đang chạy – không cấp PCB"
            if m.b("FEED_BUSY"):
                return "đang cấp PCB"
        return None

    # ---------------- sơ đồ băng tải ----------------
    def _ve_so_do(self):
        m = self.may
        cv = self.cv
        w = max(cv.winfo_width(), 600)
        trang = (m.b("Y2"), m.b("B1_SEEN"), m.b("X11"), m.b("STOPPER_OUT") and not m.b("Y3"), m.b("STOPPER_OUT"),
                 m.b("CONTACT_LOW"), m.b("Y4"), m.b("FEED_BUSY"), m.b("Y0"), bool(m.snap), w,
                 int(time.time() * 6) % 4 if m.b("Y2") else 0)
        if self._cu.get("so_do") == trang:
            return
        self._cu["so_do"] = trang
        bang, b1, b2, van_chan, chan_ra, nguon_ha, van_nguon, cap, xung, co, _, pha = trang
        cv.delete("all")
        x0, x1, yb = 150, w - 40, 135
        # bộ cấp phôi
        cv.create_rectangle(20, 70, 120, 160, outline=C["border"], width=2, fill=C["green_soft"] if cap else C["input"])
        cv.create_text(70, 92, text="Bộ cấp PCB", font=("Segoe UI", 10, "bold"), fill=C["text"])
        cv.create_text(70, 112, text="động cơ bước", font=("Segoe UI", 9), fill=C["dim"])
        cv.create_text(70, 138, text="ĐANG CẤP" if cap else "nghỉ", font=("Segoe UI", 9, "bold"),
                       fill=C["green_text"] if cap else C["dis"])
        # băng
        cv.create_rectangle(x0, yb - 14, x1, yb + 14, outline=C["border"], width=2, fill=C["accent_soft"] if bang else C["input"])
        for i in range(x0 + 10 + pha * 8, x1 - 10, 32):
            cv.create_text(i, yb, text="›", font=("Segoe UI", 16, "bold"), fill=C["accent"] if bang else C["off"])
        cv.create_text(x0, yb + 32, text="Băng tải: " + ("ĐANG CHẠY" if bang else "dừng"), anchor="w",
                       font=("Segoe UI", 10, "bold"), fill=C["accent_text"] if bang else C["dim"])
        # trạm camera B1 + xi lanh chặn + xi lanh nguồn
        xs = x0 + (x1 - x0) * 0.45
        cv.create_text(xs, 18, text="TRẠM KIỂM TRA (B1)", font=("Segoe UI", 9, "bold"), fill=C["dim"])
        # xi lanh nguồn (trên)
        cv.create_rectangle(xs - 22, 28, xs + 22, 52, outline=C["border"], width=2, fill=C["amber_soft"] if van_nguon else C["input"])
        cv.create_text(xs, 40, text="XL2", font=("Segoe UI", 9, "bold"), fill=C["text"])
        y_kim = yb - 20 if nguon_ha else 70
        cv.create_line(xs, 52, xs, y_kim, width=4, fill=C["amber"] if van_nguon else C["dis"])
        cv.create_text(xs + 30, 64, text="nguồn PCB: " + ("HẠ" if nguon_ha else "nâng"), anchor="w", font=("Segoe UI", 9),
                       fill=C["amber_text"] if nguon_ha else C["dim"])
        # thanh chặn (dưới băng, nhô lên khi ra)
        xc = xs + 34
        cv.create_rectangle(xc - 6, yb + 14 if not chan_ra else yb - 26, xc + 6, yb + 44, outline="",
                            fill=C["red"] if van_chan else C["dis"])
        cv.create_text(xc + 12, yb + 52, text="XL1 chặn: " + ("RA" if chan_ra else "về"), anchor="w", font=("Segoe UI", 9),
                       fill=C["red_text"] if chan_ra else C["dim"])
        # cảm biến B1
        cv.create_oval(xs - 40, yb - 52, xs - 24, yb - 36, outline="", fill=C["green"] if b1 else C["off"])
        cv.create_text(xs - 32, yb - 62, text="B1", font=("Segoe UI", 9, "bold"), fill=C["text"])
        if b1:
            cv.create_rectangle(xs - 20, yb - 12, xs + 26, yb + 12, fill="#a7f3d0", outline=C["green"], width=2)
            cv.create_text(xs + 3, yb, text="PCB", font=("Segoe UI", 8, "bold"), fill=C["green_text"])
        # vị trí gắp B2
        xg = x1 - 70
        cv.create_text(xg, 18, text="VỊ TRÍ GẮP (B2)", font=("Segoe UI", 9, "bold"), fill=C["dim"])
        cv.create_oval(xg - 8, yb - 52, xg + 8, yb - 36, outline="", fill=C["green"] if b2 else C["off"])
        cv.create_text(xg, yb - 62, text="B2", font=("Segoe UI", 9, "bold"), fill=C["text"])
        if b2:
            cv.create_rectangle(xg - 23, yb - 12, xg + 23, yb + 12, fill="#a7f3d0", outline=C["green"], width=2)
            cv.create_text(xg, yb, text="PCB", font=("Segoe UI", 8, "bold"), fill=C["green_text"])
        if not co:
            cv.create_rectangle(0, 0, w, 210, fill=C["panel"], stipple="gray50", outline="")
            cv.create_text(w / 2, 100, text="Chưa có tín hiệu PLC", font=("Segoe UI", 12, "bold"), fill=C["dim"])

    def dong(self):
        """Chống đóng nhầm: đang chạy tự động / còn lệnh thử tay thì hỏi; đồng ý thì đưa PLC về Dừng an toàn."""
        m = self.may
        dang_chay = m.da_ket_noi and (m.auto_chay or m.b("ST_AUTO") or m.b("ST_CYCLE_STOP")
                                      or m.b("MAN_BELT") or m.b("MAN_CONTACT") or m.b("Y2"))
        if dang_chay and not self._hoi("Đang chạy",
                                       "Hệ thống đang chạy.\nĐóng giao diện sẽ DỪNG băng tải và đưa PLC về Dừng.\n\nĐóng?"):
            return
        if m.da_ket_noi:
            m.dong_an_toan()
        m.ngat()
        self.app.destroy()

    def _hoi(self, tieu_de, noi_dung):
        from tkinter import messagebox
        return messagebox.askyesno(tieu_de, noi_dung, parent=self.app, icon="warning")

    def chay(self):
        self.app.mainloop()


def main():
    UI().chay()


if __name__ == "__main__":
    main()
