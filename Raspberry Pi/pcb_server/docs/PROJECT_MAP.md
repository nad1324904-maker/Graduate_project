# Bản đồ chức năng dự án PCB

> 27/11/2026: thư mục đã sắp xếp lại — xem sơ đồ mới trong [`README.md`](../README.md). Ảnh/thử nghiệm cũ nằm trong `ffi/legacy/`, công cụ trong `tools/`; các đường dẫn cũ bên dưới là lịch sử.

> Tài liệu này chỉ dùng để tra cứu. Chương trình không đọc file này khi chạy.
> Các đường dẫn bên dưới đều tính từ thư mục gốc của dự án.

## Tổng quan

Dự án dùng Python và OpenCV để kiểm tra một mẫu PCB qua ảnh. Mục tiêu hiện có là căn ảnh PCB, kiểm tra có/thiếu linh kiện và kiểm tra chiều U1, U2, DS1. Pipeline hiện hành xử lý một PCB với cảm biến và băng tải mô phỏng. Raspberry Pi 5, webcam USB, cảm biến thật, băng tải thật, kiểm tra màu điện trở, kiểm tra LED cấp nguồn và SCARA vẫn chưa được tích hợp hoàn chỉnh.

Ảnh tham chiếu raw hiện hành là [`ffi/raw.jpg`](../ffi/raw.jpg). Profile runtime hiện hành của pipeline là [`inspection_pipeline/config_raw.json`](../inspection_pipeline/config_raw.json). Không trộn profile này với [`truth.json`](../ffi/legacy/configs/truth.json), [`config.json`](../ffi/legacy/configs/config.json) hoặc các profile lịch sử trong `outputs/`.

## Quan hệ giữa các module

```text
ffi/raw.jpg + inspection_pipeline/config_raw.json
                         |
                         v
                 align.py + locate_components.py
                         |
                         v
                 Presence trong check_presence.py
                    | PASS                 | FAIL / UNKNOWN
                    v                      v
     Orientation trong check_orientation.py  Ket thuc ket qua, khong chay Orientation
                    |
                    v
        inspection_pipeline/engine.py va run.py

camera_guide.py --> chi preview va can vi tri
inspection_pipeline/live.py --> preview + do on dinh + goi pipeline mot lan
led_counter/ --> module doc lap, chua noi vao Pipeline
```

Luồng Pipeline hiện hành là:

```text
Camera → Căn chỉnh ảnh → Presence
                         ├─ PASS    → Orientation
                         ├─ FAIL    → FAIL, không chạy Orientation
                         └─ UNKNOWN → UNKNOWN, không chạy Orientation
```

## 1. Xử lý ảnh và căn chỉnh PCB

Mục đích là phát hiện vùng PCB, đưa ảnh kiểm tra về cùng hệ tọa độ ảnh mẫu và cung cấp ảnh đã căn cho Presence hoặc Orientation.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`align.py`](../align.py) | Căn ảnh bằng góc PCB, SIFT/ORB, homography, ECC và ROI tĩnh. Đây là module dùng chung của Presence, Orientation, Pipeline và test. | Source hiện hành, dùng chung |
| [`locate_components.py`](../locate_components.py) | Tách vùng PCB, phát hiện biên bo, đề xuất ROI và hỗ trợ khoanh thủ công. `align.py` import `find_board()`. | Source hiện hành, dùng chung |
| [`undistort_board.py`](../undistort_board.py) | Thử nghiệm giảm méo radial từ một ảnh PCB. Không thuộc Pipeline kiểm tra linh kiện. | Công cụ thử nghiệm độc lập |
| [`ffi/verification/alignment_fix/`](../ffi/verification/alignment_fix) | Ảnh, JSON và debug so sánh nhiều phương án alignment. | Dữ liệu thử nghiệm lịch sử |
| [`ffi/verification/distortion/`](../ffi/verification/distortion) | Kết quả liên quan thử giảm méo ảnh. | Dữ liệu thử nghiệm lịch sử |

## 2. Kiểm tra có hoặc thiếu linh kiện

Mục đích là kiểm tra từng ROI có còn vùng linh kiện hay không sau căn chỉnh. Presence phải đạt trước khi Pipeline gọi Orientation.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`check_presence.py`](../check_presence.py) | So sánh tỷ lệ vùng khác nền PCB trong ROI và tính NCC tham khảo. | Source hiện hành |
| [`inspection_pipeline/run.py`](../inspection_pipeline/run.py) | Gọi Presence và chặn kết quả khi mô hình nền không đáng tin cậy. | Source hiện hành |
| [`inspection_pipeline/config_raw.json`](../inspection_pipeline/config_raw.json) | Chứa 16 ROI runtime hiện hành, trong đó các ROI ngoài U1/U2/DS1 chưa được xác minh bằng bộ ảnh thiếu thật. | Cấu hình hiện hành |
| [`outputs/pipeline_20261028_01/result.json`](../outputs/pipeline_20261028_01/result.json) | Kết quả lưu cho thấy `PRESENCE_BACKGROUND_UNRELIABLE`. | Kết quả lịch sử quan trọng |
| [`ffi/verification/presence_regression.json`](../ffi/verification/presence_regression.json) | Regression Presence trên bộ ảnh cũ. | Kết quả lịch sử |

Trạng thái hiện tại là Presence chưa đáng tin cậy trên profile webcam USB/raw mới. Không xem các kết quả Presence lịch sử là xác nhận chất lượng production.

## 3. Kiểm tra chiều linh kiện

Mục đích là kiểm tra chiều U1, U2 và DS1 sau khi Presence trả `PASS`.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`check_orientation.py`](../check_orientation.py) | Kiểm tra notch/thân IC, marker LED, cùng các fallback riêng cho U1 và U2. | Source hiện hành |
| [`ffi/raw.jpg`](../ffi/raw.jpg) | Ảnh PCB đúng chiều được người dùng xác nhận. | Ảnh tham chiếu hiện hành |
| [`ffi/1.jpg`](../ffi/1.jpg), [`ffi/2.jpg`](../ffi/2.jpg), [`ffi/3.jpg`](../ffi/3.jpg) | Ảnh test thay đổi chiều linh kiện. | Dữ liệu kiểm thử hiện hành |
| [`outputs/raw_reference_20261023/config_raw.json`](../outputs/raw_reference_20261023/config_raw.json) | Profile 3 ROI U1/U2/DS1 phục vụ runner Orientation raw. | Cấu hình thử nghiệm/raw |
| [`outputs/raw_reference_20261023/`](../outputs/raw_reference_20261023) | Runner raw, probe U1/U2, báo cáo và kết quả Orientation. | Thử nghiệm và regression lịch sử |
| [`ffi/test/`](../ffi/test) | Ảnh `my_photo-*`, CSV, Markdown và ảnh tổng hợp chiều. | Bộ ảnh phát triển |
| [`ffi/verification/new_cases/`](../ffi/verification/new_cases) | Thử nghiệm IC1/IC2, golden bridge và alignment. | Dữ liệu lịch sử |

Quy ước đã xác nhận là U1 đúng chiều khi dấu bán nguyệt hướng về phía nút nhấn trên ảnh raw chưa xoay. Không dùng tên hoặc thứ tự ảnh để suy hướng linh kiện.

## 4. Điều phối quy trình kiểm tra PCB

Mục đích là điều phối một chu trình PCB, kết hợp driver mô phỏng, chờ ổn định cố định, chụp ảnh và tổng hợp trạng thái.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`inspection_pipeline/engine.py`](../inspection_pipeline/engine.py) | Khai báo `StageResult`, điều phối `inspect_assembly()` và `run_cycle()`. Bảo đảm Presence chạy trước Orientation. | Source hiện hành |
| [`inspection_pipeline/run.py`](../inspection_pipeline/run.py) | Nạp ảnh hoặc chụp qua `fswebcam`, dùng băng tải/cảm biến mô phỏng và ghi kết quả một PCB. | Source hiện hành |
| [`inspection_pipeline/__init__.py`](../inspection_pipeline/__init__.py) | Đánh dấu package Python. | Source hỗ trợ |
| [`inspection_pipeline/config_raw.json`](../inspection_pipeline/config_raw.json) | Profile runtime 16 linh kiện và ảnh raw. | Cấu hình hiện hành |
| [`inspection_pipeline/README.md`](../inspection_pipeline/README.md) | Hướng dẫn chạy Pipeline và giới hạn hiện tại. | Tài liệu hiện hành |

Pipeline chưa có GPIO thật, cảm biến thật, driver motor thật, SCARA hay vòng lặp tự động cho PCB kế tiếp.

## 5. Camera và kiểm tra độ ổn định

Mục đích là mở camera, căn PCB vào khung và bảo đảm ảnh không rung hoặc quá mờ trước khi phân tích.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`camera_guide.py`](../camera_guide.py) | Preview camera độc lập và khung căn PCB có thể di chuyển. Không chạy kiểm tra linh kiện, không ghi config. | Source hiện hành, công cụ hỗ trợ |
| [`inspection_pipeline/live.py`](../inspection_pipeline/live.py) | Preview, guide box, ổn định 3–5 giây và phân tích một lần. | Source hiện hành, chưa xác minh live trên Pi |
| [`inspection_pipeline/stability.py`](../inspection_pipeline/stability.py) | Kiểm tra PCB trong guide, độ nét, chói, chuyển động và gap giữa frame. | Source hiện hành |
| [`outputs/pi_camera_20261023/`](../outputs/pi_camera_20261023) | Kết quả thử camera Pi cũ. | Dữ liệu lịch sử |
| [`ffi/camera-manual.jpg`](../ffi/camera-manual.jpg) | Ảnh webcam/Pi sau chỉnh camera. | Ảnh kiểm thử |
| [`ffi/camera-negative.jpg`](../ffi/camera-negative.jpg) | Ảnh qua filter negative phục vụ nghiên cứu dấu chiều. | Ảnh thử nghiệm, không dùng Presence |

## 6. Kiểm tra LED bảy đoạn

Mục đích là kiểm tra riêng LED có sáng và đếm đúng chuỗi `0 → 1 → … → 9 → 0` sau khi PCB được cấp nguồn.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`led_counter/check_led_counter.py`](../led_counter/check_led_counter.py) | Hiệu chuẩn LED, đọc bảy thanh, xác nhận chuỗi và thời gian hiển thị. | Source hiện hành, độc lập |
| [`led_counter/__init__.py`](../led_counter/__init__.py) | Đánh dấu package Python. | Source hỗ trợ |
| [`led_counter/README.md`](../led_counter/README.md) | Hướng dẫn hiệu chuẩn bằng ảnh LED tắt và ảnh LED sáng số 8. | Tài liệu hiện hành |
| [`tests/test_led_counter.py`](../tests/test_led_counter.py) | Test logic chuỗi LED và calibration. | Kiểm thử tự động |

Module chưa có hiệu chuẩn LED sáng thật, chưa được tích hợp vào Pipeline và chưa kiểm chứng trực tiếp trên Pi 5.

## 7. Công cụ tạo ROI và cấu hình

Mục đích là khoanh vùng linh kiện, tạo config và đánh giá annotation. Các profile cũ và raw hiện hành phải được tách biệt khi tra cứu.

| Thành phần | Vai trò | Phân loại |
|---|---|---|
| [`annotate_and_compare.py`](../annotate_and_compare.py) | GUI khoanh ROI và so sánh annotation theo IoU. | Công cụ hiện hành |
| [`make_config.py`](../make_config.py) | Tạo config từ annotation/truth và gắn ROI notch cho IC. | Công cụ hiện hành |
| [`truth.json`](../ffi/legacy/configs/truth.json) | Annotation của ảnh điện thoại cũ. | Cấu hình lịch sử, bảo toàn |
| [`config.json`](../ffi/legacy/configs/config.json) | Profile 16 ROI của `board.jpg` cũ. | Cấu hình lịch sử, bảo toàn |
| [`rois.json`](../rois.json) | ROI tự động hoặc annotation lịch sử. | Dữ liệu lịch sử |
| [`inspection_pipeline/config_raw.json`](../inspection_pipeline/config_raw.json) | Profile runtime raw/webcam hiện hành, 16 linh kiện. | Cấu hình hiện hành |
| [`outputs/raw_reference_20261023/config_raw.json`](../outputs/raw_reference_20261023/config_raw.json) | Profile raw cho 3 linh kiện Orientation. | Cấu hình thử nghiệm/raw |
| [`outputs/usb_20261021/adapted/config_usb.json`](../outputs/usb_20261021/adapted/config_usb.json) | Profile USB cũ đã thích nghi. | Cấu hình lịch sử |
| [`ffi/test/prepared/config_raw.json`](../ffi/test/prepared/config_raw.json) | Snapshot config sinh từ lần chạy cũ. | Cấu hình lịch sử |

## 8. Ảnh mẫu và dữ liệu kiểm thử

Mục đích là lưu ảnh tham chiếu, ảnh test và dữ liệu ảnh đã chuẩn bị. Các ảnh gốc phải được bảo toàn.

| Đường dẫn | Vai trò | Phân loại |
|---|---|---|
| [`ffi/`](../ffi) | Ảnh raw, ảnh hướng và một số kết quả Orientation. | Dữ liệu chính |
| [`ffi/raw.jpg`](../ffi/raw.jpg) | Mẫu PCB đúng chiều hiện hành. | Ảnh tham chiếu hiện hành |
| [`ffi/test/`](../ffi/test) | Ảnh `my_photo-*` còn lại sau khi loại ảnh nghiêng/méo và bảng tổng hợp. | Dữ liệu phát triển |
| [`ffi/test/prepared/`](../ffi/test/prepared) | Bản xoay/đã chuẩn bị từ các lần chạy cũ. | Dữ liệu sinh ra |
| [`ffi/verification/`](../ffi/verification) | ROI cắt, JSON, debug và regression. | Dữ liệu kiểm chứng lịch sử |

Các ảnh trong `ffi/` không tự được Pipeline quét toàn bộ. Runtime chỉ đọc ảnh hoặc config được chỉ định qua tham số và profile.

## 9. Kiểm thử tự động

Mục đích là kiểm tra hồi quy logic Pipeline, stability, Orientation raw và LED counter.

| File | Vai trò | Trạng thái đã biết |
|---|---|---|
| [`tests/test_inspection_pipeline.py`](../tests/test_inspection_pipeline.py) | Kiểm tra sensor/camera mô phỏng, thứ tự Presence → Orientation và trạng thái cuối. | Đạt tại mốc bàn giao |
| [`tests/test_live_stability.py`](../tests/test_live_stability.py) | Kiểm tra guide, độ ổn định, chất lượng ảnh và timestamps. | Đạt tại mốc bàn giao |
| [`tests/test_raw_orientation.py`](../tests/test_raw_orientation.py) | Regression raw reference, U1/U2/DS1 và USB cũ. | Đạt tại mốc bàn giao |
| [`tests/test_orientation.py`](../tests/test_orientation.py) | Regression Orientation/Presence trên profile lịch sử. | Bị chặn do thiếu `ffi/board.jpg` |
| [`tests/test_led_counter.py`](../tests/test_led_counter.py) | Test logic LED và calibration. | Logic đạt, một số test ảnh thật skip vì thiếu fixture |

## 10. Thử nghiệm và kết quả lịch sử

Mục đích là lưu bằng chứng phát triển, runner, probe, ảnh debug và kết quả cũ. Những thành phần này không phải runtime production.

| Đường dẫn | Vai trò |
|---|---|
| [`outputs/raw_reference_20261023/`](../outputs/raw_reference_20261023) | Runner raw, probe U1/U2, kết quả và tài liệu nghiên cứu Orientation |
| [`outputs/usb_20261021/`](../outputs/usb_20261021) | Kết quả thử webcam USB trước khi thích nghi |
| [`outputs/usb_20261021/adapted/`](../outputs/usb_20261021/adapted) | Regression USB sau sửa tách board, có giá trị hơn thư mục cha |
| [`outputs/pi_camera_20261023/`](../outputs/pi_camera_20261023) | Kết quả thử camera Pi |
| [`outputs/pi_negative_20261023/`](../outputs/pi_negative_20261023) | Kết quả thử ảnh negative |
| [`outputs/pipeline_20261028_01/`](../outputs/pipeline_20261028_01) | Kết quả chu trình Pipeline một PCB |
| [`result.json`](../archive/root_legacy_results/result.json) | Kết quả Presence cũ tại thư mục gốc |
| [`result_orientation.json`](../archive/root_legacy_results/result_orientation.json) | Kết quả Orientation cũ tại thư mục gốc |

Một số runner lịch sử ghi lại kết quả vào `ffi/` hoặc dựa trên đường dẫn cũ. Không xem chúng là lệnh production và không chạy tùy tiện.

## 11. Tài liệu và hướng dẫn

| File | Vai trò |
|---|---|
| [`AGENTS.md`](../AGENTS.md) | Quy tắc bắt buộc khi làm việc với dự án |
| [`CODEX_HANDOFF.md`](CODEX_HANDOFF.md) | Bàn giao chi tiết, baseline, kết quả kiểm thử và giới hạn hiện tại |
| [`BAN_GIAO_CODEX.md`](BAN_GIAO_CODEX.md) | Bàn giao lịch sử đến mốc trước đó |
| [`KIEM_THU.md`](KIEM_THU.md) | Báo cáo kiểm thử bộ ảnh cũ |
| [`.gitignore`](../.gitignore) | Quy tắc ignore nếu project được đưa vào Git sau này |
| [`requirements.txt`](../requirements.txt) | Dependency Python tối thiểu |

## Hướng dẫn tìm nhanh

| Nhu cầu | Nơi tra cứu trước |
|---|---|
| Sửa căn chỉnh ảnh | [`align.py`](../align.py), sau đó xem [`locate_components.py`](../locate_components.py) |
| Sửa kiểm tra thiếu linh kiện | [`check_presence.py`](../check_presence.py), [`inspection_pipeline/run.py`](../inspection_pipeline/run.py), [`inspection_pipeline/config_raw.json`](../inspection_pipeline/config_raw.json) |
| Sửa kiểm tra chiều IC/LED | [`check_orientation.py`](../check_orientation.py), [`ffi/raw.jpg`](../ffi/raw.jpg), [`outputs/raw_reference_20261023/`](../outputs/raw_reference_20261023) |
| Sửa điều phối Presence → Orientation | [`inspection_pipeline/engine.py`](../inspection_pipeline/engine.py) |
| Sửa chụp ảnh/Pi hoặc mô phỏng sensor-băng tải | [`inspection_pipeline/run.py`](../inspection_pipeline/run.py) |
| Sửa preview camera và độ ổn định | [`camera_guide.py`](../camera_guide.py), [`inspection_pipeline/live.py`](../inspection_pipeline/live.py), [`inspection_pipeline/stability.py`](../inspection_pipeline/stability.py) |
| Sửa LED đếm 0–9 | [`led_counter/check_led_counter.py`](../led_counter/check_led_counter.py), [`led_counter/README.md`](../led_counter/README.md) |
| Tạo hoặc rà ROI | [`annotate_and_compare.py`](../annotate_and_compare.py), [`make_config.py`](../make_config.py) |
| Xem test tự động | [`tests/`](../tests) |
| Xem kết quả và thử nghiệm cũ | [`outputs/`](../outputs), [`ffi/verification/`](../ffi/verification) |
| Hiểu quy tắc và trạng thái dự án | [`AGENTS.md`](../AGENTS.md), [`CODEX_HANDOFF.md`](CODEX_HANDOFF.md) |

## Quy tắc cập nhật bản đồ

1. File này chỉ là tài liệu tra cứu, không phải cấu hình runtime.
2. Chỉ thêm một chức năng vào bản đồ sau khi source hoặc dữ liệu tương ứng thực sự tồn tại.
3. Phân biệt rõ source hiện hành, cấu hình hiện hành, dữ liệu sinh ra và thử nghiệm lịch sử.
4. Không đổi đường dẫn trong bản đồ thành bằng chứng rằng runtime đã dùng đường dẫn mới.
5. Khi thêm profile camera hoặc profile PCB mới, ghi rõ ảnh tham chiếu, config, hệ tọa độ ROI và tình trạng kiểm chứng của profile đó.
