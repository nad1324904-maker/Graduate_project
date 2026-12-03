# Bàn giao project PCB cho tài khoản Codex mới

> Cập nhật U1 ngày 23/10: với bộ ảnh mới còn trong ffi/test, thêm `notch_edge_fallback` riêng cho U1 trong config_raw.json. Khi NCC chưa chắc, chuẩn hóa thân IC rồi so khoảng cách biên mẫu khe có kiểm tra độ phủ hai chiều. my_photo-7 hiện U1 ngược giống my_photo-13; 7 test hồi quy đạt. Chạy `outputs/raw_reference_20261023/summarize_test_folder.py --image` để tạo CSV/Markdown/ảnh tổng hợp, không tạo kết quả riêng từng tấm. Xem `outputs/raw_reference_20261023/U1_CHUAN_HOA_KET_QUA.md`. Bộ mới được dùng phát triển, chưa coi là đánh giá độc lập.

> Cập nhật bổ sung 23/10: đã dùng `ffi/raw.jpg` được người dùng xác nhận đúng làm mẫu Pi. Cấu hình thử riêng `outputs/raw_reference_20261023/config_raw.json` chọn khe đạo hàm cho U1/U2 và dự phòng hình học cung khe cho U2. Chạy `outputs/raw_reference_20261023/run_123.py` để kiểm tra 1/2/3 và lưu vào ffi. Kết quả hiện tại: 1 chỉ U2 ngược; 2 chỉ U1 ngược; 3 cả U1/U2/LED ngược. Đây là kết quả trên bộ ảnh phát triển hiện tại, cần người dùng đối chiếu và ảnh độc lập. 6 test raw/hồi quy đạt; xem `outputs/raw_reference_20261023/U2_KET_QUA.md`. Những đoạn bên dưới mô tả trạng thái 22/10 cần đọc theo mốc thời gian.

Cập nhật: **22/10/2026**, múi giờ Asia/Bangkok.
Workspace hiện tại: `C:\Users\Admin\PCB` (Windows, PowerShell).
Tài liệu này kết hợp trạng thái file kiểm tra ngày 22/10 và các xác nhận trực tiếp của người dùng trong cuộc trò chuyện.

## 1. Đọc nhanh trước khi tiếp tục

- Trả lời người dùng bằng **tiếng Việt**, dễ hiểu. Đọc `AGENTS.md` trước khi sửa code.
- Project Python + OpenCV kiểm tra đủ/thiếu linh kiện, chiều U1/U2 và LED 7 đoạn trên một mẫu PCB cụ thể.
- **Camera đang dùng: VOVOVA USB 1080p; người dùng cho biết 30 fps. Đã mua và chụp thật. Không tiếp tục tư vấn mua camera trừ khi được hỏi.**
- **Kiểm tra chiều đã chạy đúng trên 4 ảnh USB, được người dùng xác nhận cả 4 ảnh chính xác.** Giữ nguyên phần đang hoạt động; chưa có lý do thay bằng deep learning/OCR.
- **Phát hiện có/thiếu linh kiện trên ảnh USB đang có lỗi đã xác định, chưa sửa.** Không được coi kết quả “đủ 16 linh kiện” hiện tại là đáng tin.
- Có module **`led_counter/` viết sẵn nhưng người dùng yêu cầu để riêng, chưa dùng ngay**, chưa tích hợp kiểm tra linh kiện/băng tải. Chưa có hiệu chuẩn hay video LED sáng thật.
- Lượt bàn giao này **chỉ tạo tài liệu và kiểm tra trạng thái**, không có yêu cầu mới triển khai phần có/thiếu hay phần LED.
- Không tự sửa/ghi đè `config.json`, `truth.json`, ảnh gốc. Có cấu hình thử USB riêng.
- Đường dẫn ảnh trong tin nhắn clipboard thuộc Temp, không phải dữ liệu bền vững. Ảnh cần dùng đã lưu trong `ffi/`.

## 2. Mục tiêu phần cứng và vận hành

Người dùng dự định dùng **Raspberry Pi 5 + webcam USB + băng tải**:

1. Bo đến vị trí camera, cảm biến báo, băng tải dừng.
2. Chờ bo/camera ổn định, chụp ảnh mới.
3. Căn chỉnh bo, kiểm tra có/thiếu và chiều linh kiện.
4. Sau này có thể cấp nguồn kiểm tra LED đếm số.
5. Lưu kết quả, cho băng tải chạy, chờ bo cũ ra khỏi cảm biến rồi nhận bo kế tiếp.

**Chưa triển khai** GPIO, motor driver, cảm biến, đóng/cắt nguồn, loại sản phẩm, giao diện vận hành hoặc state machine băng tải. Chưa đo tốc độ trên Pi 5. Không tự chạy/cấp nguồn phần cứng.

PCB mẫu có **16 linh kiện**: R1–R9, U1, U2, DS1 (LED 7 đoạn), SW1, C1, RV1, J1. U1 là IC lớn 16 chân; U2 là IC nhỏ 8 chân.

## 3. File quan trọng và vai trò

| File/thư mục | Vai trò và trạng thái |
|---|---|
| `AGENTS.md` | Quy tắc dự án. Phần mô tả “chiều IC chưa chính xác” là lịch sử; trạng thái mới nằm trong tài liệu bàn giao này. Các quy tắc bảo vệ dữ liệu vẫn áp dụng. |
| `locate_components.py` | Tách bo, đề xuất ROI, phân nhóm màu/hình dạng, chọn ROI thủ công. Đã bổ sung fallback cho bo màu nhạt từ webcam. |
| `align.py` | Căn chỉnh nhiều tầng: bốn hướng bo, SIFT, homography, ECC, mốc ROI tĩnh; fallback qua golden. |
| `check_orientation.py` | Kiểm tra chiều U1/U2/DS1, chặn kết luận khi căn chỉnh hoặc dấu nhận biết không đủ rõ. |
| `check_presence.py` | Phát hiện thiếu bằng tỷ lệ pixel khác màu phíp trong ROI; **chưa thích nghi phần lấy màu nền cho webcam**. |
| `annotate_and_compare.py` | GUI vẽ/đặt tên ROI; đánh giá khung bằng IoU, precision, recall. Không phải script chính để chạy kiểm tra chiều. |
| `make_config.py` | Tạo cấu hình từ ROI, xử lý notch khoanh tay. |
| `config.json`, `truth.json`, `rois.json` | Tọa độ **ảnh tham chiếu điện thoại cũ**; không áp trực tiếp lên ảnh webcam mới. Giữ nguyên. |
| `outputs/usb_20261021/run_tests.py` | Bộ chạy thử USB tái lập: xoay ảnh, tạo cấu hình USB riêng, gọi hai CLI hiện có. |
| `outputs/usb_20261021/adapted/` | **Kết quả USB sau sửa tách bo**, cấu hình, ảnh mẫu xoay, ảnh khoanh vùng, JSON/log. |
| `outputs/usb_20261021/KET_QUA.md` | Báo cáo USB; đã bổ sung xác nhận nhãn của người dùng sau lần chạy. |
| `led_counter/check_led_counter.py` | Module kiểm tra LED đếm số, độc lập và chưa bật trong luồng chính. |
| `led_counter/README.md` | Các bước hiệu chuẩn và lệnh dùng LED khi cần. |
| `tests/test_led_counter.py` | 20 test logic và kiểm tra âm trên ảnh thật. Ngày 22/10 chạy lại đạt. |
| `tests/test_orientation.py` | 14 test lịch sử phụ thuộc ảnh cũ đang thiếu. Không tuyên bố bộ này đang pass. |
| `undistort_board.py` | Thử nghiệm khử méo một ảnh bằng hai cạnh PCB; không phải hiệu chuẩn camera, không tích hợp kiểm tra linh kiện. |
| `KIEM_THU.md`, JSON kết quả ở gốc | Tài liệu/kết quả lịch sử, không mặc nhiên đại diện trạng thái webcam hiện tại. |

## 4. Dữ liệu ảnh hiện có ngày 22/10

`ffi/` có:

- `board_usb_ok.jpg`: mẫu webcam đã dùng, **1531×1080**.
- `2_1.jpg`, `2_2.jpg`, `2_3.jpg`, `3.jpg`: bộ kiểm tra webcam, **1920×1080**.
- `1.jpg`, `2.jpg`: ảnh dọc **1920×2560**. Chưa chạy lại/kiểm chứng trong lượt bàn giao; không suy ra nhãn chỉ từ tên.

Những ảnh lịch sử **hiện không có trong `ffi/`**: `board.jpg`, `board_ok.jpg`, `test.jpg`, `thieu_tro.png`, `IC1.jpg`, `IC2.jpg`, `caro-test.jpg`. Không được gọi lệnh cần chúng rồi cho rằng code hỏng; phải phân biệt thiếu fixture với lỗi thuật toán.

Lịch sử: `test.jpg` từng bị thay bằng ảnh Pi camera méo, nên ngay cả khôi phục file cùng tên cũng phải kiểm tra đúng nội dung trước khi chạy test cũ.

Người dùng đã giảm Sharpness/Saturation và điều chỉnh đèn webcam qua nhiều ảnh. Ánh sáng chiếu bên làm nét chữ/khe IC rõ hơn, nhưng còn bóng/lóa. Chưa lưu giá trị camera cụ thể và chưa kiểm chứng khả năng giữ thông số khi chuyển Windows sang Pi. Không khẳng định USB webcam không méo; ảnh hiện tại đủ cho bộ thử chiều nhỏ.

## 5. Thành quả đã được xác nhận: chiều linh kiện USB

Ảnh chuẩn là `board_usb_ok.jpg`; dùng làm bo đúng theo ngữ cảnh người dùng, không suy ra chiều từ datasheet hay chữ IC tùy ý.

### Lỗi ban đầu và sửa nhỏ đã thực hiện

- `find_board()` trước đây dùng HSV `(5,90,90)` đến `(28,255,255)` để chọn phíp cam/vàng đậm.
- Ảnh webcam có saturation thấp nên mask sai. Căn ảnh mẫu với chính nó cũng chỉ score khoảng **0.101**.
- Đã sửa **`locate_components.py`**: nếu contour cũ không có hoặc diện tích <15% ảnh, thử màu sáng HSV `(0,0,100)` đến `(45,255,255)`; chỉ nhận fallback nếu contour đủ lớn. Giữ nhánh cũ khi đã tìm được bo lớn.
- Không đổi ngưỡng kết luận chiều trong lần thích nghi webcam này.
- Không áp dụng trực tiếp `config.json` cũ. Tạo bản ảnh mới xoay 90° ngược chiều kim đồng hồ và cấu hình ROI riêng ở `adapted/`.

### Kết quả và nhãn độc lập

Sau khi nhận kết quả, **người dùng nói: “4 ảnh chính xác hết r đấy”**. Nhãn xác nhận:

| Ảnh | U1 | U2 | DS1/LED | Score căn chỉnh lần chạy 21/10 |
|---|---|---|---|---:|
| `2_1.jpg` | Ngược | Ngược | Đúng | 0.728 |
| `2_2.jpg` | Đúng | Ngược | Đúng | 0.816 |
| `2_3.jpg` | Ngược | Đúng | Đúng | 0.641 |
| `3.jpg` | Ngược | Ngược | Ngược | 0.667 |

**12/12 kết luận chiều khớp xác nhận người dùng trên đúng bộ 4 ảnh này.** Không suy rộng thành độ chính xác tổng quát 100%.
Mẫu so với chính nó: score 0.999, U1/U2/LED đều đúng; đây là kiểm tra tính nhất quán, không phải mẫu độc lập.

Kết quả cần xem:

- `outputs/usb_20261021/adapted/tong_hop_chieu.jpg`
- Các file `*_orientation.png`, `*_orientation_debug.png`, `*_orientation.json` cùng thư mục.
- `adapted/config_usb.json`, `adapted/reference.png`, `adapted/config_preview.png`.
- `adapted/report.json` ghi các lệnh đã chạy và SHA-256 đầu vào.

Thư mục cha `outputs/usb_20261021/` có kết quả **trước sửa, căn chỉnh thất bại**. Đừng nhầm với `adapted/`.

### Lệnh đã xác minh chạy được

Chạy từ gốc project trong PowerShell:

```powershell
.\.venv\Scripts\python.exe -B outputs\usb_20261021\run_tests.py --adapted
```

Script này chạy cả mẫu tự so và bốn ảnh, cả orientation và presence. Nó tạo lại kết quả thử trong `adapted/`; không ghi đè ảnh gốc/config cũ. Các kết luận presence có giới hạn nghiêm trọng ở mục 6.

Để chạy riêng một ảnh đã xoay, ví dụ:

```powershell
.\.venv\Scripts\python.exe -B check_orientation.py outputs\usb_20261021\adapted\reference.png outputs\usb_20261021\adapted\2_2_input.png --golden outputs\usb_20261021\adapted\reference.png --config outputs\usb_20261021\adapted\config_usb.json --out outputs\usb_20261021\adapted\thu_lai_2_2.png
```

Đối với ảnh USB mới phải xoay tương tự/chuẩn bị đúng hệ tọa độ. Không lấy ROI của ảnh xoay áp vào ảnh ngang chưa xoay.

## 6. Phần CẦN SỬA: có/thiếu trên ảnh webcam

**Lỗi đã xác định chính xác trong `check_presence.nonboard_map()`:**

1. Dù tách đường bao bo đã sửa, hàm lấy màu phíp vẫn dùng HSV cũ `(5,80,80)` đến `(28,255,255)`.
2. Trên mẫu webcam chỉ có **41 pixel** phù hợp, dưới điều kiện >100.
3. Hàm dùng màu Lab dự phòng **`[144.0,172.0]`**, vốn phù hợp bộ bo/ảnh cũ hơn.
4. Toàn vùng bo mới bị coi là non-board: tỷ lệ **1.0**. Mọi ROI so mẫu đều score **1.00**.
5. CLI báo đủ 16 linh kiện, nhưng **không chứng minh được khả năng phát hiện thiếu**. Exit code 0 ở đây không phải bằng chứng thuật toán đúng.

Ngoài ra cần rà soát cách tổng kết: ROI mẫu quá ít foreground hiện chỉ thêm `note` rồi gán ratio 1.0; các ROI `uncertain` có thể vẫn làm banner báo ĐẠT. Không được tự khẳng định các trường hợp này đã sửa.

### Hướng xử lý tiếp khi người dùng yêu cầu

- Lấy màu phíp từ vùng nền bo thực sự trên ảnh USB, ưu tiên loại vùng linh kiện/bóng/lóa, có kiểm tra chất lượng mẫu màu.
- Nếu nền và linh kiện không đủ tương phản thì báo chưa chắc, không mặc định có/đủ.
- Có thể tận dụng đặc trưng/mẫu ROI nhưng cần đánh giá trên **ảnh USB thiếu linh kiện thật**.
- Giữ bộ 4 ảnh chiều làm hồi quy, không làm hỏng phần căn chỉnh/chiều đã xác nhận.
- Không tùy tiện thay T=12 hoặc ngưỡng ratio chỉ để kết quả trông đúng. Đo và kiểm thử trước.
- Cần ảnh thiếu trở/thiếu IC thật cùng camera/đèn để kiểm chứng; hiện chưa có bộ USB thiếu linh kiện đã xác nhận.

## 7. Cơ chế hiện tại: không sửa nếu chưa có lỗi tái hiện

### Căn chỉnh (`align.py`)

- Mask bo để tránh ghép nhầm nền vải có họa tiết lặp.
- Ước lượng khung bo, thử 0/90/180/270°.
- SIFT (ORB dự phòng), BFMatcher + ratio test; homography với `USAC_MAGSAC` hoặc RANSAC.
- ECC tinh chỉnh; chỉ giữ biến đổi khi score cải thiện.
- Mốc ROI tĩnh: resistor/button/cap/trimpot/terminal, loại IC và LED khỏi mốc vì chúng có thể xoay.
- `align_with_golden`: nếu căn trực tiếp kém thì căn ảnh mới qua golden cùng điều kiện chụp rồi ghép homography; kiểm tra inlier, độ trải rộng, score.
- Score tương quan gradient, **không phải xác suất chính xác**; ngưỡng thông thường >0.4.

### Kiểm tra chiều (`check_orientation.py`)

- U1: tìm thân IC qua các hàng chân sáng, nhận biết chấm tròn ở đầu thân so mẫu đúng.
- U2: định vị thân, so chi tiết ở hai hướng 0°/180° bằng NCC và ảnh high-pass; thử scale 0.9/1/1.1, yêu cầu điểm và khoảng cách điểm đủ lớn. Mẫu không bất đối xứng hoặc định vị không đủ thì báo unsure.
- Trường hợp không có golden: dùng ROI notch khoanh tay nếu hợp lệ; không cắt nhầm notch cố định từ golden đã căn khác ảnh.
- LED: tìm chấm thập phân bằng HoughCircles và so góc với mẫu.
- Căn chỉnh kém, golden không đạt hoặc thiếu dấu nhận biết thì **không kết luận ngược**.
- Nhận dạng chiều không bắt buộc OCR đọc tên/chữ trên IC.
- Giữ nguyên các nhánh bảo vệ `unsure` và cách tổng kết không cho ĐẠT khi chưa chắc.

Các test/lần thử trước bộ USB từng xác nhận IC1 chỉ U1 ngược, IC2 chỉ U2 ngược, thieu_tro thiếu R3/R4/R5. Đây là **lịch sử**, các ảnh đó không còn trong `ffi`, chưa thể dùng làm bằng chứng hồi quy hiện tại.

## 8. Module LED đếm số: đã viết, CHƯA dùng thực tế

Yêu cầu người dùng: khi cấp nguồn, LED đếm **0 → 1 → … → 9**, nếu thiếu/sai số thì phát hiện lỗi chức năng. Người dùng muốn **viết sẵn, để riêng vì chưa cần xử lý LED sáng hiện tại**.

File: `led_counter/check_led_counter.py` và `README.md`.

- CLI riêng: `select-roi`, `calibrate`, `check` (video hoặc camera).
- Không import/gắn vào `check_presence.py`, `check_orientation.py`, `align.py`.
- ROI ôm riêng bảy thanh, không ôm cả vỏ và chấm thập phân. Ảnh phải dựng đứng; góc hiện tại dùng `--rotate 270` (90° ngược chiều kim đồng hồ).
- Hiệu chuẩn bằng **hai ảnh cùng kích thước/bố trí: LED tắt và LED thực sự sáng số 8**. Mỗi thanh cần tăng ít nhất 15/255. Chưa có các ảnh này, chưa có file `usb_led.json` đã hiệu chuẩn.
- Không dùng mặt trắng LED chưa cấp điện làm ảnh “số 8 đang sáng”.
- Chuẩn hóa độ sáng từng thanh; mức mơ hồ/ngoài hiệu chuẩn hoặc tổ hợp không hợp lệ không tự coi là số chắc chắn.
- Mặc định 0.5 giây/số, dung sai thời gian ±50%, ít nhất 3 frame và 0.06 giây để ổn định.
- Yêu cầu thấy trọn `0 → … → 9 → 0`; thiếu vòng thì UNKNOWN.
- Chờ số 0 tối đa 3 giây; LED tắt trong giai đoạn chờ không làm thất bại sau 0.25 giây. Có thể tăng start-timeout và duration khi thao tác cấp nguồn thủ công.
- Sau bắt đầu: đọc không rõ trên 0.25 giây hoặc gap thu ảnh >0.2 giây thì UNKNOWN; quan sát chắc chắn sai thứ tự/giữ số sai thời gian thì FAIL.
- Lưu JSON, ảnh ở các lần chuyển số, khung cuối và crop LED vào thư mục mới, không ghi đè thư mục cũ.
- Exit codes: PASS=0, FAIL=1, UNKNOWN/lỗi tham số=2.
- Video chỉ hỗ trợ đánh giá thời gian theo CFR (frame_index/FPS). Webcam dùng monotonic time sau read; buffering/PWM/độ trễ chưa đo, không hứa hẹn độ chính xác thời gian tuyệt đối.
- GUI chỉ khi chọn ROI hoặc thêm `--show`, mặc định không GUI.

**20 test đã pass ngày 21/10 và chạy lại ngày 22/10 vẫn pass.** Test chủ yếu chuỗi nhãn thời gian và vector độ sáng; có kiểm tra âm trên ảnh USB thật. Đây không phải đánh giá độ chính xác trên video LED sáng.

Lệnh kiểm thử an toàn, không mở camera:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_led_counter.py -v
.\.venv\Scripts\python.exe -B led_counter\check_led_counter.py --help
```

Chỉ khi có ảnh/video và người dùng muốn dùng mới làm theo `led_counter/README.md`. Đừng tích hợp băng tải ngay chỉ vì module đã tồn tại.

## 9. Môi trường và kiểm thử ngày bàn giao

Đã kiểm tra 22/10:

- Python **3.11.9**, executable `.venv\Scripts\python.exe`.
- OpenCV **5.0.0**, NumPy **2.4.6**.
- Có runtime Python embedded ở `.venv/runtime`; môi trường từng được sửa vì Python hệ thống cũ không còn.
- Kiểm tra AST/cú pháp của 9 file Python ở gốc và `led_counter/` đạt.
- Test discovery tìm 34 test (20 LED +14 orientation lịch sử), **không có nghĩa 34 đã chạy đạt**.
- 20 LED test chạy lại đạt; bộ orientation cũ thiếu fixture nên không chạy lại trong lượt này.
- Không chạy lại bộ USB trong lượt bàn giao; dùng kết quả 21/10 đã lưu và xác nhận người dùng. Hash ảnh USB vẫn khớp bản mẫu ghi nhận.

`requirements.txt` ghi numpy + opencv-python-headless. GUI chọn ROI cần bản OpenCV có GUI trên Windows. Không cài đồng thời các gói OpenCV xung đột mà chưa kiểm tra môi trường. Sang Pi/Linux tạo môi trường phù hợp riêng, **không sao chép venv Windows để chạy trên Pi**.

Runner USB tự dựng ROOT từ vị trí script, nhưng JSON đã sinh có đường dẫn Windows tuyệt đối. Nếu chuyển thư mục/máy, dùng runner tạo lại cấu hình/đường dẫn rồi kiểm tra preview.

Hash các file cần giữ nguyên:

```text
config.json        daa1909ae4a593984c6d0e0db29ffc6ee143331778ada42d56ab69ca9d369aa9
truth.json         caf76f4b75447e35e32cf4d16f7f08547e09b94942fcdaf12f8b49aba5a0bb1e
board_usb_ok.jpg   5433bfa7b3a6c5754d6f0bbc72a6bd978dd9becfbae828fdf19eef1db1049a3a
2_1.jpg            8fa98430b17b996dc42a5e1c08c28de80697cc70294bbe6c1ac5ddca53771253
2_2.jpg            d7bcb11118980905cef3026b4b8b58c91d1692f6bcaeb5590ecba253f73cbcac
2_3.jpg            ad05a6cadbac1df46cc6116b03ee59402c5fac5c43f9b4fa12b4713e1028da32
3.jpg              686003de2721b226ebe5ad5b7cb44912f15d29e898d272dca9810ff328ad6d96
```

## 10. Khử méo và camera: bối cảnh lịch sử

- Trước đây dùng camera Pi, ảnh bị méo cong; từng thử `undistort_board.py`.
- Script dùng mô hình radial division một tham số, giả tâm ảnh ở giữa; fit độ thẳng hai cạnh PCB bằng RMS/SVD, sau đó warp phối cảnh. Không phải calibration đầy đủ.
- Cải thiện RMS trên chính cạnh dùng fit không phải kiểm chứng độc lập; không khôi phục blur/parallax hoặc tự bảo đảm kiểm tra linh kiện.
- Nền caro vải từng thử không nhận được góc chessboard với các mẫu đã thử; không dùng làm bảng chuẩn phẳng đã biết hình học.
- Không có `camera_calibration.npz` đã hiệu chuẩn. Không phải cứ USB là không méo.
- Người dùng đã chuyển sang VOVOVA USB; ưu tiên tận dụng bộ ảnh hiện tại, không quay lại việc mua camera trừ khi có yêu cầu.

## 11. Tài liệu tham khảo lý thuyết đã trao đổi

Người dùng muốn có nguồn để viết báo cáo. Phân biệt **cơ sở thuật toán** với tuyên bố code sao chép từ nguồn: chưa có lịch sử chứng minh toàn pipeline lấy từ bài nào. Các ngưỡng và quy tắc kết hợp là tham số thực nghiệm của dự án.

- HSV color segmentation; mathematical morphology; contours/connected components.
- SIFT/ratio test: Lowe (2004), *Distinctive Image Features from Scale-Invariant Keypoints*: https://www.cs.ubc.ca/~lowe/keypoints/
- Homography/feature matching: https://docs.opencv.org/4.13.0/d1/de0/tutorial_py_feature_homography.html
- ECC: tìm *Parametric Image Alignment using Enhanced Correlation Coefficient Maximization*, Evangelidis và Psarakis; hàm OpenCV `findTransformECC`.
- NCC/template matching: https://docs.opencv.org/4.13.0/d4/dc6/tutorial_py_template_matching.html
- Morphology: https://docs.opencv.org/4.13.0/d9/d61/tutorial_py_morphological_ops.html
- Hough circles: https://docs.opencv.org/4.13.0/d4/d70/tutorial_hough_circle.html
- MAGSAC++: Baráth et al., CVPR 2020, *MAGSAC++, a Fast, Reliable and Accurate Robust Estimator*.
- Phát hiện thiếu: tìm `CIELAB color segmentation foreground area ratio reference image PCB missing component detection`. Code dùng khoảng cách trong kênh a,b, không được tự gọi là CIEDE2000.
- Division distortion: Fitzgibbon (2001), https://www.robots.ox.ac.uk/~vgg/publications/2001/Fitzgibbon01b/ — script thử nghiệm không triển khai toàn bộ estimator trong bài.
- IoU/precision/recall chỉ đánh giá khung đề xuất; không đồng nghĩa độ chính xác kiểm tra chiều toàn hệ thống.

## 12. Thứ tự công việc nên tiếp tục

1. Khi bắt đầu chat mới: đọc file này, `AGENTS.md`, xem các file đúng vấn đề người dùng đang yêu cầu. Không làm lại từ đầu hoặc tự đổi kiến trúc.
2. Nếu người dùng muốn hoàn thiện kiểm tra linh kiện: ưu tiên lỗi màu nền trong presence, bổ sung ảnh USB thiếu linh kiện thật và kiểm thử hồi quy chiều 4 ảnh.
3. Giữ LED counter riêng cho tới khi người dùng muốn kích hoạt; khi đó cần ảnh tắt/số 8, video thật và hiệu chuẩn ROI/thời gian.
4. Chỉ tích hợp Pi/băng tải khi có yêu cầu và thông tin phần cứng. Không dùng frame cũ sau khi bo dừng; chưa có giải pháp này trong code.
5. Khi báo cáo, ghi rõ phần đã chạy/xác nhận và phần giả thuyết/chưa kiểm chứng. Không nói “mọi thứ ổn định” vì mới có bộ thử nhỏ.

## 13. Nội dung dán vào chat tài khoản mới

> Tôi đang tiếp tục project kiểm tra PCB ở thư mục này. Hãy đọc AGENTS.md và BAN_GIAO_CODEX.md trước. Camera hiện tại là VOVOVA USB 1080p 30fps. Kiểm tra chiều U1/U2/LED đã đúng cả 4 ảnh và tôi đã xác nhận; giữ phần đó. Phần có/thiếu trên ảnh USB còn lỗi lấy màu nền trong check_presence.py. Module led_counter đã viết riêng, chưa cần kích hoạt/tích hợp. Đừng sửa ảnh gốc, truth.json hoặc config.json cũ. Hãy nắm trạng thái và tiếp tục theo yêu cầu tiếp theo của tôi, không làm lại từ đầu.

Để chuyển project, giữ toàn bộ mã nguồn, `ffi/`, `outputs/usb_20261021/`, `led_counter/`, `tests/`, các JSON và tài liệu. Nếu vẫn dùng cùng máy/thư mục thì các file đã ở đây; nếu sang máy khác cần mang theo chúng và tạo lại môi trường phù hợp. Không giả định tài khoản mới tự biết lịch sử chat này — dùng tài liệu bàn giao làm ngữ cảnh.
