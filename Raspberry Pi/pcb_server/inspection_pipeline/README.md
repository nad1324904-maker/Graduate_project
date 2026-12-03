# Luồng kiểm tra một bo — mô phỏng trước

## Xem camera liên tục và chụp khi ổn định (mới)

Trên màn hình Pi hoặc desktop Pi qua VNC, từ thư mục project:

```bash
python3 -B inspection_pipeline/live.py --camera /dev/video0 --stable-seconds 4 --out outputs/live_bo_01
```

Camera được mở một lần và giữ luồng hình liên tục. Khung căn mặc định lấy từ ảnh raw. Nếu cần tự đặt khung:

```bash
python3 -B inspection_pipeline/live.py --camera /dev/video0 --stable-seconds 4 --select-guide --out outputs/live_bo_02
```

Vẽ khung sát toàn bộ PCB rồi Enter; không vẽ chỉ riêng IC. Có thể dùng `--guide X Y W H` với tọa độ theo độ phân giải ảnh camera thực tế. Hướng và bố cục camera phải tương ứng mẫu raw. Vị trí bo được chấp nhận khi tâm lệch không quá khoảng 3% kích thước khung, kích thước bo xấp xỉ khung và hầu hết bo nằm trong khung. Khung là hướng dẫn có dung sai, không phải xác nhận chính xác cơ khí tuyệt đối.

Sau 2 giây khởi động camera, chương trình liên tục kiểm tra:

- Có vùng bo sáng trên nền xanh/tối trong khung căn.
- Ảnh có đủ tương phản, độ nét tối thiểu và không có tỷ lệ vùng sáng bão hòa quá lớn.
- Sai khác giữa các frame dưới ngưỡng; đối chiếu cả frame gốc của khoảng ổn định để tránh chuyển động chậm tích lũy.
- Điều kiện phải giữ liên tục 3–5 giây (`--stable-seconds`, mặc định 4). Bo ra khỏi khung, ảnh đổi quá ngưỡng hoặc gap frame >0.25 giây làm bộ đếm bắt đầu lại.

Khi đạt điều kiện, copy nguyên frame mới nhất trước khi vẽ khung, lưu capture.png rồi chạy phân tích nền trên một worker. Cửa sổ camera vẫn cập nhật trong khi phân tích. Chỉ chụp một lần, xuất một result.json/result.png rồi giữ trạng thái kết quả; không tự nhận bo kế tiếp. Nhấn Q hoặc Esc để đóng. Khung căn có màu xanh chỉ có nghĩa vị trí/chất lượng đang phù hợp, không phải PCB đã đạt.

Phiên bản này tự phát hiện vị trí bằng ảnh để mô phỏng cảm biến. Chưa nối GPIO, không thực sự dừng motor. Khi nối phần cứng cần thêm điều kiện cảm biến và tín hiệu dừng băng tải trước khi bắt đầu đếm ổn định. Chưa kiểm tra LED đếm điện 0–9.

Cần OpenCV có GUI để xem cửa sổ (bản headless không hỗ trợ imshow). Chạy trên desktop/VNC Pi, không phải SSH thuần không có màn hình. Không mở Guvcview/fswebcam cùng lúc với live.py; chương trình tự đọc camera và chụp từ luồng đang mở. Các yêu cầu kích thước/FPS phụ thuộc driver; kích thước thực tế được lưu trong guide.json. Không cài chồng nhiều gói OpenCV xung đột.

Đã kiểm thử không GUI bằng pixel từ ảnh PCB thật: 6 test về thời gian ổn định, ra khỏi khung, gap frame, thay đổi sáng tích lũy và chất lượng. 7 test trình tự cũ tiếp tục đạt. Chưa mở camera Pi hoặc xác nhận tốc độ/quá trình GUI trực tiếp trong lượt phát triển này. Ngưỡng chuyển động/chất lượng và bộ tách vùng bo cần thử thực tế với ánh sáng hiện tại; chúng không bảo đảm ảnh hoàn toàn không nhiễu.

**Giới hạn presence vẫn giữ:** sau khi tự chụp, nếu mô hình nền cũ không đáng tin thì kết quả cuối là UNKNOWN và bỏ qua chiều. Việc thêm camera trực tiếp không sửa lỗi này.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_live_stability.py -v
```

Các mục bên dưới mô tả chế độ ảnh tĩnh/chụp lệnh từng lần trước đây; chế độ live dùng live.py riêng.

Phạm vi được xác nhận ngày 28/10/2026: cảm biến/băng tải chưa nối Pi; chỉ mô phỏng tín hiệu. Chưa cấp nguồn hay kiểm tra LED đếm 0–9. Không điều khiển GPIO.

## Trình tự

1. Băng tải mô phỏng chạy.
2. Người dùng nhấn Enter để giả lập cảm biến báo có PCB; `--auto-trigger` giả lập tự động cho kiểm thử không GUI.
3. Băng tải mô phỏng dừng.
4. Chờ 3 giây mặc định; có thể đổi `--settle`. Đây là chờ theo thời gian, không phải đo bo đã hết rung.
5. Chụp ảnh mới qua fswebcam trên Pi, hoặc đọc một ảnh PCB thật đã lưu khi thử trên PC.
6. Căn chỉnh và kiểm tra đủ linh kiện.
7. Thiếu chắc chắn => FAIL, mã MISSING_COMPONENT:tên; bỏ qua chiều.
8. Chưa đủ tin cậy về có/thiếu => UNKNOWN; bỏ qua chiều.
9. Chỉ khi xác nhận đủ mới kiểm tra chiều U1/U2/LED. Có ngược => FAIL; chưa chắc => UNKNOWN; tất cả phù hợp => PASS trong phạm vi ngoại quan.
10. Lưu một result.json và một result.png, sau đó giữ dừng. Không tự chạy tiếp bo kế tiếp.

PASS không xác nhận chức năng điện; JSON luôn ghi electrical_test=not_performed. Lỗi chụp ảnh, lỗi căn chỉnh hoặc hết thời gian chờ cảm biến đều không được biến thành PASS. Driver mô phỏng không xác nhận được chuyển động cơ khí thực.

## Chạy trên Windows bằng ảnh thật

Từ gốc project, chọn thư mục kết quả mới mỗi lần:

```powershell
.\.venv\Scripts\python.exe -B inspection_pipeline\run.py --image ffi\test\my_photo-1.jpg --out outputs\chu_trinh_bo_01
```

Nhấn Enter tại lời nhắc để giả lập PCB chạm cảm biến. Sau 3 giây chương trình đọc ảnh và chạy kiểm tra. Chỉ stdout cuối là kết quả kiểm tra; các giai đoạn có trong nhật ký events của result.json.

Để kiểm thử tự động, bỏ thời gian chờ và giả lập cảm biến ngay:

```powershell
.\.venv\Scripts\python.exe -B inspection_pipeline\run.py --image ffi\test\my_photo-1.jpg --auto-trigger --settle 0 --out outputs\chu_trinh_tu_dong_01
```

`--image` chỉ kiểm thử trình tự và thuật toán trên ảnh thật, không chứng minh hoạt động chụp ảnh/băng tải thực tế.

## Chụp USB trên Pi sau này

Môi trường Pi cần Python/OpenCV/numpy và fswebcam. Không dùng venv Windows trên Pi. Từ thư mục project trên Pi:

```bash
python3 -B inspection_pipeline/run.py --camera /dev/video0 --out outputs/chu_trinh_pi_01
```

Driver băng tải và cảm biến vẫn mô phỏng; Enter là tín hiệu giả lập. Sau khoảng chờ mới mở tiến trình fswebcam để nhận ảnh mới 1920x1080, bỏ các frame khởi động và lưu capture.jpg trong thư mục riêng của chu trình. Đóng ứng dụng khác đang giữ camera trước khi chạy. Không tự khẳng định thông số màu được giữ nếu ứng dụng camera khác thay đổi chúng.

## Giới hạn quan trọng hiện tại

Thuật toán có/thiếu trong check_presence.py còn lỗi trên ảnh USB màu nhạt. Chương trình mới kiểm tra chất lượng mô hình nền: thiếu mẫu nền HSV hoặc gần toàn bộ bo bị coi là non-board => PRESENCE_BACKGROUND_UNRELIABLE, UNKNOWN. Với ảnh my_photo-1 thử ngày 28/10, cả mẫu và ảnh kiểm tra có 0 pixel nền đạt bộ lọc cũ, nonboard_fraction=1.0. Nhánh chiều được bỏ qua đúng thiết kế. Đây không phải lỗi thiếu linh kiện đã được xác nhận.

Do đó chưa thể tuyên bố chu trình nhận dạng đầy đủ đã hoạt động đúng trên camera hiện tại. Cần sửa phần có/thiếu và kiểm chứng bằng ảnh USB thiếu linh kiện thật trước khi xác nhận PASS ngoại quan. Không có cờ ép bỏ qua presence để báo đạt.

config_raw.json ở đây là cấu hình thử riêng cho đủ 16 vị trí, kế thừa vùng chiều U1/U2/LED đã thử; ROI của 13 linh kiện còn lại mới được khoanh theo ảnh raw và chưa kiểm chứng bằng mẫu thiếu. Không sửa config.json hoặc truth.json ở gốc.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_inspection_pipeline.py -v
```

7 test trình tự đạt: dừng trước chụp, chờ đủ, có/thiếu trước chiều, thiếu/chưa chắc không chạy chiều, lỗi camera/cảm biến giữ dừng, chưa kiểm tra điện. Đây là test logic dùng driver giả lập, không phải số đo độ chính xác nhận dạng ảnh.

Mã mới: engine.py (điều phối), run.py (adapter ảnh/camera và cổng chất lượng presence), config_raw.json (cấu hình riêng), tests/test_inspection_pipeline.py. Chưa sửa thuật toán trong check_presence.py, check_orientation.py hoặc align.py. Bước tiếp theo là hoàn thiện presence; sau đó mới nối cảm biến/driver thật và bổ sung phép thử LED khi được yêu cầu.
