# P0 — Sửa an toàn logic U2 (13/11/2026, bản hoàn chỉnh)

Ký hiệu: **[XM]** xác minh bằng test/chạy lại; **[ND]** người dùng xác nhận; **[GT]** giả thuyết.
Môi trường: bản sao trong workspace Linux, Python 3.13, OpenCV 5.0.0. Chưa chạy trên `.venv` Windows và Raspberry Pi.

## 1. Quy tắc U2 sau P0 [ND]

| Bằng chứng | Kết quả |
|---|---|
| Mẫu khe thấy dấu rõ ở **đầu chuẩn**: s0 ≥ 0.75 và s0 − s180 ≥ 0.20 | OK |
| Mẫu khe thấy dấu rõ ở **đầu đối diện**: s180 ≥ 0.75 và s180 − s0 ≥ 0.20 | REVERSED |
| Không đủ ở cả hai đầu | UNKNOWN (bắt buộc) |

- Ngưỡng 0.75 / 0.20 là giá trị đang có trong `config_raw.json` (`notch_min_score`) và mặc định `min_gap`; **không hạ ngưỡng**.
- Nhánh cong (`notch_shape_fallback`) chỉ còn là tín hiệu phụ: kết quả của nó ghi vào `curve_state` và `detail` để chẩn đoán, không bao giờ quyết định OK hay REVERSED.
- Nhánh `notch_local_consensus` ("dấu ở đầu chuẩn yếu ⇒ ngược") đã bị xoá; khoá `notch_reversed_max_score` trong config không còn được dùng.

## 2. Lỗi đã tái hiện

1. Nhánh `notch_local_consensus` kết luận U2 ngược khi không thấy dấu. Trên 10 ảnh U2 ngược có nhãn, điểm dấu ở đầu đối diện chỉ 0.39–0.69. [XM]
2. Nhánh cong báo **U2 ngược** cho `normal_2.jpg`, trong khi nhãn của ảnh này là U2 đúng. [XM]
3. Bản P0 lần 1 vẫn để nhánh cong trả OK: khi xoá dấu trong bộ nhớ, 9/27 ảnh U2 đúng vẫn ra OK, cả 9 lần đều qua `notch_curve`. Mẫu khe (`notch_gradient`) trả UNKNOWN đúng ở cả 27 ảnh. [XM]

## 3. File thay đổi

| File | Thay đổi |
|---|---|
| `check_orientation.py` | Chỉ khối `notch_shape_fallback` trong `check_ic`: kết quả nhánh cong luôn thành `unsure` (bỏ `pos`, lưu `curve_state`). |
| `tests/test_raw_orientation.py` | 3 khẳng định "U2 phải ngược" đổi thành "U2 không được là đúng" (ở bước 1, không đổi ở bước 2). U1/DS1 giữ nguyên. |
| `tests/test_u2_orientation_safety.py` (mới) | 5 test bảng quyết định, 2 test ảnh thật trên đường production, 1 test hồi quy xoá/làm mờ dấu (10 ảnh × 2 kiểu). |
| `outputs/p0_u2_safety_20261113/` | Báo cáo này (`BAO_CAO_P0.md` là báo cáo bước 1, giữ nguyên); `p0_u2_safety.patch` (gốc → bước 1); `p0_u2_safety_buoc2.patch` (bước 1 → bản cuối); script đánh giá; JSON `u2_labelled_before.json`, `u2_labelled_after.json` (bước 1), `u2_labelled_final.json` (bản cuối). |

Không sửa: `config_raw.json`, `raw.jpg`, `align.py`, `check_presence.py`, pipeline, TCP/UI, logic U1 và DS1.

## 4. Test tự động

| Trạng thái | Chạy | Đạt | Skip | Lỗi có từ trước |
|---|---|---|---|---|
| Baseline | 44 | 42 | 2 | 1 |
| Bản P0 cuối | 52 | 49 | 2 | 1 |

- Lỗi và skip có từ trước: `test_orientation.py` thiếu `ffi/board.jpg`; 2 test LED thiếu `board_usb_ok.jpg`. [XM]
- Chạy test mới trên bản P0 lần 1: hỏng 4 (test "nhánh cong không được trả OK" và 3 ảnh xoá dấu ra OK), tức test bắt được lỗi cũ. [XM]

## 5. Kết quả U2 trên ảnh có nhãn (đường production, bản cuối)

### 5.1. Nhãn người dùng xác nhận — 30 ảnh

Gồm 10 ảnh nền mới (`normal_1..5`, `u2_reversed_1..5`) và 20 ảnh tcp_runs từ `20261112_152311_409260` đến `20261112_152734_203192` [ND].

| Chỉ số | Số lượng |
|---|---|
| U2 đúng → OK có bằng chứng dương | **18 / 20** |
| U2 ngược → REVERSED có bằng chứng dương | **0 / 10** |
| UNKNOWN | **12** (2 ảnh U2 đúng: `normal_2`, tcp `152450`; 10 ảnh U2 ngược) |
| False OK | **0** |
| False REVERSED | **0** |

Mọi kết luận OK đều đến từ mẫu khe với s0 ≥ 0.80. [XM]

### 5.2. Ảnh có nhãn sinh từ code — 11 ảnh, không phải ground truth

Gồm `raw.jpg`, `1/2/3.jpg` và 7 ảnh `my_photo`.

| Chỉ số | Số lượng |
|---|---|
| OK có bằng chứng dương | 6 / 7 |
| REVERSED có bằng chứng dương | 0 / 4 |
| UNKNOWN | 5 (`my_photo-7` có U2 đúng theo nhãn cũ, cộng 4 ảnh U2 ngược) |
| False OK / false REVERSED | 0 / 0 |

### 5.3. Xoá hoặc làm mờ dấu U2 ở cả hai đầu (trong bộ nhớ)

41 ảnh × 2 kiểu (inpaint, Gaussian blur): **82/82 UNKNOWN**. Không có OK, không có REVERSED. [XM]

### 5.4. U1, DS1 và trạng thái pipeline

- U1 và DS1 không đổi trên mọi ảnh so với baseline. [XM]
- Pipeline với 20 ảnh tcp có nhãn: [XM]
  - nhóm 1 (đúng cả ba): 5 PASS;
  - nhóm 2 (DS1 ngược): 5 FAIL;
  - nhóm 3 (U1 ngược): 4 FAIL, 1 UNKNOWN. Nguyên nhân là Presence báo R4 thiếu nhầm (việc của P2); bước Orientation vẫn cho U1 ngược 5/5;
  - nhóm 4 (U2 ngược): 5 UNKNOWN.

## 6. Giới hạn và rủi ro

- **Với setup hiện tại, U2 ngược không bao giờ được phát hiện (0/10, luôn UNKNOWN).** Lý do là chưa ảnh nào có dấu đủ rõ ở đầu đối diện. Hệ thống không báo sai, nhưng không thay được kiểm tra thủ công cho U2. Muốn phát hiện lại phải có bằng chứng dương tốt hơn (ánh sáng, setup cố định của P1, P3); không hạ ngưỡng.
- 2/20 ảnh U2 đúng có nhãn bị UNKNOWN (s0 ≈ 0.75, sát ngưỡng).
- Đây là tập development; chưa phải accuracy tổng quát.
- Chưa chạy trên Windows `.venv` và Pi; ca sát ngưỡng có thể khác.

## 7. Chạy lại

```
python -B -m unittest discover -s tests -v
python outputs/p0_u2_safety_20261113/evaluate_u2_labelled.py --out outputs/p0_u2_safety_20261113/ket_qua_<ngay>.json --simulate-hidden-notch
```

Script đánh giá chỉ đọc ảnh và cấu hình, và từ chối ghi đè file kết quả đã có.
