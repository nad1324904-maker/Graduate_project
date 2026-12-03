# Kiểm tra PCB — cập nhật 09/10/2026

## Sửa hai ảnh mới IC1/IC2 — kết quả hiện tại

Nhãn do người dùng xác nhận độc lập: IC1 chỉ U1 ngược; IC2 chỉ U2 ngược; LED đúng trong cả hai ảnh.

| Ảnh | Điểm căn trực tiếp trước sửa | Điểm sau căn dự phòng | U1 | U2 | LED DS1 |
| --- | ---: | ---: | --- | --- | --- |
| IC1.jpg | 0.302, không đạt | 0.501 | Ngược | Đúng | Đúng |
| IC2.jpg | 0.283, không đạt | 0.524 | Đúng | Ngược | Đúng |

Hai ảnh mới khớp 6/6 nhãn chiều do người dùng xác nhận. **14/14 kiểm thử trên sáu ảnh thật đạt**, cú pháp bảy file Python đạt. Presence nhận đủ 16 linh kiện ở cả IC1/IC2, không có cờ nghi ngờ; ảnh thieu_tro vẫn báo thiếu R3/R4/R5. Các kết quả bốn ảnh cũ trong phần lịch sử bên dưới được giữ nguyên.

### Nguyên nhân và sửa đổi lần này

- Căn trực tiếp với board.jpg không đạt, khiến ROI lệch rõ. Bộ kiểm tra trả chưa xác định, nhưng câu tổng kết “không phát hiện linh kiện ngược chiều” gây hiểu nhầm là đạt.
- Khi căn trực tiếp thất bại và golden đã căn đạt, SIFT/RANSAC căn ảnh mới với board_ok.jpg rồi ghép homography golden → ref. Loại vùng IC/LED và mép lân cận khỏi đặc trưng phía golden. Cần ít nhất 20 inlier, tỷ lệ inlier ≥ 0.4, điểm trải rộng theo cả hai chiều; chặng ảnh mới → golden và ảnh ghép cuối đều phải đạt. Không hạ ngưỡng phân loại chiều để ép ảnh mới qua kiểm tra.
- Một số chân dưới U1 trong IC2 tối, khiến chuỗi chân bị đứt. Giữ cách tìm thân cũ làm bước đầu; khi thất bại mới cho phép khoảng trống hai bước chân và đối chiếu hai hàng để loại đốm sáng ngoài lưới. Vẫn yêu cầu đủ chân, kích thước thân hợp lý và gần ROI.
- Tổng kết chỉ báo đạt khi mọi linh kiện được kiểm tra đều xác định đúng chiều. Có unsure thì báo chưa kết luận. Căn không đạt thì ảnh xuất có cảnh báo, không vẽ ROI sai hoặc debug từ vùng cắt không hợp lệ.

File sửa trong lần này: `align.py`, `check_orientation.py`, `check_presence.py`, `tests/test_orientation.py`, `KIEM_THU.md`. Presence thêm --golden dùng cùng đường căn dự phòng, dừng trước phân loại khi căn không đạt; giữ thuật toán non-board và ngưỡng thiếu/có.

Không sửa truth.json/config.json hoặc ảnh đầu vào. SHA-256 của hai JSON và bốn ảnh cũ khớp giá trị trước sửa. Hai file ket_qua_IC1/IC2 là ảnh kết quả được sinh lại; ảnh chụp gốc giữ nguyên.

### Lệnh chạy mới trong PowerShell tại project

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B check_orientation.py ffi\board.jpg ffi\IC1.jpg --golden ffi\board_ok.jpg --out ffi\ket_qua_IC1.png
.\.venv\Scripts\python.exe -B check_orientation.py ffi\board.jpg ffi\IC2.jpg --golden ffi\board_ok.jpg --out ffi\ket_qua_IC2.png
.\.venv\Scripts\python.exe -B check_presence.py ffi\board.jpg ffi\IC1.jpg --golden ffi\board_ok.jpg --out ffi\verification\new_cases\IC1_presence.png
.\.venv\Scripts\python.exe -B check_presence.py ffi\board.jpg ffi\IC2.jpg --golden ffi\board_ok.jpg --out ffi\verification\new_cases\IC2_presence.png
```

JSON và ảnh debug nằm cạnh ảnh kết quả theo --out. `ffi/verification/new_cases` chứa ảnh kiểm chứng hai ảnh mới và thử nghiệm căn chỉnh.

### Giới hạn hiện tại

- Hai ảnh mới cần --golden board_ok.jpg để căn đạt; đường căn trực tiếp với board.jpg vẫn không đạt. Golden cũng phải căn được với ref. Mờ, phản sáng, góc rất khác hoặc thiếu nhiều mốc có thể khiến căn thất bại.
- Linh kiện cao như LED vẫn có sai số parallax ở mép; ROI không bảo đảm trùng mọi mép vật lý.
- Chưa đánh giá trên bộ ảnh lớn hoặc nhiều loại IC. Mất chữ, khác kiểu chữ hoặc bị che có thể trả chưa xác định. Chiều U2 trên test/thieu_tro vẫn là đối chiếu cấu trúc in với golden, chưa có nhãn độc lập từ người dùng cho hai ảnh cũ đó.
- R3 trên board_ok/test còn cờ nghi ngờ presence gần ngưỡng 0.45 như ghi bên dưới. Chưa kiểm thử GUI khoanh vùng trong lần này.

## Lịch sử kiểm thử trước khi có IC1/IC2

Ảnh ffi/board.jpg đã được người dùng xác nhận đủ linh kiện và đúng chiều. Ảnh ffi/board_ok.jpg hiện tại là ảnh mới sau khi sửa chiều LED, dùng làm golden để so U2. Giữ nguyên hai JSON cấu hình và bốn ảnh đầu vào; SHA-256 khớp trước/sau sửa.

## Nguyên nhân đã kiểm tra

- Điểm khớp toàn board không bảo đảm từng ROI khớp linh kiện. Trên golden mới, các điện trở bên phải lệch khoảng 45–96 pixel khi đo bằng tìm mẫu cục bộ. R6/R7 bị báo thiếu dù có mặt.
- Ứng viên căn chỉnh được chấm trên ảnh warp thu nhỏ, trong khi ảnh kết quả được warp ở kích thước gốc. Hai cách lấy mẫu có thể chọn phép biến đổi khác nhau.
- notch_roi chỉ được khoanh trên board.jpg. Cắt cố định cùng tọa độ từ golden khác ảnh có thể lấy chữ hoặc socket.
- Ngưỡng chân sáng và diện tích chân cố định loại một số chân U1 trên golden. Chấm đen trên golden có tương phản thấp hơn chấm trên board.jpg.
- Mẫu U2 quá dài và cửa sổ tìm chỉ rộng hơn khoảng 6%, không bù đủ độ lệch vị trí chữ giữa các IC. Biên và nền sáng có thể chi phối điểm.

## File thay đổi

- align.py: chấm ứng viên bằng cùng cách warp với ảnh cuối. Khi có components, tìm mốc NCC trên linh kiện không kiểm tra chiều, loại cặp sai bằng RANSAC rồi tinh chỉnh homography. Cần ít nhất 6 mốc trải rộng, phép biến đổi hợp lý và điểm toàn board tăng. IC/LED không làm mốc. CLI --rois và các script kiểm tra truyền ROI vào bước này.
- check_orientation.py: định vị thân ở cả golden và ảnh kiểm tra. Diện tích chân tối thiểu tính theo ROI; thử ngưỡng sáng 120 khi 140 không tìm được thân. U2 có golden được so phần giữa thân ở 0°/180°, cho phép dịch chuyển và tỷ lệ 0.9/1.0/1.1. Highpass kiểm tra thêm cấu trúc sau khi loại nền sáng; cả hai phép so phải cùng ủng hộ một hướng. Không có golden vẫn dùng khe khoanh tay trên ref. IC ngang giữ chấm đen; khi dấu trên golden không rõ, dùng hướng từ dấu rõ trên ref đã xác nhận đúng. Không cắt notch cố định từ một golden khác ảnh khi không định vị được thân.
- check_presence.py: truyền toàn bộ ROI để tinh chỉnh căn chỉnh; giữ thuật toán non-board và các ngưỡng phân loại. Ảnh/JSON lưu cạnh nhau theo --out; chặn đường dẫn trùng đầu vào.
- tests/test_orientation.py: mở rộng lên 11 kiểm thử không GUI, dùng bốn ảnh thật.
- KIEM_THU.md: báo cáo phiên bản hiện tại.

Ngưỡng mẫu thân: NCC ≥ 0.7, chênh lệch hai hướng ≥ 0.2; highpass ≥ 0.55, chênh lệch ≥ 0.15. Không đủ bằng chứng thì trả unsure. Các ngưỡng chưa được đánh giá trên bộ dữ liệu lớn.

## Lệnh chạy trong PowerShell tại thư mục project

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v

.\.venv\Scripts\python.exe -B check_orientation.py ffi\board.jpg ffi\test.jpg --golden ffi\board_ok.jpg --out ffi\verification\final\test_orientation.png
.\.venv\Scripts\python.exe -B check_orientation.py ffi\board.jpg ffi\thieu_tro.png --golden ffi\board_ok.jpg --out ffi\verification\final\thieu_tro_orientation.png
.\.venv\Scripts\python.exe -B check_orientation.py ffi\board.jpg ffi\board_ok.jpg --golden ffi\board_ok.jpg --out ffi\verification\final\board_ok_orientation.png

.\.venv\Scripts\python.exe -B check_presence.py ffi\board.jpg ffi\board_ok.jpg --out ffi\verification\final\board_ok_presence.png
.\.venv\Scripts\python.exe -B check_presence.py ffi\board.jpg ffi\test.jpg --out ffi\verification\final\test_presence.png
.\.venv\Scripts\python.exe -B check_presence.py ffi\board.jpg ffi\thieu_tro.png --out ffi\verification\final\thieu_tro_presence.png
```

## Kết quả

| Ảnh | Điểm căn chỉnh | U1 | U2 | DS1 | Linh kiện thiếu |
| --- | ---: | --- | --- | --- | --- |
| board.jpg | gần 1.0 | Đúng | Đúng theo khe | Đúng | Không |
| board_ok.jpg | 0.571 | Đúng | Đúng | Đúng | Không |
| test.jpg | 0.496 | Ngược | Ngược so với golden | Ngược | Không |
| thieu_tro.png | 0.633 | Ngược | Ngược so với golden | Ngược | R3, R4, R5 |

11/11 kiểm thử đạt. Kiểm tra cú pháp 7 file bằng ast.parse đạt. Các lệnh CLI chạy không GUI.

U2 trên test.jpg có điểm 0°/180° = 0.321/0.894; highpass khoảng 0.29/0.86. Trên thieu_tro.png: 0.324/0.722; highpass khoảng 0.32/0.64. Cấu trúc in trên thân khớp mạnh hơn khi xoay golden 180°.

Trên golden, R6/R7 không còn báo thiếu; tỷ lệ lần lượt khoảng 1.11 và 1.03. R3 vẫn có cờ nghi ngờ vì tỷ lệ khoảng 0.446, sát ngưỡng cảnh báo 0.45. R3 trên test.jpg cũng có cờ nghi ngờ; cả hai được phân loại có mặt. Chưa đổi ngưỡng để bỏ cảnh báo này.

Ảnh, JSON và ảnh so mẫu cuối cùng nằm trong ffi/verification/final. Các thư mục khác trong verification chứa thử nghiệm trước đó.

## Giới hạn

- Chưa có kiểm chứng độc lập bằng đo điện hoặc bộ nhãn chiều lớn do người dùng cung cấp. Kết quả U2 dựa trên đối chiếu cấu trúc in với golden đúng chiều; không thể công bố độ chính xác chung từ bốn ảnh.
- IC khác kiểu dấu in, mờ, phản sáng, mất chữ hoặc bị che có thể trả unsure.
- Căn chỉnh vẫn có sai số cục bộ/parallax. Mốc sai, nhiều linh kiện cùng thiếu hoặc bố trí thay đổi lớn có thể khiến tinh chỉnh không được chấp nhận.
- R3 còn cảnh báo nghi ngờ về presence như đã nêu; chưa hiệu chỉnh thuật toán màu để loại cảnh báo.
- Chưa kiểm thử GUI khoanh vùng hoặc nhiều điều kiện chụp ngoài bốn ảnh thật này. Không dùng ảnh PCB giả lập thay ảnh thật.
