# Hướng dẫn nối PLC và chạy tool thử

Tool `plc_tool.py` cho phép kiểm tra chương trình ladder trên PLC **Mitsubishi FX0N** từ máy tính, trước khi ghép vào
phần mềm chính của hệ thống:

- xem **đèn ngõ vào X**, **ngõ ra Y** và các **bit trạng thái** PLC báo cho máy tính;
- bấm thử **các lệnh** mà máy tính sẽ gửi cho PLC (chạy băng tải, cấp PCB, hạ xi lanh, START / STOP / RESET).

Máy tính đọc / ghi trực tiếp bit X, Y, M qua **cổng lập trình** của PLC. **Không cần viết thêm code giao tiếp** trong
ladder.

## 1. Chuẩn bị

- Máy tính Windows.
- Cáp lập trình **USB ↔ RS422 cho dòng FX** (loại USB-SC09-FX hoặc tương đương). Đầu cắm vào PLC là cổng tròn 8 chân
  (MD8) trên thân FX0N.
- Cả thư mục `PLC` gồm: `plc_tool.py`, `fx_link.py`, `chay_tool.bat`, file hướng dẫn này.

## 2. Nối phần cứng

1. Cắm cáp vào cổng lập trình của PLC và cổng USB của máy tính. Cấp nguồn cho PLC.
2. Cài driver của cáp nếu Windows chưa nhận (thường là driver Prolific hoặc FTDI, đi kèm cáp).
3. Mở **Device Manager → Ports (COM & LPT)**, ghi lại số cổng của cáp, ví dụ `COM5`.
4. **Đóng GX Developer / GX Works** (hoặc tắt chế độ Monitor). Hai chương trình không dùng chung một cổng COM được.
5. Để PLC ở **RUN** thì ladder mới chạy và đèn Y mới đổi khi bấm lệnh. Ở STOP vẫn đọc được đèn X.

Thông số truyền đã cố định trong tool: **9600 baud, 7 bit dữ liệu, parity chẵn, 1 stop bit**. Đây là mặc định của
cổng lập trình FX0N, không cần chỉnh gì trên PLC.

## 3. Cài và chạy tool

1. Cài **Python 3.11** tại https://www.python.org/downloads/. Ở màn hình cài đặt, tick **"Add python.exe to PATH"**.
2. Bấm đúp **`chay_tool.bat`**.
   - Lần đầu tool tự cài thư viện `customtkinter` và `pyserial` (cần Internet, mất khoảng 1 phút).
   - Những lần sau chỉ cần bấm đúp là mở.

Nếu muốn chạy bằng tay: mở cửa sổ lệnh trong thư mục `PLC`, gõ `py -m pip install customtkinter pyserial` rồi
`py plc_tool.py`.

## 4. Dùng tool

### 4.1. Kết nối

Chọn cổng COM ở góc trên (bấm **Làm mới** nếu vừa cắm cáp), rồi bấm **Kết nối**. Dòng trạng thái hiện
**"● Đã kết nối COMx"** và Log báo *"PLC trả lời ACK"* là thông.

### 4.2. Điền địa chỉ

Địa chỉ của từng tín hiệu **do người viết ladder tự chọn**:

1. Bấm **Sửa địa chỉ**. Mỗi dòng hiện một ô trống.
2. Điền địa chỉ đã dùng trong ladder. Tín hiệu nào chưa dùng thì để trống.

   | Nhóm | Loại địa chỉ | Ví dụ |
   |---|---|---|
   | Ngõ vào (cảm biến, nút trên tủ) | `X` | `X1`, `X10` |
   | Ngõ ra (động cơ, van, đèn, còi) | `Y` | `Y0`, `Y7` |
   | Lệnh PC → PLC | `M` | `M100` |
   | Trạng thái PLC → PC | `M` | `M200` |

   X và Y đánh số **bát phân**: sau `X7` là `X10`, không có `X8`, `X9`.
3. Bấm **Lưu địa chỉ**. Tool tự kiểm tra sai loại và trùng địa chỉ rồi ghi ra file **`plc_io.json`** cùng thư mục.
4. **Gửi lại file `plc_io.json`** cho nhóm phần mềm để ghép vào phần mềm chính.

### 4.3. Ý nghĩa đèn và nút

| Hiển thị | Ý nghĩa |
|---|---|
| Đèn xám nhạt, địa chỉ "—" | chưa điền địa chỉ |
| Đèn xám | bit đang OFF |
| Đèn xanh lá / cam / xanh dương | bit đang ON (ngõ vào, trạng thái / ngõ ra / lệnh) |
| Đèn **đỏ** ở dòng E-Stop | ngõ vào E-Stop mất tín hiệu = đang nhấn E-Stop (tiếp điểm thường đóng) |
| Nút **BẬT / TẮT** | lệnh kiểu giữ: bấm BẬT thì bit giữ ON tới khi bấm TẮT |
| Nút **NHẤN** | lệnh kiểu xung: bit ON khoảng 0,3 s rồi tự OFF. Ladder cần bắt **cạnh lên** (LDP / PLS) |

Tool đọc lại đèn khoảng 3 lần mỗi giây.

**Lưu ý cho ladder:** máy tính ra lệnh bằng cách ghi vào bit M lệnh. Không dùng lệnh `OUT` (hay `SET` / `RST`) lên
chính các bit M lệnh đó trong ladder, nếu không ladder sẽ ghi đè lên lệnh của máy tính ở mỗi vòng quét. Ladder chỉ
**đọc** các bit lệnh, và **ghi** các bit trạng thái.

### 4.4. Thứ tự thử gợi ý

1. **Ngõ vào:** kích từng cảm biến và nút bằng tay, đèn X tương ứng phải sáng. E-Stop bình thường phải sáng.
2. **Ngõ ra:** bấm từng lệnh, kiểm tra đèn Y và thiết bị thật (băng tải chạy, van đóng mở, động cơ bước quay).
3. **Trạng thái:** kiểm tra bit trạng thái đổi đúng lúc, ví dụ "Xi lanh 1 đã hạ" bật sau khi hạ xi lanh 1 và hết thời
   gian hành trình.

## 5. Lỗi thường gặp

| Hiện tượng | Cách xử lý |
|---|---|
| "Chưa cài Python" khi bấm `chay_tool.bat` | cài Python 3.11, nhớ tick "Add python.exe to PATH", rồi chạy lại |
| Không thấy cổng COM nào | cắm lại cáp, cài driver cáp, bấm **Làm mới** |
| "Không mở được COMx" | cổng đang bị chương trình khác dùng (GX Developer, tool khác): đóng chương trình đó |
| "PLC không trả lời" | kiểm tra cáp đã cắm chặt, PLC đã cấp nguồn, chọn đúng cổng COM |
| "PLC trả NAK" | địa chỉ không tồn tại trên FX0N (ví dụ số M quá lớn): sửa lại địa chỉ |
| Bấm lệnh không thấy đèn Y đổi | PLC đang STOP, hoặc ladder chưa xử lý bit lệnh đó, hoặc ladder đang `OUT` lên bit lệnh (xem lưu ý ở mục 4.3) |
| "Mất liên lạc với PLC" | cáp lỏng hoặc PLC mất nguồn: kiểm tra rồi bấm **Kết nối** lại |
