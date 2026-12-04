# PLC – băng tải kiểm tra PCB (Mitsubishi FX0N-40MT, chương trình v14)

PLC điều khiển băng tải, bộ cấp PCB (động cơ bước), 2 xi lanh (chặn PCB, cấp nguồn PCB), đèn báo và dừng khẩn.
PC là máy chủ: ra lệnh từng bước qua bit M. PLC thực hiện lệnh, tự liên động an toàn và báo trạng thái về PC.
PC nối với PLC qua cổng lập trình (RS422, bộ chuyển USB–RS422 → cổng COM, 9600 baud, 7E1).

## File trong thư mục

| File | Nội dung |
|---|---|
| `M1M2M3_FX0N_v14.csv` | **Bản hiện hành** – chương trình ladder (503 step). Nhập vào GX Works2 rồi nạp xuống PLC |
| `M1M2M3_FX0N_v14_COMMENT.csv` | Chú thích từng địa chỉ của v14 (giống v13) |
| `M1M2M3_FX0N_v13.csv` | Bản trước (502 step), giữ theo `huongdan.md` |
| `M1M2M3_FX0N_v13_COMMENT.csv` | Chú thích từng địa chỉ (nhập kèm vào GX Works2) |
| `dia_chi_v14.py`, `dia_chi_v13.py` | Bảng địa chỉ cho chương trình PC (v14 = v13, chỉ đổi tên chương trình): tên → địa chỉ (`A["BELT_B1"] == "M17"`…), mã lỗi `D0_TEXT`, `D1_TEXT` |
| `fx0n_pc.py` | Thư viện giao tiếp FX0N qua cổng lập trình: đọc bit/thanh ghi, ghi bit, đọc nhiều bit một lần (`read_many`) |
| `fx0n_sim.py` | PLC giả lập để thử giao diện không cần máy. Cần thêm bộ thông dịch `plc.py`, `sim.py` (chưa có trên repo) |
| `thu_bo_phan.py` | Giao diện vận hành băng tải: chạy AUTO, nhập kết quả Đạt / Lỗi, điều khiển tay từng bộ phận |
| `ban_ve_dien/So_do_dien_FX0N_TCVN.qet` | Bản vẽ điện theo tủ thật (QElectroTech, 9 tờ: danh mục, chú giải + I/O, nguồn, dừng khẩn + van, ngõ vào, ngõ ra, động lực, nguồn robot, sơ đồ tổng thể A3). Ký hiệu riêng đã nhúng trong file |
| `luu_do/Luu_do_PLC_v14.drawio` | Lưu đồ chương trình PLC v14 và giao diện vận hành (mở bằng draw.io, 6 trang) |

Chạy giao diện: `pip install customtkinter pyserial`, rồi `python thu_bo_phan.py`, chọn cổng COM, bấm **Kết nối PLC**.
Mỗi lúc chỉ **một** chương trình được dùng cổng COM, nên phải đóng GX Works2 trước.

## Ngõ vào / ngõ ra

| Ngõ vào | Ý nghĩa |
|---|---|
| X0 | Dừng khẩn: tiếp điểm NO của rơ-le an toàn KA1 (1 = bình thường) |
| X1 | Nút Start trên tủ |
| X2 | Nút Reset (giữ 3 s khi Dừng = xác nhận gốc bộ cấp PCB) |
| X4 | Cảm biến B1 – trạm camera / thanh chặn. **Thường đóng**: 0 = có PCB |
| X5 | Nút Stop trên tủ (dừng ngay) |
| X11 | Cảm biến B2 – vị trí gắp |
| X3 | Dự phòng (đã bỏ lỗi biến tần) |

| Ngõ ra | Thiết bị | Ghi chú |
|---|---|---|
| Y0 | Xung PUL driver bước (PLSY) | Mỗi lần cấp 1600 xung, 1000 Hz |
| Y1 | DIR driver bước | Không dùng (động cơ quay một chiều) |
| Y2 | Chạy băng tải (biến tần) | |
| Y3 | Van xi lanh chặn (4GB119, 5/2 một cuộn) | **Có điện = thả chặn**, không điện = chặn RA |
| Y4 | Van xi lanh cấp nguồn PCB | Có điện = hạ, cấp nguồn |
| Y5 / Y6 / Y7 | Đèn vàng / xanh / đỏ | Sáng: Dừng / Tự động / lỗi. Nháy: chờ lấy PCB ở B2 / dừng cuối chu kỳ / dừng khẩn |

Y0–Y4 chỉ bật khi X0 = 1. Xi lanh không có công tắc hành trình: vị trí "đã ra / đã hạ" được **ước lượng** theo thời gian 1 s.

## Địa chỉ giao tiếp PC ↔ PLC

**PC ghi** (bit xung: PC ghi 1, PLC tự xóa):

| Bit | Lệnh |
|---|---|
| M10 | PC cho phép chạy (giữ). Tắt M10 thì PLC không nhận Start |
| M11 | PC Stop (giữ): dừng sau chu kỳ |
| M12 / M13 | Start / Reset (xung) |
| M14 | Nhịp PC, gửi ≤ 1 s/lần. Khi M10 = 1 mà mất nhịp 5 s → lỗi |
| M15 | PC báo lỗi, dừng ngay (xung) |
| M16 | Cấp 1 PCB (xung) |
| M17 | Đóng chặn, băng chạy tới B1 (xung). PLC dừng băng 2 s sau khi B1 thấy PCB |
| M18 | Băng chạy tới B2 (xung) |
| M19 | Hạ xi lanh cấp nguồn (giữ 1 trong suốt thời gian cần nguồn) |
| M20 | Nâng nguồn + thả chặn (xung) |
| M21 | Đã lấy pallet ở B2, xóa cờ pallet (xung) |
| M22 / M23 / M24 / M25 | Điều khiển tay khi Dừng: băng / thả chặn / hạ nguồn / cấp 1 PCB |

**PLC báo**:

| Bit | Ý nghĩa |
|---|---|
| M30 / M31 | Có lỗi / đang dừng khẩn |
| M34 / M35 / M36 | Dừng / Tự động / Dừng cuối chu kỳ |
| M37 | Đã xác nhận gốc bộ cấp |
| M41 | Có pallet trên băng |
| M43 | Đã dừng bằng nút Stop |
| M44 | Băng đang chạy |
| M45 | PCB ở trạm camera (B1) |
| M46 | PCB ở vị trí gắp (B2) |
| M47 / M48 | Nguồn đã hạ / chặn đã thả + nguồn đã nâng |
| M49–M52 | Lệnh M17 / M18 / M20 / M19 đang hợp lệ (gửi khi chưa hợp lệ → lỗi D1 = 4) |
| D0, D1 | Mã lỗi (bảng dưới) |

Bảng đầy đủ nằm trong `dia_chi_v13.py` và file COMMENT.

## Trình tự một PCB (chế độ Tự động)

1. **Start** (nút X1 trên tủ hoặc PC M12). PLC vào Tự động, **băng chạy ngay** để biến tần kịp lên tốc.
2. PC gửi **M16**: bộ cấp đẩy 1 PCB xuống băng, PLC bật cờ có pallet (M41).
3. PC gửi **M17**: chặn RA, băng chạy tới B1, chạy thêm 2 s cho PCB tì sát chặn, rồi dừng. PLC báo **M45**.
4. **Kiểm tra ngoại quan** (Raspberry Pi / người vận hành):
   - **Đạt**: PC giữ **M19 = 1**, xi lanh hạ và cấp nguồn PCB (M47). Kiểm tra chức năng, xong thì M19 = 0.
   - **Lỗi 1** (ngoại quan): không cấp nguồn, chuyển thẳng sang bước 5.
5. PC gửi **M20**: nâng nguồn, thả chặn (M48). Sau đó PC gửi **M18**: băng chạy tới B2, dừng, chặn RA lại, PLC báo **M46**.
6. Lấy pallet ở B2, PC gửi **M21**. Quay lại bước 2.

**Dừng và lỗi:**
- **Stop X5**: dừng ngay, không báo lỗi.
- **PC M11**: dừng sau chu kỳ hiện tại.
- **Dừng khẩn**: cắt mọi ngõ ra. Chặn về RA, nguồn nâng.
- **Reset**: xóa lỗi, đưa xi lanh về an toàn (chặn RA, nguồn nâng).

## Mã lỗi

| D0 | Ý nghĩa |
|---|---|
| 1 | Dừng khẩn (X0 = 0) |
| 2 | Lỗi trạm, xem D1 |

| D1 (khi D0 = 2) | Ý nghĩa |
|---|---|
| 1 | Băng chạy tới B1 quá giờ – D201, mặc định 20 s (PCB không tới camera) |
| 2 | Băng chạy tới B2 quá giờ (D201) |
| 3 | Mất nhịp PC 5 s |
| 4 | Lệnh PC sai điều kiện / sai thứ tự |
| 5 | PC báo lỗi (M15) |
| 6 | Pallet lạ: đang Tự động, chưa cấp phôi (không có cờ pallet) mà B1 hoặc B2 thấy vật quá 3 s |

## Cấu hình giữ khi mất điện

Với máy hiện tại, M400, M401, M404 phải bằng **0**. Kiểm tra bằng GX Works2 → Device Monitor:

| Bit | Khi = 1 |
|---|---|
| M400 | Đảo cảm biến B1 (dùng cảm biến thường mở) |
| M401 | Đảo cảm biến B2 |
| M404 | Bỏ kiểm tra nhịp PC (chỉ để thử) |

Thời gian chỉnh từ PC (đơn vị 0,1 s, ghi bằng `fx0n_pc.FX.write_word`, PLC giữ khi mất điện):

| Thanh ghi | Ý nghĩa | Mặc định | Giới hạn giao diện |
|---|---|---|---|
| D200 | Băng chạy thêm sau khi B1 thấy PCB | 20 (2 s) – nếu = 0 PLC tự đặt lại | 0,1–10 s |
| D201 | Báo lỗi băng quá giờ tới B1/B2 | 200 (20 s) – nếu < 2 s PLC tự đặt lại | 5–60 s |

## Lịch sử phiên bản

| Bản | Thay đổi chính |
|---|---|
| v6 | Thêm nút Stop X5, đánh số lại địa chỉ theo khối |
| v7 | Bỏ cảm biến cửa ra bộ cấp (tin theo số xung); chạy thêm 2 s sau B1; điều khiển tay M22–M25 |
| v8 | Xi lanh chặn mặc định RA (van không điện); bấm Start là băng chạy ngay |
| v9 | Bỏ lỗi biến tần (X3 dự phòng); thêm đèn vàng Y5 |
| v10 | Cảm biến B1 thường đóng; sửa lỗi GX Works2 C9300 (M102 bị SET ở 2 rung) |
| v11 | Làm gọn chương trình (467 step), hành vi giống hệt v10 |
| v12 | Bỏ lỗi phát xung cấp PCB quá lâu (D0 = 3) và 2 bit dự phòng đảo van (M402, M403) |
| v13 | Lỗi pallet lạ (D1 = 6, START bị chặn khi có vật lạ); thời gian chạy thêm sau B1 (D200) và quá giờ băng (D201) chỉnh từ PC; đèn nháy |
| v14 | MANUAL chạy băng (M22) tự dừng khi CB2 thấy PCB (M209): thêm `ANI M209` ở nhánh thử tay rung Y2 (step 470), theo `huongdan.md` |

Chương trình đã chạy thử trên PLC giả lập bằng Python (bộ thông dịch ladder riêng), **không phải GX Simulator**.
Các thời gian cố định (1 s ước lượng xi lanh, 3 s pallet lạ, 5 s mất nhịp) là giá trị đặt sẵn; D200/D201 chỉnh được từ PC.

## v14 – MANUAL chạy băng dừng ở CB2

- Giữ nút chạy băng (M22) mà CB2 thấy PCB thì PLC **dừng băng ngay**, cùng vị trí AUTO dừng. CB2 đang có PCB thì giữ nút không chạy.
- **Lưu ý khi teach điểm Pick:** ở MANUAL xi lanh chặn **mặc định RA**, PCB sẽ bị giữ ở CB1. Phải **thả chặn trước** (M23 = 1, nút "Về (thả)") rồi mới giữ nút chạy băng để PCB tới CB2.
- Kết quả 6 mục thử của `huongdan.md` trên **giả lập** (chưa phải máy thật): đạt cả 6. PCB dừng ở CB2 tại 700,4 mm cả MANUAL lẫn AUTO; bản v13 thì băng vẫn chạy, PCB trôi tới 708 mm. AUTO của v14 trùng v13 hoàn toàn (so song song). **Cần thử lại trên máy thật.**

## Ghi chú cho app master (thư mục `UI/`)

Từ v10 lên v13, mọi tên trong bảng `A` mà app dùng vẫn giữ nguyên địa chỉ. Mã lỗi trạm vẫn là D0 = 2.
Để dùng v13, đổi dòng import trong `UI/comm/plc_link.py`:

```python
from dia_chi_v13 import A, D0_TEXT, D1_TEXT, PROGRAM
```

- Lỗi mới D1 = 6 (pallet lạ) có sẵn chữ trong `D1_TEXT`, `error_text` hiện đúng không cần sửa.
- Có thể đọc / ghi thời gian: `A["B1_EXTRA_T"]` (D200) và `A["BELT_TIMEOUT_T"]` (D201), đơn vị 0,1 s; giới hạn gợi ý ở `GIOI_HAN`. Ghi bằng `fx.write_word("D200", 25)` (hàm mới trong `fx0n_pc.py`), chỉ nên ghi khi PLC đang Dừng.
- `M224` (`FOREIGN_SEEN`) = có vật ở B1/B2 mà không có cờ pallet: PLC chặn START; app nên báo người lấy ra.
- Đèn tủ tự nháy theo trạng thái, app không cần làm gì.
