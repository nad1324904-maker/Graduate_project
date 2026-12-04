# Hướng dẫn: ảnh kết quả bước `function` = ảnh dải LED

**Mục tiêu:** mỗi PCB đi qua bước kiểm tra chức năng thì app lưu được **1 ảnh cho thấy LED đã đếm những số nào**.
Ảnh này ghép các ảnh cắt vùng LED của từng số đọc được (từ 0 đến 9) thành 1 tấm, để người vận hành xem lại trong tab
Lịch sử.

Hiện tại bước `function` chỉ gửi về **1 khung hình cuối** (`last_frame`). Khung đó chỉ thấy được 1 số, không biết LED có
đếm đủ hay không.

**Không làm stream video**, cổng 5000 và giao thức **giữ nguyên**. Thay đổi duy nhất là **nội dung ảnh JPEG** gửi kèm
phản hồi `inspect` `stage=function`.

**Yêu cầu quan trọng nhất:** việc ghép ảnh **không được làm thay đổi kết quả đọc LED và không làm chậm đáng kể** bước
`function`.

---

## 0. Trước khi code: bên Pi gửi lại đề xuất ngắn

Bên Pi hiểu rõ thuật toán nhất, nên nhờ gửi lại trước khi làm:

1. **Cách làm:** lấy ảnh cắt của từng số từ đâu (vd giữ lại `digit_patch` lúc `tracker` ghi nhận 1 số mới), ghép thế nào.
2. **Ảnh hưởng tới xử lý ảnh**, trả lời **có / không** và cách xử lý cho từng mục:

| # | Mục | Câu hỏi |
|---|---|---|
| B1 | **Kết quả đọc LED** | Giữ lại ảnh cắt có làm đổi cách đọc số, ngưỡng, hay thứ tự xử lý khung không? (Mong muốn: **chỉ lưu thêm**, không đổi gì trong phần quyết định PASS / FAIL2.) |
| B2 | **Tốc độ khung** | Mỗi số chỉ hiện khoảng 0,68 s. Việc giữ ảnh, ghép ảnh có làm rơi khung trong lúc đang đọc LED không? (Gợi ý: chỉ **ghép sau khi đọc xong**, trong lúc đọc chỉ giữ ảnh cắt.) |
| B3 | **Thời gian** | Bước `function` tăng thêm bao nhiêu? Hiện tối đa khoảng 15 s; app chờ tối đa **20 s**. |
| B4 | **Bộ nhớ** | Giữ ảnh cắt cho cả lần đếm (vd tới 2 vòng nếu LED đếm lâu) có tốn nhiều RAM không? |
| B5 | **Kiểm chứng** | Chạy lại `test_function_test`, `test_tcp_response` và vài PCB thật (LED đạt, LED sai hình, LED tắt): **kết quả PASS / FAIL2 có giống hệt trước không**? |

Bên app xem đề xuất, hai bên chốt rồi mới code.

---

## 1. App cần nhận gì

| Mục | Yêu cầu |
|---|---|
| Gửi ở đâu | Phản hồi `inspect` `stage=function`, **như hiện tại**: JSON có `"image_size": N` rồi N byte JPEG. Không thêm lệnh mới. |
| Số ảnh | **1 ảnh JPEG** (giao thức chỉ gửi kèm được 1 ảnh mỗi phản hồi). |
| Bố cục | **Đề xuất 2 hàng × 5 ô** (ảnh gần vuông, dễ xem trong khung "PCB hiện tại" của app, khung này gần 16:9). 1 hàng 10 ô cũng được, nhưng sẽ rất dẹt, nhìn nhỏ. |
| Thứ tự ô | Theo **thứ tự LED đã đếm** (vì PASS cho phép bắt đầu từ số bất kỳ, vd 4 5 6 7 8 9 0 1 2 3). |
| Chữ trên mỗi ô | **Số Pi đọc được** (vd `4`) và **thời điểm** (vd `1.36 s`), viết ngay trên ô hoặc dưới ô. |
| Kích thước | Mỗi ô cao khoảng 120–200 px; cả ảnh **dưới 500 KB** (chất lượng JPEG khoảng 85, giống hiện tại). |
| Khi `FAIL2` | Vẫn gửi ảnh: các ô đã đọc được tới lúc lỗi, **ô gây lỗi đóng khung đỏ** (vd "giống số 8 nhưng thiếu thanh f"), để người xem biết lỗi ở đâu. |
| LED tắt / không đọc được số nào | Gửi ảnh vùng LED (vd `last_patch` hoặc ảnh rộng đang dùng để kết luận LED tắt) kèm dòng chữ lý do. |
| Lưu trên Pi | Lưu thêm `led_strip.png` (hoặc tên khác) vào thư mục `run_id` như các ảnh khác, để tra lại. |

Ảnh ngoại quan (`stage=visual`) **giữ nguyên**, không đổi.

---

## 2. Phía app (đã sẵn sàng, không cần chờ)

- App đã lưu **đủ 2 ảnh cho mỗi PCB**: ảnh ngoại quan (`0001.jpg`) và ảnh chức năng (`0001_chucnang.jpg`). Pi gửi ảnh gì
  thì app lưu nguyên ảnh đó. Pi đổi sang ảnh dải LED thì app **tự lưu đúng**, không cần sửa gì thêm.
- Tab Lịch sử: bấm **Xem ảnh** mở đủ cả 2 ảnh.
- Trường JSON thêm vào (vd `"led_sequence": [4,5,6,7,8,9,0,1,2,3]`) app vẫn nhận bình thường và ghi vào cột Ghi chú.

---

## 3. Cách thử

| # | Thử | Đạt khi |
|---|---|---|
| 1 | PCB LED đếm tốt, chạy `visual` rồi `function` | `PASS`; ảnh có đủ 10 ô, đúng thứ tự đếm, chữ số trên ô khớp với LED |
| 2 | PCB LED hiển thị sai hình | `FAIL2` như trước; ô gây lỗi đóng khung đỏ |
| 3 | PCB LED tắt | `FAIL2` như trước; có ảnh vùng LED kèm lý do |
| 4 | So thời gian `function` trước và sau khi sửa | Chênh lệch không đáng kể, vẫn dưới 15 s |
| 5 | Chạy lại bộ test hiện có | Kết quả giống hệt trước khi sửa |

Làm xong nhờ báo lại: **bố cục ảnh**, **kích thước ảnh trung bình (KB)**, **thời gian `function` trước / sau**, và kết
quả mục 5.
