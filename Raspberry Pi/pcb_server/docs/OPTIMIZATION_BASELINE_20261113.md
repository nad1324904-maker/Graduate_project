# Baseline tối ưu hệ thống PCB Inspection — 13/11/2026

> Tài liệu này ghi lại trạng thái dự án **trước khi** bắt đầu các nhóm tối ưu P0 → P4,
> kèm danh sách P0 → P4 đã được duyệt và phạm vi file dự kiến thay đổi.
> Chương trình không đọc file này khi chạy.

Ký hiệu nguồn thông tin:

- **[XM]** xác minh từ source, test hoặc chạy lại trên ảnh lưu.
- **[ND]** do người dùng xác nhận.
- **[GT]** giả thuyết, chưa kiểm chứng.

## 1. Phạm vi và cách thực hiện

- Dự án: `C:\Users\Admin\PCB`. Đã đọc `AGENTS.md`, `PROJECT_MAP.md`, `CODEX_HANDOFF.md` (mục 1–19; phụ lục 20 dùng để đối chiếu hash).
  `PROJECT_ARCHITECTURE.md`, `DEVELOPMENT_GUIDE.md`, `TODO.md` không tồn tại. [XM]
- Toàn bộ test và phân tích chạy trên **bản sao** trong workspace Linux: Python 3.13.18, OpenCV 5.0.0, NumPy 2.5.3.
  Chưa chạy trên `.venv` Windows (Python 3.11.9, NumPy 2.4.6) và chưa chạy trên Raspberry Pi. [XM]
- Trong giai đoạn baseline không có file nào của dự án bị sửa. Hash tại thời điểm baseline:

| File | SHA-256 |
|---|---|
| `check_orientation.py` | `a12e2eef86e9ba42bb1bc4a99905aa8e16ac64ed94c99408f2c78ff059ae6191` |
| `tests/test_raw_orientation.py` | `a5a7ff2044cd2136e6e6ef06dee4a26025e0fc30bdb51cba135f55d4ad66a1d7` |
| `inspection_pipeline/config_raw.json` | `3048b071a907949b9fdebc02dd4feddd87264cb69c5317678088a89edc09437c` |
| `ffi/raw.jpg` | `461f346c7bca5edbae06a19d44e270476f95eaa71289a18b0781f6a367f6d39b` |

## 2. Kiểm kê

### 2.1. Source thay đổi sau `CODEX_HANDOFF.md` (04/11/2026)

So SHA-256 với bảng 20.3 của handoff. [XM]

| File | Trạng thái | Sửa lần cuối (giờ máy PC) |
|---|---|---|
| `check_orientation.py` | Đã đổi | 12/11 15:38 |
| `inspection_pipeline/config_raw.json` | Đã đổi | 12/11 15:38 |
| `check_presence.py` | Đã đổi | 10/11 19:04 |
| `inspection_pipeline/run.py` | Đã đổi | 10/11 17:01 |
| `inspection_pipeline/live.py` | Đã đổi | 10/11 21:41 |
| `tests/test_raw_orientation.py` | Đã đổi | 10/11 19:45 |
| `inspection_pipeline/tcp_server.py` | Mới | 12/11 16:15 |
| `pi_tcp_test_ui.py` | Mới | 12/11 15:55 |
| `tests/test_presence_new_background.py` | Mới | 10/11 19:04 |
| `camera_guide.py` | Không có trong bảng hash handoff | 10/11 21:38 |
| `align.py`, `engine.py`, `stability.py`, `locate_components.py`, `truth.json`, `config.json`, `ffi/raw.jpg` | Không đổi | — |

Handoff 04/11 vì vậy **chưa mô tả**: TCP server/UI, Presence điện trở bằng NCC, ngưỡng U1/U2 mới trong `config_raw.json`.

### 2.2. Dữ liệu ảnh

| Bộ | Đường dẫn | Số ảnh | Nguồn nhãn | Vai trò |
|---|---|---|---|---|
| Ảnh mẫu | `ffi/raw.jpg` | 1 | [ND] đủ linh kiện, đúng chiều | Tham chiếu hiện hành |
| 1/2/3 | `ffi/1.jpg`, `2.jpg`, `3.jpg` | 3 | Sinh từ code/hồi quy cũ (handoff 8.2) | Development, không phải ground truth |
| my_photo | `ffi/test/my_photo-{1,2,3,4,7,10,13}.jpg` | 7 | Sinh từ code/hồi quy cũ | Development |
| Nền mới — bo đúng | `ffi/new_background_20261110/raw_matched_orientation/normal_1..5.jpg` | 5 | [ND] theo docstring test: U1/U2 đúng, DS1 cố ý ngược | Development (đã dùng chỉnh ngưỡng U2) |
| Nền mới — U2 ngược | `.../raw_matched_orientation/u2_reversed/u2_reversed_1..5.jpg` | 5 | [ND] theo docstring test | Development |
| Nền mới — tháo hết trở | `.../raw_matched_orientation/missing/all_resistors_missing_1..3.jpg` | 3 | Theo tên file và test | Development (ngưỡng NCC điện trở) |
| Nền mới — ảnh gốc | `ffi/new_background_20261110/normal_1..5.jpg`, `reference_full.jpg` | 6 | — | Tái hiện `ALIGNMENT_UNCERTAIN` |
| tcp_runs | `ffi/orientation_20_20261112/tcp_runs/` | 56 lần inspect | 20 ảnh [ND] ngày 13/11 (mục 5); 36 ảnh còn lại không có nhãn | Xem mục 5 |
| USB cũ | `outputs/usb_20261021/adapted/*_input.png` | 4 | [ND] theo handoff 8.3 | Hồi quy cấu hình cũ |

Ghi chú: `ffi/2.jpg` và `ffi/camera-manual.jpg` giải mã ra cùng một ảnh (sai khác pixel bằng 0). [XM]
Thư mục `ffi/tcp_runs/` (mặc định của server) không có trên PC; dữ liệu Pi được chép về `ffi/orientation_20_20261112/tcp_runs/`. [XM]

## 3. Baseline test tự động

Lệnh: `python -B -m unittest discover -s tests -v` (82 giây trong workspace).

Kết quả: **44 test chạy — 42 đạt, 2 skip, 1 lỗi `setUpClass`**. [XM]

| Module | Kết quả | Ghi chú |
|---|---|---|
| `test_inspection_pipeline.py` | 7/7 đạt | Driver giả, thứ tự Presence → Orientation |
| `test_live_stability.py` | 6/6 đạt | |
| `test_led_counter.py` | 18 đạt, 2 skip | Thiếu `ffi/board_usb_ok.jpg` |
| `test_presence_new_background.py` | 2/2 đạt | |
| `test_raw_orientation.py` | 9/9 đạt | |
| `test_orientation.py` | Lỗi `setUpClass` | Thiếu `ffi/board.jpg`; 14 phương thức không chạy (đã biết từ handoff) |

## 4. Kết quả phân tích

### 4.1. Alignment

- Điều kiện `ALIGNMENT_UNCERTAIN`: `align_to_reference` trả `ok = score > 0.4`, với score là tương quan chuẩn hoá của độ lớn gradient trong vùng bo; hoặc không căn được ảnh. [XM]
- 56 tcp_runs chạy lại bằng code hiện tại: score 0.570–0.751 (trung vị 0.673), không lần nào uncertain. [XM]
- Tái hiện được `ALIGNMENT_UNCERTAIN` trên 6/6 ảnh gốc nền mới (`new_background_20261110/*.jpg`): score 0.18–0.388. [XM]
- Với `normal_1.jpg` của bộ đó: so với `raw.jpg` bước tinh chỉnh SIFT không đủ điểm khớp (score 0.388); xoay sẵn 180° thì được 12 inlier (score 0.546); so với ảnh mẫu cùng setup `reference_full.jpg` được 428 inlier (score 0.996). Đây là bằng chứng `raw.jpg` không còn phù hợp setup mới. [XM]
- Score đạt không bảo đảm ROI khớp cục bộ. Độ lệch còn lại của từng điện trở sau căn chỉnh (đỉnh NCC trong cửa sổ ±60 px), trên 55 tcp_runs (bỏ lần `145103` là bo tháo trở): [XM]

| Linh kiện | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 | R9 |
|---|---|---|---|---|---|---|---|---|---|
| Lệch trung vị (px, trục lớn nhất) | 6 | 5 | 4 | **14** | **13** | 10 | 8 | 5 | 2 |
| Lệch lớn nhất (px) | 22 | 20 | 17 | **25** | **22** | 17 | 13 | 10 | 6 |
| Số lần lệch > 17 px | 1 | 1 | 0 | 21 | 12 | 0 | 0 | 0 | 0 |

- Cùng phép đo trên `raw_matched_orientation/normal_1..5`: R4 lệch 1–9 px; trên 7 ảnh `my_photo`: 1–7 px. [XM]
- Trong tcp_runs bo to hơn và sát mép khung hơn `raw.jpg` (quan sát trên ảnh). Parallax/méo ống kính làm sai số tăng về phía R4/R5 là [GT].

### 4.2. Presence R4/R5 báo thiếu nhầm

- Điện trở được quyết định bằng NCC (`resistor_ncc`, ngưỡng thiếu 0.50, nghi ngờ 0.60). Cửa sổ tìm của `roi_score` là `max(8, 10% cạnh dài ROI)` = **17 px** cho R1–R7. [XM]
- 9 lần Pi báo R4 thiếu/nghi ngờ (`144341`, `144529`, `152536`, `152545`, `152553`, `152602`, `152611`, `152659`, `152716`): đỉnh khớp thật lệch 19–25 px ở một trục, vượt cửa sổ. NCC bị cắt tại biên còn 0.344–0.766; với cửa sổ ±60 px NCC là 0.741–0.924, tức điện trở có mặt trong ảnh. [XM]
- `AssemblyInspector.presence` chỉ truyền IC/LED làm `components` cho `align_to_reference`, trong khi `refine_with_rois` loại IC/LED khỏi mốc. Bước tinh chỉnh theo ROI tĩnh vì vậy không bao giờ chạy trên đường pipeline/TCP. [XM]
- Bật thử bước đó với đủ 16 linh kiện: có ứng viên ở 55/56 lần nhưng không lần nào được chọn, vì score toàn bo thấp hơn 0.01–0.18. [XM]
- Lần `145103` báo thiếu R1… là đúng theo quan sát ảnh (bo không có điện trở); đây chưa phải nhãn của người dùng.
- Không thể chỉ nới cửa sổ: trên 4 ảnh bo không có điện trở (3 ảnh `all_resistors_missing` và lần `145103`), NCC của R4 là 0.12–0.21 với cửa sổ ±17 px nhưng lên 0.39–0.46 với ±60 px; R5 lên tới 0.52, vượt ngưỡng 0.50. R5 chỉ cách R4 80 px. [XM]
- Chạy lại 56 ảnh bằng code hiện tại trên PC: Presence FAIL ở `145103` (đúng) và 4 lần R4 (`152536`, `152553`, `152602`, `152611`); UNKNOWN ở `151715` (SW1) và `152545` (R1). [XM]
- JSON kết quả không lưu thông tin căn chỉnh khi Presence FAIL/UNKNOWN, nên không chẩn đoán lại được từ file lưu. [XM]

### 4.3. Orientation trên ảnh có nhãn (đường căn chỉnh production, trước P0)

"Đường production" là đường của `AssemblyInspector` (dùng chung cho `run.py` và `tcp_server.py`). [XM]

| Bộ ảnh | U1 đúng / chưa kết luận / sai | U2 | DS1 |
|---|---|---|---|
| Nền mới — bo đúng (5) | 5 / 0 / 0 | 4 / 0 / **1** | 5 / 0 / 0 |
| Nền mới — U2 ngược (5) | 5 / 0 / 0 | 5 / 0 / 0 | 5 / 0 / 0 |
| tcp 20 ảnh có nhãn (mục 5) | 20 / 0 / 0 | 16 / 4 / 0 | 20 / 0 / 0 |
| 1/2/3, raw, my_photo (11, nhãn sinh từ code) | 11 / 0 / 0 | 11 / 0 / 0 | 11 / 0 / 0 |

- Tất cả các bộ trên đều đã được dùng để chỉnh ngưỡng. **Chưa có tập validation độc lập**, nên chưa có số accuracy tổng quát.
- Với 5 ảnh tcp nhóm "U1 ngược", pipeline thật không chạy tới Orientation vì Presence báo R4 thiếu nhầm (4 FAIL, 1 UNKNOWN); số liệu Orientation của nhóm này lấy bằng cách gọi trực tiếp bước Orientation sau căn chỉnh. [XM]
- U2 báo ngược sai: `normal_2.jpg` (U2 đúng) bị kết luận ngược qua nhánh `notch_curve` trên đường production. Test `test_current_usb_normals_keep_both_ics_in_confirmed_direction` vẫn đạt vì nó căn chỉnh với đủ 16 linh kiện, khác đường production. [XM]
- Nhánh `notch_local_consensus` kết luận ngược khi điểm khe ở đầu chuẩn ≤ 0.68 và nhánh cong chỉ cần nghiêng về đầu kia, kể cả khi nhánh cong ở trạng thái chưa kết luận. Trên 10 ảnh U2 ngược có nhãn, điểm khe ở đầu đối diện chỉ 0.39–0.68 (ngưỡng "rõ" là 0.75). Tức là kết luận dựa trên việc không thấy dấu. [XM]
- Nhánh cong (`notch_curve`) trên ảnh có nhãn của setup mới: báo "ngược" ở 2/20 ảnh U2 đúng (`normal_2`, `normal_3`) và chỉ 1/10 ảnh U2 ngược. [XM]
- U1 trên tcp_runs: 42/49 lần phải dùng fallback `notch_edges`. Ngưỡng fallback trong `config_raw.json` là 0.65 / 0.10 / 0.65 (mặc định trong code: 0.8 / 0.2 / 0.7). [XM]

### 4.4. So sánh JSON lưu trên Pi với code hiện tại

- 27/56 kết luận khác nhau; điểm thô (s0, s180, score căn chỉnh) lệch không quá khoảng 0.05. [XM]
- `check_orientation.py` và `config_raw.json` được sửa lúc 15:38 ngày 12/11, sau lần chụp cuối 15:27. Các JSON trong tcp_runs vì vậy được sinh bởi phiên bản ngưỡng U1 cũ hơn. [XM theo mtime]
- Có 3 lần Pi báo U1 chưa kết luận nay thành "U1 ngược" (`145431`, `145539`, `151443`); các ảnh này không có nhãn. [XM]
- DS1: trùng nhau ở cả 49 lần chạy tới Orientation. [XM]

### 4.5. TCP / UI (đọc source, chưa kiểm bằng log TCP thật)

- Badge Camera chỉ được cập nhật bởi lệnh Capture; Inspect thành công không xoá trạng thái lỗi cũ.
- `UNKNOWN` được server trả về dạng `status:"error"`; UI hiện "ERROR — phản hồi inspect không hợp lệ", lý do chỉ nằm trong ô JSON.
- Server đóng kết nối nếu PC không gửi lệnh trong 45 giây (`connection.settimeout(45)`).
- UI chờ Inspect 20 giây, server cho fswebcam tới 30 giây. Pi xử lý thực tế 7.6–9.2 giây/lần (theo `process_time_ms` đã lưu).
- `run.py --camera` vẫn dùng `-D 2 -S 30`; `tcp_server.py` dùng `-D 1 -S 5`.
- Chưa có test cho `tcp_server.py` và `pi_tcp_test_ui.py`.

## 5. Nhãn người dùng xác nhận ngày 13/11/2026

Người dùng xác nhận nhãn của 20 ảnh liên tiếp: [ND]

| Ảnh | Nhãn |
|---|---|
| 1–5 | U1 đúng, U2 đúng, DS1 đúng |
| 6–10 | chỉ DS1 ngược |
| 11–15 | chỉ U1 ngược |
| 16–20 | chỉ U2 ngược |

Các ảnh tcp_runs khác không có nhãn chiều chắc chắn: chỉ dùng để phân tích độ ổn định, **không** dùng làm ground truth để chỉnh ngưỡng. [ND]

Gán 20 ảnh vào thư mục tcp_runs — **suy luận, cần người dùng xác nhận**: 20 lần chạy cuối, gồm 4 nhóm 5 ảnh cách nhau khoảng 9 giây, giữa các nhóm cách 27–48 giây.

| Nhóm | Mã lần chạy (`20261112_…`) |
|---|---|
| 1–5 đúng cả ba | `152311_409260`, `152320_782792`, `152329_548252`, `152338_111740`, `152348_916733` |
| 6–10 DS1 ngược | `152415_777043`, `152424_313412`, `152433_005863`, `152441_419275`, `152450_330446` |
| 11–15 U1 ngược | `152536_950523`, `152545_091800`, `152553_656544`, `152602_636568`, `152611_089187` |
| 16–20 U2 ngược | `152659_852487`, `152708_706374`, `152716_958448`, `152725_544694`, `152734_203192` |

Căn cứ của suy luận: với cách gán này, code hiện tại cho DS1 ngược đúng 5/5 ở nhóm 2, U1 ngược đúng 5/5 ở nhóm 3, U2 không lần nào được báo "đúng" ở nhóm 4, và cả ba linh kiện đúng 5/5 ở nhóm 1. [XM]
Chưa xác nhận: 20 ảnh này có đủ 16 linh kiện hay không (cần cho P2).

## 6. Kế hoạch đã duyệt P0 → P4 và phạm vi file dự kiến thay đổi

Áp dụng cho mọi P: không đổi `ffi/raw.jpg`, `inspection_pipeline/config_raw.json`, `truth.json`, `config.json`; không xoá/di chuyển dữ liệu; không commit/push; không viết lại kiến trúc. Kết quả mới lưu vào thư mục mới trong `outputs/`.

### P0 — Sửa an toàn logic U2

- Nguyên tắc [ND]: không kết luận U2 ngược chỉ vì không thấy dấu bán nguyệt; chỉ kết luận ngược khi có bằng chứng rõ dấu/khe ở đầu đối diện; không chắc thì trả UNKNOWN; không làm yếu nguyên tắc để tăng tỉ lệ PASS/FAIL.
- File sửa: `check_orientation.py` — chỉ khối `notch_shape_fallback` trong hàm `check_ic` (nhánh `notch_gradient`).
- File test sửa: `tests/test_raw_orientation.py` — chỉ các khẳng định về U2 đang mã hoá kết luận bị cấm.
- File mới: `tests/test_u2_orientation_safety.py`; thư mục `outputs/p0_u2_safety_20261113/` (kết quả trước/sau, bản vá, báo cáo).
- Không sửa: `config_raw.json` (khoá `notch_reversed_max_score` giữ nguyên trong file nhưng không còn được dùng để kết luận ngược), `align.py`, `check_presence.py`, pipeline, TCP/UI, logic U1 và DS1.
- Tiêu chí: trên ảnh có nhãn, U2 đúng không bao giờ bị báo ngược; U2 ngược không bao giờ được báo đúng; U1/DS1 không đổi.
- Rủi ro: bo U2 ngược thật sẽ trả UNKNOWN thay vì FAIL cho tới khi P3 có bằng chứng dương đáng tin.

### P1 — Chẩn đoán Alignment và profile setup

- Nguyên tắc [ND]: không hạ ngưỡng Alignment mù quáng; giữ nguyên `raw.jpg` và `config_raw.json`; đề xuất profile ảnh mẫu/cấu hình mới riêng sau khi camera, ánh sáng, nền được cố định.
- File sửa dự kiến: `inspection_pipeline/run.py` (lưu thông tin căn chỉnh trong mọi nhánh kết quả Presence — chỉ thêm dữ liệu chẩn đoán).
- File mới dự kiến: công cụ chỉ-đọc `inspection_pipeline/diagnose_alignment.py` (báo cáo score và độ lệch từng ROI, ghi vào thư mục mới); test tương ứng trong `tests/`.
- File mới chỉ tạo **sau khi** người dùng cố định setup và cung cấp ảnh mẫu đã xác nhận: ảnh mẫu `ffi/profiles/<tên_profile>/reference.jpg`, cấu hình `inspection_pipeline/config_<tên_profile>.json`.
- Không sửa: ngưỡng 0.4 và thuật toán trong `align.py` (nếu cần chỉ thêm trường chẩn đoán, sẽ nêu riêng trong kế hoạch P1), `raw.jpg`, `config_raw.json`.
- Phụ thuộc người dùng: cố định camera/đèn/nền/gá; chụp ảnh mẫu đúng và ảnh thường mới.

### P2 — Presence R4/R5 báo thiếu nhầm

- Nguyên tắc [ND]: phân tích độ lệch ROI sau căn chỉnh; không nới cửa sổ NCC mù quáng gây nhận nhầm điện trở lân cận; không ảnh hưởng Orientation.
- File sửa dự kiến: `check_presence.py` (hàm `roi_score` / `check_presence`, riêng nhánh `resistor_ncc`); có thể `inspection_pipeline/run.py` (cách tổng hợp trạng thái Presence) nếu kế hoạch P2 cần.
- File test: `tests/test_presence_new_background.py` (thêm ca hồi quy R4/R5); có thể thêm file test mới.
- Không sửa: ngưỡng NCC 0.50/0.60 nếu chưa có ảnh có nhãn chứng minh; `check_orientation.py`; đường căn chỉnh dùng cho Orientation (nếu buộc phải đổi căn chỉnh, sẽ chạy hồi quy Orientation trước/sau).
- Cần người dùng xác nhận: 20 ảnh có nhãn có đủ 16 linh kiện hay không.

### P3 — Hiệu chỉnh U1/U2 bằng dữ liệu có nhãn

- Nguyên tắc [ND]: tách rõ development và validation; hồi quy DS1, U1, U2; không dùng accuracy của tập đã chỉnh ngưỡng làm kết quả tổng quát.
- File sửa dự kiến: `check_orientation.py` (nhánh U1 `check_normalized_notch_edges`; bằng chứng dương cho U2 ở đầu đối diện).
- File mới dự kiến: bản kê nhãn `ffi/orientation_20_20261112/labels.json` (sau khi người dùng xác nhận cách gán ở mục 5); script đánh giá theo tập; `tests/test_labelled_orientation.py`.
- Ngưỡng mới (nếu có) đặt trong cấu hình profile mới của P1, **không** ghi vào `config_raw.json`.
- Cần thêm ảnh có nhãn chụp độc lập để làm validation; 20 ảnh hiện có không đủ để vừa chỉnh vừa đánh giá.

### P4 — UI/TCP

- Phạm vi [ND]: sửa trạng thái Camera cũ sau Inspect thành công; cải thiện hiển thị UNKNOWN và lý do lỗi; đồng bộ tham số fswebcam giữa `run.py` và `tcp_server.py`; thêm test hồi quy server/UI khi phù hợp.
- File sửa dự kiến: `pi_tcp_test_ui.py`, `inspection_pipeline/tcp_server.py`, `inspection_pipeline/run.py` (chỉ phần lệnh fswebcam).
- File mới dự kiến: `tests/test_tcp_server.py` (giao thức, không cần camera).
- Không sửa: `engine.py`, thuật toán kiểm tra.
- Cần kiểm chứng trên Pi và camera thật; không thể xác nhận đầy đủ chỉ bằng test trên PC.

### Tài liệu

`PROJECT_MAP.md`, `inspection_pipeline/README.md` và `CODEX_HANDOFF.md` sẽ lệch dần so với code sau mỗi P. Việc cập nhật các file này chỉ thực hiện khi người dùng đồng ý.

## 7. Quy trình cho mỗi P [ND]

1. Tái hiện lỗi.
2. Trình bày kế hoạch thay đổi.
3. Sửa tối thiểu.
4. Chạy test trước/sau.
5. Báo cáo file thay đổi, kết quả và giới hạn.
6. Dừng, chờ người dùng duyệt trước khi sang P tiếp theo.

## 8. Giới hạn của baseline

- Chưa chạy trên Pi và trên `.venv` Windows; khác biệt số học giữa các nền tảng có thể làm đổi kết luận ở các ca sát ngưỡng.
- Chưa kiểm chứng camera, TCP và UI bằng phần cứng thật; mục 4.5 chỉ dựa trên đọc source.
- Chưa có tập validation độc lập cho bất kỳ linh kiện nào.
- Cách gán 20 nhãn vào tcp_runs (mục 5) là suy luận, chờ xác nhận.
- Chưa tích hợp và không tuyên bố hoàn thành: kiểm tra màu điện trở, LED đếm 0–9, GPIO/cảm biến/băng tải thật, SCARA.
