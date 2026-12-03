# Checklist kiểm tra trên máy thật (app master + PLC + Pi + robot)


## Context
Code của app master (PLC v10 + Pi 2 lần kiểm tra + robot) mới chỉ được thử với PLC giả và Pi giả.
Muốn chắc chắn chạy được thì phải đo và xác nhận các dữ kiện dưới đây trên phần cứng thật.
Đây là checklist để cả nhóm cùng thử. Không sửa code ở bước này; dữ kiện nào sai thì mới sửa sau.

## A. Kết nối (làm trước tiên)
| # | Dữ kiện | Cách kiểm | Đạt khi |
|---|---|---|---|
| A1 | Cổng COM của cáp RS422 PLC (khác cổng robot) | Device Manager | App Connect PLC → pill ONLINE |
| A2 | GX Works2 / `thu_bo_phan.py` đã đóng | — | Không báo "PLC không trả lời" |
| A3 | IP:port của Pi (app mặc định `192.168.1.100:5000`, `UI/comm/pi_link.py`) | Hỏi người làm Pi | Pi ONLINE ở tab Cài đặt |
| A4 | Cổng COM robot STM32 | Như trước | Robot ONLINE, HOME được |
| A5 | Nhịp M14: để app chạy 1 phút | Xem D0 / D1 trên app | Không ra lỗi D1 = 3 (mất nhịp) |

## B. Đọc trạng thái PLC (app khớp với tủ)
- B1: nhấn và nhả E-Stop → khung E-STOP trong app đổi ngay. Đèn tháp trong app khớp đèn thật.
- B2: nhấn START / STOP / RESET trên tủ → 3 ô "Nút trên tủ điện" sáng đúng nút.
- B3: lấy tay che CB1, rồi CB2 → bit X tương ứng đổi.
- B4: giữ RESET trên tủ 3 s khi đang Dừng → "gốc cấp phôi" (M37) được xác nhận. Không có bước này thì không START được.

## C. MANUAL: từng bộ phận (PLC phải ở Dừng)
- C1: giữ nút Băng tải → băng chạy, thả ra → dừng (M22).
- C2: Xi lanh chặn RA / THẢ (M23).
- C3: XL2 HẠ / NÂNG (M24). **Đo thời gian hành trình thật**: T4–T7 trong ladder đang để tạm 1 s (ghi "THỬ"). Xi lanh chậm hơn 1 s thì PLC báo xong sớm → phải nhờ người làm PLC chỉnh.
- C4: Cấp 1 PCB (M25) → đĩa quay đúng 1 vòng, PCB rơi đúng chỗ (D2 = tần số xung).
- C5: XL2 đang hạ thì băng tải bị khóa (an toàn).

## D. Pi thật (MANUAL, đặt 1 PCB dưới camera)
- D1: Kiểm tra PCB (`stage: visual`) → PASS / FAIL1. Đo thời gian, mong đợi 2,5–5,6 s.
- D2: Test chức năng (`stage: function`) sau D1 → XL2 hạ → PASS / FAIL2. Mong đợi ≤ 15 s (app chờ tối đa 20 s).
- D3: Kim của XL2 có tiếp xúc đúng pad không, đèn LED trên PCB có sáng không.
- D4: thử 1 PCB cố tình lỗi ngoại quan và 1 PCB lỗi chức năng → Pi trả đúng mã.
- D5: Trường hợp Pi "không chắc chắn" (che bớt camera) → app báo lỗi, không treo.
- D6: Lịch sử → 1 PCB = 1 dòng, có ảnh.

## E. AUTO: 1 PCB, chưa nối robot
- E1: START → PLC vào Tự động. Cấp PCB → băng → PCB dừng đúng tại CB1 (T9: băng chạy thêm 2 s sau B1 → **xem PCB có nằm đúng dưới camera không**).
- E2: Ngoại quan → XL2 hạ → chức năng → XL2 nâng → thả chặn → băng tới CB2.
- E3: Người nhấc PCB ở CB2 → app gửi M21 → PLC cho cấp PCB tiếp.
- E4: Bấm STOP app → dừng sau PCB hiện tại.
- E5: Pi lỗi giữa chừng → băng đứng chờ, **Kiểm tra lại** chạy được.
- E6: Băng tải không quá 20 s (T8) cho mỗi đoạn CB1 và CB2. Đo thời gian thật.

## F. AUTO có robot
- F1: PCB tới CB2 → robot gắp đúng vị trí CB2 (điểm teach) và thả đúng khay theo kết quả.
- F2: Robot vừa nhấc PCB khỏi CB2 → CB2 tắt → PLC cấp PCB kế (gối đầu), robot không va băng tải.
- F3: Chạy liên tục 5–10 PCB → ghi thời gian chu kỳ. Đếm khay (stacking) cộng đúng.
- F4: Thời gian robot gắp thật ≤ 90 s, robot xong PCB trước ≤ 180 s (giới hạn trong app).

## G. An toàn / lỗi
- G1: E-Stop giữa AUTO → băng, xi lanh dừng, robot E-STOP. Nhả ra, bấm RESET → hết lỗi, START lại được.
- G2: Nút STOP trên tủ giữa AUTO → app dừng chuỗi êm.
- G3: Rút cáp PLC giữa AUTO → app báo mất kết nối. PLC mất nhịp 5 s → tự dừng.
- G4: Tắt Pi giữa AUTO → băng chờ, chọn kết quả tay được.
- G5: Đóng app khi đang Dừng → PLC tắt M10 / M19 / M22–M24.

## Dữ kiện cần ghi lại để gửi người viết app (nếu có lỗi)
- Ảnh chụp Log của app, mã D0 / D1 hiển thị.
- Thời gian thực đo được: hành trình xi lanh, băng tải CB1 / CB2, Pi visual / function, robot gắp.
- Bước nào (theo thẻ "Tiến trình chu kỳ") thì đứng lại.

## Verification
Tất cả mục A→G đạt = hệ thống chạy được. Nếu lỗi do thời gian (T4–T8, T9) → người làm PLC chỉnh ladder; nếu lỗi do app (timeout, bước sai) → gửi Log cho mình sửa.
