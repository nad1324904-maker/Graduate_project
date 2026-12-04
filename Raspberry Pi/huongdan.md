# Hướng dẫn: stream video trực tiếp từ Pi lên app master

**Mục tiêu:** khung "PCB hiện tại" trong app master hiện **video trực tiếp** từ camera trên Pi. Như vậy người vận
hành thấy PCB đang tới, đang dừng dưới camera, đang được kiểm tra, thay vì chỉ thấy 1 ảnh tĩnh sau khi có kết quả.

Phần **app master** (nhận và hiện video) do bên app làm. Bên Pi cần làm phần **gửi video** như mô tả dưới đây.
Giao thức hiện tại ở cổng 5000 (`ping`, `capture`, `inspect` + `stage`) **giữ nguyên, không đổi gì**.

---

## 1. Tóm tắt việc cần làm

1. Mở thêm **cổng 5001** trong cùng chương trình `tcp_server.py` (1 luồng riêng). App kết nối vào là Pi đẩy liên tục
   từng khung hình JPEG; app ngắt kết nối thì Pi dừng gửi.
2. **Dùng chung camera an toàn:** khi cổng 5000 nhận `capture` / `inspect`, luồng stream phải **nhả camera**, để lệnh
   kiểm tra chạy y như bây giờ, xong thì stream chạy lại.
3. Trong lúc kiểm tra (camera bận), cổng 5001 gửi **tin trạng thái** thay cho khung hình, để app biết Pi đang bận chứ
   không phải bị treo.

---

## 2. Giao thức cổng 5001

### Khung gói tin: giống hệt cổng 5000

```
[4 byte độ dài JSON, big-endian] [JSON UTF-8] [image_size byte JPEG nếu JSON có "image_size"]
```

Dùng lại được luôn hàm `send_packet(conn, message, image)` đang có trong `tcp_server.py`.

### Pi → PC (Pi tự gửi liên tục, PC không cần gửi lệnh gì)

| Gói | Khi nào | Ví dụ JSON |
|---|---|---|
| **Khung hình** | Camera rảnh, đang stream | `{"type":"frame","seq":1532,"w":960,"h":540,"t":1733300000.123,"image_size":N}` + N byte JPEG |
| **Trạng thái bận** | Đang chạy `capture` / `inspect`, khoảng 0,5 s gửi 1 lần | `{"type":"status","state":"busy","stage":"visual"}` (`stage`: `"visual"` / `"function"` / `"capture"`) |
| **Lỗi camera** | Mở / đọc camera lỗi; Pi tự thử lại mỗi 2 s | `{"type":"status","state":"error","message":"Cannot open camera stream /dev/video0"}` |

- `seq`: số thứ tự khung, tăng dần (để app biết có bị mất khung không).
- `t`: thời điểm chụp (`time.time()`), để app đo độ trễ.
- **Chỉ 1 PC kết nối** tại một thời điểm. PC mới kết nối thì đóng kết nối cũ.
- PC đóng kết nối là dừng stream và nhả camera (không giữ camera khi không ai xem).

### Thông số khung hình đề xuất

| Thông số | Giá trị | Ghi chú |
|---|---|---|
| Tốc độ | **30 khung/s** | Cho mượt. Xem lưu ý về phơi sáng ngay bên dưới |
| Độ phân giải gửi đi | **960×540** (hoặc 640×360 nếu Pi nặng) | Đọc camera ở độ phân giải thấp nhất mà vẫn đạt 30 khung/s, rồi thu nhỏ |
| Chất lượng JPEG | **70** | Khoảng 40–60 KB / khung, khoảng 1,5 MB/s. Dùng **dây LAN** cho chắc, Wi-Fi có thể không kịp |
| Hướng ảnh | **Xoay giống ảnh kiểm tra** (`rotate_capture(frame, self.rotation)`) | Để video và ảnh kết quả cùng chiều |
| Thông số camera | **Thông số riêng cho stream** (xem lưu ý) | Không dùng thông số riêng của LED khi stream |

> **Lưu ý: 30 khung/s và phơi sáng.** Theo số đo trong `open_stream` (`camera.py`), với phơi sáng tay
> `exposure_time_absolute = 70000` của profile, camera chỉ đạt **~14 khung/s ở 1280×720** (~12 khung/s ở 1920×1080).
> Thời gian phơi sáng dài thì camera không thể chụp nhanh hơn, nên muốn 30 khung/s thì lúc **stream** phải:
> - **giảm phơi sáng** (thử khoảng một nửa hoặc ít hơn) và **tăng `gain`** để bù độ sáng, và/hoặc
> - đọc camera ở **độ phân giải thấp hơn** (vd 640×480 hoặc 800×600, nếu camera hỗ trợ MJPEG 30 khung/s ở mức đó;
>   xem bằng `v4l2-ctl -d /dev/video0 --list-formats-ext`).
>
> Video chỉ để người xem, nên hình hơi nhiễu cũng được. Nhưng **trước mỗi lần kiểm tra** phải **đặt lại thông số
> profile** và bỏ ảnh làm nóng (hàm `capture_jpeg` đã tự làm việc này). Nhờ đó kết quả kiểm tra không bị ảnh hưởng.
> Thử xong, ghi lại số khung/s **đo thật** (thông số nào, độ phân giải nào) gửi lại cho bên app.

Pi gửi không kịp (mạng chậm) thì **bỏ khung cũ, chỉ gửi khung mới nhất**. Không xếp hàng, để tránh độ trễ dồn lên.

---

## 3. Dùng chung camera (quan trọng nhất)

Camera USB `/dev/video0` **chỉ một chỗ mở được tại một thời điểm**. Hiện tại:
- `capture` / `inspect stage=visual` chụp bằng **fswebcam** 1920×1080.
- `inspect stage=function` quay bằng **OpenCV** (`open_stream` + `iter_frames`).

Cả hai đều cần camera **rảnh**, nên luồng stream phải nhường. Đề xuất:

```python
camera_lock = threading.Lock()     # ai giữ khóa thì được dùng camera
stream_pause = threading.Event()   # cổng 5000 bật lên khi cần camera

# Luồng stream (cổng 5001), vòng lặp:
#   - chưa có PC kết nối, hoặc stream_pause đang bật  -> nhả camera (cap.release()), gửi status busy mỗi 0,5 s
#   - có PC và không bị pause -> giữ camera_lock, mở open_stream(...) nếu chưa mở, đọc khung, xoay, thu nhỏ, gửi
#
# Cổng 5000, trước khi xử lý capture / inspect:
#   stream_pause.set()
#   with camera_lock:                # chờ luồng stream nhả camera xong
#       ... chạy capture / inspect / function_test y như hiện tại ...
#   stream_pause.clear()             # stream tự mở lại camera
```

Những điểm cần để ý:
- **Không đổi cách kiểm tra:** ảnh dùng để kết luận vẫn chụp bằng fswebcam / OpenCV như hiện tại. **Không lấy khung
  stream để kiểm tra**, vì ngưỡng đã chỉnh theo ảnh chụp thật.
- Sau khi stream mở lại camera: **bỏ vài khung đầu** (`iter_frames` đã có `warm_up`), và **đặt lại thông số profile**
  (bước `function` có hạ phơi sáng cho LED).
- **Đo lại thời gian** `visual` và `function` khi bật stream: nhả và mở lại camera có thể thêm khoảng 0,5–1 s. App chờ
  `inspect` tối đa **20 s**, `capture` tối đa **10 s**, nên vẫn phải nằm trong giới hạn này.
- Ở bước `function`, OpenCV đang quay liên tục rồi. **Nếu dễ làm**, có thể gửi luôn các khung đó lên cổng 5001
  (thu nhỏ, theo đúng tốc độ bước `function` đang quay; **không** đổi thông số camera của bước này để đạt 30 khung/s),
  để người vận hành **xem LED đếm 0→9 trực tiếp**. Đây là phần **không bắt buộc**:
  không làm thì cổng 5001 chỉ gửi `status busy`.

---

## 4. Cách thử (bên Pi tự thử được, không cần app master)

Viết một script nhỏ trên PC: kết nối `<IP Pi>:5001`, đọc gói theo khung ở mục 2, giải mã JPEG, hiện bằng
`cv2.imshow`, in ra `seq` và độ trễ (`time.time() - t`). Kiểm tra lần lượt:

| # | Thử | Đạt khi |
|---|---|---|
| 1 | Kết nối 5001 | Hình chạy ~30 khung/s (đếm `seq` trong 10 s), độ trễ dưới 0,5 s, đúng chiều xoay như ảnh kiểm tra |
| 2 | Vừa xem 5001, vừa gửi `inspect stage=visual` ở cổng 5000 | 5001 chuyển sang `busy`; kết quả ra đúng như trước; xong thì hình chạy lại |
| 3 | Gửi `stage=function` | Như #2; thời gian vẫn dưới 15 s |
| 4 | Ngắt kết nối 5001 rồi gửi `capture` | Chụp được bình thường (stream đã nhả camera) |
| 5 | Rút camera USB khi đang stream | 5001 gửi `status error`; cắm lại thì tự stream tiếp; server không bị thoát |
| 6 | Chạy 30 phút liên tục | Không rò bộ nhớ, Pi không quá nóng, không bị treo |

---

## 5. Phía app master sẽ làm gì (để bên Pi biết)

- Kết nối Pi xong (cổng 5000) thì app tự mở thêm cổng 5001 và hiện video trong khung "PCB hiện tại".
- Pi trả kết quả `inspect` thì app hiện **ảnh kết quả** (ảnh có khoanh vùng) vài giây, rồi quay lại video trực tiếp.
- Nhận `busy` thì hiện dòng "Pi đang kiểm tra …" trên khung hình cuối cùng.
- Cổng 5001 lỗi hoặc không có thì app vẫn chạy bình thường với cổng 5000 (chỉ không có video).

Bên Pi làm xong thì báo lại: **cổng, độ phân giải, tốc độ khung thực tế**, và **thời gian `visual` / `function` đo
lại khi có stream**, để app chỉnh cho khớp.
