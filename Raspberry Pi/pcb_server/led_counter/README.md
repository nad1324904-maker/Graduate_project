# Kiểm tra chức năng đếm LED 7 đoạn — module riêng

**Chưa tích hợp vào kiểm tra linh kiện hoặc băng tải. Không tự cấp nguồn mạch,
không tự mở camera khi chạy các script kiểm tra linh kiện hiện tại.**

Nhận dạng bảy thanh a–g bằng độ sáng đã hiệu chuẩn, xác nhận nhiều khung hình,
kiểm tra chuỗi `0 → 1 → … → 9 → 0`. Mặc định 0,5 giây/số, sai số thời gian ±50%,
ít nhất 3 khung hình và 0,06 giây cho một quan sát ổn định. Đây là thông số khởi
đầu cần kiểm chứng thực tế, không phải thông số đã đo của webcam.

## Chuẩn bị khi bắt đầu sử dụng

1. Gá camera/bo cố định và chụp LED thẳng, chữ số dựng đứng. Giữ nguyên ánh sáng,
   độ phân giải, focus và exposure; khóa các chế độ tự động nếu thiết bị hỗ trợ.
2. Chụp ảnh **LED tắt** và **LED thực sự sáng số 8**. Camera, bo và thông số không
   được dịch chuyển giữa hai ảnh. Các thanh trắng của LED chưa cấp điện không
   được dùng thay cho ảnh sáng số 8. Chưa có hai ảnh này thì chưa thể chạy kiểm tra.
3. Hai ảnh và video/webcam phải cùng kích thước. `board_usb_ok.jpg` hiện là
   1531×1080 trong khi các ảnh thử là 1920×1080; không dùng lẫn hai kích thước.
4. Khi chụp ngang như ảnh USB hiện tại, `--rotate 270` xoay ảnh 90° ngược chiều
   kim đồng hồ. ROI luôn tính **sau khi xoay**.

## Chọn ROI (Windows, OpenCV có GUI)

Tại thư mục gốc project, sau khi có ảnh `ffi/led_8.jpg`:

```powershell
.\.venv\Scripts\python.exe -B led_counter\check_led_counter.py select-roi --image ffi\led_8.jpg --rotate 270
```

Khoanh sát riêng phần bảy thanh của chữ số, bỏ vỏ đen, chân và chấm thập phân.
Chương trình in `--roi X Y W H`; dùng đúng bốn giá trị đó ở bước kế tiếp.
Lệnh này chỉ in tọa độ, không sửa ảnh. GUI chỉ được gọi khi yêu cầu `select-roi`
hoặc `--show`; các chế độ khác chạy không cần cửa sổ.

## Hiệu chuẩn

Ví dụ trong PowerShell (bốn tọa độ dưới đây phải thay bằng ROI vừa chọn):

```powershell
$roiX = 447
$roiY = 395
$roiW = 158
$roiH = 225
.\.venv\Scripts\python.exe -B led_counter\check_led_counter.py calibrate --off ffi\led_off.jpg --eight ffi\led_8.jpg --rotate 270 --roi $roiX $roiY $roiW $roiH --config led_counter\usb_led.json
```

Tọa độ ví dụ chỉ minh họa cú pháp, không phải cấu hình đã hiệu chuẩn. Chương
trình yêu cầu mỗi thanh sáng hơn lúc tắt ít nhất 15/255. Cấu hình không đạt sẽ
bị từ chối; không tự ghi đè file cấu hình đã có. Nếu đổi bố trí, dùng tên file mới.

## Kiểm tra video hoặc webcam

Video phải có tốc độ khung hình cố định (CFR); chương trình dùng chỉ số khung
hình/FPS làm thời gian. Không dùng video tua nhanh, quay chậm hoặc có cắt ghép
để đánh giá thời gian đếm thật.

```powershell
.\.venv\Scripts\python.exe -B led_counter\check_led_counter.py check --video ffi\led_dem.mp4 --config led_counter\usb_led.json --period 0.5 --out led_counter\results\video_lan1
```

Webcam (chỉ số camera có thể phải đổi từ 0 sang 1):

```powershell
.\.venv\Scripts\python.exe -B led_counter\check_led_counter.py check --camera 0 --config led_counter\usb_led.json --period 0.5 --fps 30 --show --out led_counter\results\camera_lan1
```

Mở camera trước, cấp nguồn mạch ngay trong cửa sổ chờ số 0 mặc định 3 giây.
Có thể tăng bằng `--start-timeout 8 --duration 18` để có thời gian thao tác.
Chương trình quan sát tối đa 12 giây theo mặc định, thoát sớm khi có kết luận.
`--fps 30` là yêu cầu gửi cho camera, không bảo đảm tốc độ thu/xử lý thực tế.
Ảnh nhận được khác kích thước hiệu chuẩn sẽ bị từ chối.

## Kết quả

- `PASS`: thấy đủ vòng 0–9 rồi trở về 0, thứ tự và thời gian đạt cấu hình.
- `FAIL`: có quan sát ổn định cho thấy sai thứ tự, thời gian giữ số ngoài dung
  sai hoặc đứng quá lâu ở một số. Đây là lỗi chức năng quan sát được, chưa xác
  định linh kiện gây lỗi.
- `UNKNOWN`: ảnh không đọc được quá 0,25 giây, khoảng cách giữa hai khung hình
  trên 0,2 giây, không thấy số 0 trong thời gian chờ, hết video trước khi đủ vòng,
  kích thước sai hoặc người dùng nhấn q. Không quy những trường hợp này thành
  lỗi mạch. Tổ hợp thanh sáng không hợp lệ kéo dài cũng được xếp UNKNOWN vì
  chưa phân biệt được lỗi thanh LED với PWM, lóa hoặc ảnh mờ.

Trong thư mục kết quả mới có `result.json`, ảnh mỗi lần chuyển số,
`last_frame.png` và ảnh cắt `last_digit.png`. Không ghi đè thư mục đã có.
Exit code: 0 = PASS, 1 = FAIL, 2 = UNKNOWN hoặc lỗi đầu vào.

## Kiểm thử đã có và giới hạn

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_led_counter.py -v
```

Kiểm thử logic thời gian dùng chuỗi nhãn số, không phải ảnh PCB giả lập. Có
kiểm tra âm trên ảnh USB thật: cùng một ảnh LED chưa cấp nguồn không thể dùng
đồng thời làm mẫu tắt và mẫu sáng số 8. Không thay đổi ảnh thật.

Ngày 21/10/2026: 20 kiểm thử đạt; kiểm tra cú pháp Python và trợ giúp CLI đạt.
Các kiểm thử này không xác nhận độ chính xác nhận dạng trên video thực tế.

**Chưa kiểm chứng nhận dạng video LED sáng thật, webcam trực tiếp hoặc Pi 5.**
Không xử lý di chuyển bo, hiệu chỉnh phối cảnh, khử méo, PWM/quét LED hay độ trễ
bộ đệm webcam. Nếu ảnh chớp/thiếu thanh, cần điều chỉnh exposure và kiểm chứng
trên video thực tế. Không dùng kết quả module này để thay thế kiểm tra điện.

Không import hay sửa `check_presence.py`, `check_orientation.py`, `align.py`,
`config.json`, `truth.json`. Chỉ chạy khi người dùng gọi script riêng ở thư mục này.

## Bat dau tu so bat ky (30/11/2026)

`SequenceTracker(any_start=True)` (dung trong `inspection_pipeline/function_test.py`, buoc kiem tra
chuc nang tren day chuyen): bat dau tu so on dinh dau tien k, PASS khi thay du vong k -> ... -> k
(du 10 so). So dau khong kiem tra thoi gian giu (camera thay giua chung). CLI `check` van cho so 0 nhu cu.
