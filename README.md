# PCB Inspection — hệ thống kiểm tra và phân loại PCB tự động

Đồ án gồm 4 phần, mỗi phần một thư mục:

| Thư mục | Nội dung | Trạng thái |
|---|---|---|
| `STM32/` | Firmware robot SCARA 4 trục (STM32F407): điều khiển vị trí 1 kHz, quỹ đạo hình thang, PID, home, kẹp, bảo vệ | đã chạy |
| `UI/` | **App master trên PC** (Python, customtkinter) — app duy nhất của hệ thống: vận hành dây chuyền, tab **Robot** chứa toàn bộ giao diện điều khiển robot | robot, Raspberry Pi: đã chạy · PLC: mới có giao diện |
| `PLC/` | Chương trình PLC (băng tải, động cơ bước cấp PCB, 2 xi lanh, E-Stop); giao tiếp với PC qua **RS422** (bộ chuyển USB–RS422 → cổng COM). App master điều khiển thật qua `UI/comm/plc_link.py` + `UI/ui/master_plc.py`. Do người làm PLC gửi: ladder `M1M2M3_FX0N_v13.csv` (+ `_COMMENT.csv`), bảng địa chỉ `dia_chi_v13.py`, thư viện giao tiếp `fx0n_pc.py`, app thử băng tải `thu_bo_phan.py` | có (v13) |
| `Raspberry Pi/` | Xử lý ảnh kiểm tra PCB (PASS / FAIL1 linh kiện / FAIL2 chức năng); giao tiếp với PC qua **TCP/IP**. Có tool thử `pi_tcp_test_ui.py` | giao tiếp đã chạy, đã tích hợp vào app master |

Ngoài ra ở thư mục gốc: [flow_chart.drawio](flow_chart.drawio) (lưu đồ toàn hệ thống),
[mo_phong_scara.html](mo_phong_scara.html) (mô phỏng 3D robot, mục 6.4),
[mo_phong_he_thong.html](mo_phong_he_thong.html) (**mô phỏng 3D toàn hệ thống** để trình bày quy trình, mục 6.5).

Phần còn lại của tài liệu này mô tả **robot SCARA** (**J1, J2, J3, Z**): firmware `STM32/` và phần điều khiển robot trong `UI/`.
Hai phần giao tiếp qua **UART dạng văn bản, 115200 baud**, mỗi lệnh một dòng.

---

## 1. Kiến trúc hệ thống

```
┌──────────────────────── PC (Python) ────────────────────────┐
│  UI (customtkinter)                                          │
│   ├─ Tab Robot: JOG · Monitor · Points · Program · Control   │
│   └─ Tab Cài đặt: Connect STM32 · Robot→Settings: cấu hình   │
│  core/: động học thuận, Point/Program store, ProgramExecutor │
│  comm/: UartRobotBackend  ── đổi độ/mm ↔ counts ──┐          │
└───────────────────────────────────────────────────┼──────────┘
                                   UART 115200 (text, mỗi lệnh 1 dòng)
┌──────────────────────── STM32F407 ────────────────┼──────────┐
│  comm.c   : USART3 + DMA (RX vòng, TX hàng đợi)  ◄┘          │
│  control.c: phân tích lệnh, trạng thái, FAULT, HOMING         │
│  Ngắt TIM9 1 kHz, cho mỗi trục:                              │
│    encoder → quỹ đạo hình thang → PID → PWM (BTS7960)        │
│  home_sen.c: cảm biến home   ·   gripper.c: kẹp (PD9)        │
└──────────────────────────────────────────────────────────────┘
```

**Phân chia trách nhiệm:**

- **STM32** làm mọi việc cần thời gian thực: bám quỹ đạo, PID, phanh, phát hiện lỗi, dừng ngay khi chạm cảm biến home.
- **PC** làm phần điều phối:
  - đổi đơn vị độ/mm ↔ counts (**chỉ PC đổi đơn vị**, firmware chỉ làm việc với counts);
  - động học thuận và hiển thị;
  - lưu Point/Program, chạy chương trình theo từng Step (gửi một Step, chờ xong rồi mới gửi Step kế tiếp).

---

## 2. Cấu trúc thư mục

```
PCB INSPECTION/
├── README.md, flow_chart.drawio
├── mo_phong_scara.html             Mô phỏng 3D robot (mở bằng Chrome / Edge, không cần robot) — mục 6.4
├── STM32/                          Firmware robot (Keil MDK-ARM + STM32CubeMX)
│   ├── PROTOCOL.md                 Mô tả giao thức UART PC ↔ STM32
│   ├── Graduate_project.ioc        Cấu hình CubeMX (chân, timer, UART, DMA)
│   ├── MDK-ARM/                    Project Keil (Graduate_project.uvprojx)
│   └── Core/
│       ├── Inc/, Src/
│       │   ├── main.c              Nối phần cứng vào các module, cấu hình cảm biến home, kẹp
│       │   ├── control.c/.h        Vòng điều khiển + bộ phân tích lệnh + trạng thái (giao thức đầy đủ ở control.h)
│       │   ├── trap_profile.c/.h   Quỹ đạo vận tốc hình thang tính online
│       │   ├── pid.c/.h            PID vị trí (D theo tốc độ đo, chống bão hòa tích phân)
│       │   ├── encoder.c/.h        Encoder x4 (timer 16 bit → vị trí 32 bit, tốc độ)
│       │   ├── motor.c/.h          Driver BTS7960 (RPWM/LPWM, phanh)
│       │   ├── home_sen.c/.h       Cảm biến home (lọc nhiễu)
│       │   ├── gripper.c/.h        Kẹp (GPIO output)
│       │   └── comm.c/.h           UART + DMA, tách dòng
│       └── ...                     Mã HAL do CubeMX sinh
├── UI/                             App master trên PC (Python)
│   ├── main.py                     Điểm khởi động (python main.py)
│   ├── comm/                       Giao tiếp robot: uart_protocol.py, uart_backend.py, offline_backend.py · Raspberry Pi: pi_link.py
│   ├── core/                       Logic robot: kinematics, robot_config, point_store, program_store, program_executor, stack_store, history_store
│   ├── ui/
│   │   ├── master_app.py           App master: tab Vận hành / Robot / Lịch sử / Cài đặt
│   │   ├── robot_panel.py          Toàn bộ giao diện robot (nhúng trong tab Robot)
│   │   ├── robot_tab/, visual_tab/, settings_tab/   Các phần của giao diện robot
│   │   └── theme.py, widgets.py, perf.py
│   ├── data/                       robot_config.json, points.json, programs.json, stack_state.json (số khay đã xếp), history/ (lịch sử PCB)
│   └── tools/uart_tool.py          Gửi lệnh tay tới STM32 không cần GUI (dùng khi thử phần cứng)
├── PLC/                            Ladder FX0N v13, dia_chi_v13.py, fx0n_pc.py, fx0n_sim.py, thu_bo_phan.py
└── Raspberry Pi/                   Tool thử pi_tcp_test_ui.py + README (giao thức TCP/IP)
```

---

## 3. Phần cứng

| Thành phần | Mô tả |
|---|---|
| Vi điều khiển | STM32F407VGT6, 168 MHz (HSI + PLL) |
| Động cơ | 4 động cơ DC có hộp số + encoder quadrature, driver **BTS7960** |
| Trục | Motor 1 = **Z** (tịnh tiến) · Motor 2 = **J1** · Motor 3 = **J2** · Motor 4 = **J3** (cổ tay) |
| Tỉ lệ encoder | J1/J2: 436 800 counts/vòng × đai 3:1 = **3640 counts/°** · J3: 76 500 counts/vòng = **212.5 counts/°** · Z: 436 800 counts / 8 mm = **54 600 counts/mm** |
| Cảm biến home | 4 cảm biến, mức tích cực LOW, có pull-up nội |
| Kẹp | 1 chân GPIO output (van khí nén kích mức 0): LOW = đóng, HIGH = mở; không có cảm biến phản hồi |
| Giao tiếp | USART3 (PB10 TX, PB11 RX), 115200 8N1, qua bộ chuyển USB–UART |

### Sơ đồ chân

| Trục | RPWM (chạy thuận) | LPWM (chạy nghịch) | Encoder A/B | Cảm biến home |
|---|---|---|---|---|
| Z  (Motor 1) | PB14 · TIM12_CH1 | PA6 · TIM13_CH1 | PC6/PC7 · TIM8 | PD14 |
| J1 (Motor 2) | PA2 · TIM5_CH3 | PA0 · TIM5_CH1 | PA15/PB3 · TIM2 | PD15 |
| J2 (Motor 3) | PA1 · TIM5_CH2 | PA3 · TIM5_CH4 | PB4/PB5 · TIM3 | PD13 |
| J3 (Motor 4) | PA7 · TIM14_CH1 | PB15 · TIM12_CH2 | PB6/PB7 · TIM4 | PD11 |

- **R_EN/L_EN** của cả 4 driver nối chung vào **PE15**, được đặt mức HIGH ngay khi khởi động.
- **Kẹp:** **PD9**.
- **Timer:**
  - PWM 20 kHz (ARR = 4199) trên TIM5/12/13/14.
  - Vòng điều khiển chạy trên TIM9 ở 1 kHz, được ưu tiên ngắt cao nhất.
  - TIM1 (PA8/PA9) đã cấu hình chế độ encoder nhưng chưa dùng.

---

## 4. Firmware — thuật toán điều khiển

Mỗi 1 ms, ngắt TIM9 chạy lần lượt cho từng trục:

1. **Encoder** ([encoder.c](STM32/Core/Src/encoder.c)):
   - Lấy hiệu 16 bit của counter rồi cộng dồn vào vị trí 32 bit, nên không bị lỗi khi counter tràn.
   - Tính tốc độ hai cách: trung bình trượt 20 ms, và một bản lọc thông thấp (`vfilt`) dùng cho khâu D.
2. **Quỹ đạo hình thang online** ([trap_profile.c](STM32/Core/Src/trap_profile.c)):
   - Tốc độ đặt là `v = min(Vmax, √(2·Amax·quãng còn lại))`, bị giới hạn độ dốc bởi Amax.
   - Đổi đích giữa chừng vẫn mượt; quãng ngắn tự thành profile tam giác.
   - Vị trí đặt dùng kiểu `double` để không bị kẹt gần đích khi giá trị counts lớn.
3. **PID vị trí** ([pid.c](STM32/Core/Src/pid.c)):
   - Sai số = vị trí quỹ đạo − vị trí encoder.
   - Khâu D lấy theo **tốc độ đo được** (không lấy đạo hàm sai số), nên không bị giật khi đổi đích.
   - Tích phân có chống bão hòa (anti-windup). Đầu ra là duty PWM có dấu, trong khoảng ±4199.
4. **Vùng chết:** khi quỹ đạo đã tới đích và sai số nằm trong ±deadband thì nhả PWM (phanh) để động cơ không rung quanh đích.
5. **Động cơ** ([motor.c](STM32/Core/Src/motor.c)): duty > 0 xuất ra RPWM, duty < 0 xuất ra LPWM, duty = 0 thì phanh (cả hai kênh bằng 0).

### Bảo vệ và trạng thái

- **FAULT trip:** khi chạy, nếu |sai số bám| vượt ngưỡng *Trip* thì phanh, tắt PID và chốt lỗi cho tới khi nhận lệnh `CLEAR`. Thường do kẹt cơ khí, sai chiều encoder hoặc mất tín hiệu encoder.
- **FAULT stall (chống cháy dây):** |PWM| trung bình ≥ 70 % mà trong 0,5 s trục đi chưa được 0,2 mm (Z) / 0,5° (J) thì
  phanh, tắt PID, báo `FAULT stall`. Bắt hai trường hợp *Trip* không bắt được vì sai số vẫn nhỏ: **kẹt sát đích** (chạm đầu
  hành trình) và **PID "săn"** qua lại trong khoảng rơ (Kp quá lớn / Deadband quá nhỏ). Ngưỡng chỉnh ở Settings → Fault
  Thresholds (lệnh `STALL`).
- **HOMING:**
  - Trục chạy chậm (một phần trăm của Vmax) về phía cảm biến.
  - Chạm cảm biến (đã lọc nhiễu 3 ms) thì **dừng ngay** và gán vị trí encoder bằng **vị trí home do PC gửi xuống**.
  - Quá thời gian chờ, hoặc sai số vượt ngưỡng *Home Trip* (trục bị chặn), thì báo `FAULT home`.
- **PAUSE / RESUME:** PAUSE giảm tốc theo Amax về điểm dừng và giữ nguyên đích cũ; RESUME đi tiếp tới đích đó.
- **Busy / settle:** sau khi quỹ đạo xong 1 s mà trục vẫn chưa vào vùng chết (do ma sát tĩnh) thì vẫn coi là đã ổn định, không báo lỗi.
- **Báo cáo về PC:**
  - Dòng trạng thái `S` 20 Hz chứa thông tin cả 4 trục (đang chạy, đang pause, busy, fault, đã home, đang homing, cảm biến đang kích hoạt) và trạng thái kẹp.
  - Telemetry `T` 50 Hz cho một trục được chọn bằng lệnh `SEL`.

---

## 5. Giao diện PC — chức năng

App master (`UI/`, chạy `python main.py`) có 4 tab: **Vận hành** (dây chuyền, AUTO / MANUAL), **Robot**, **Lịch sử**, **Cài đặt**.

**Lịch sử PCB** ([core/history_store.py](UI/core/history_store.py)): mỗi lần Raspberry Pi trả kết quả kiểm tra là thêm 1 dòng
vào `UI/data/history/<ngày>.csv` (mở thẳng bằng Excel), kèm ảnh `history/images/<ngày>/<mã>.jpg`. Robot xếp xong thì cột
*Robot* ghi khay đã vào (hoặc lỗi). Mã PCB đánh lại từ #0001 mỗi ngày. Tab **Lịch sử**: chọn ngày, lọc Đạt / Lỗi 1 / Lỗi 2,
bấm đúp 1 dòng để xem ảnh, **Xuất CSV** các dòng đang hiện. Thẻ **Thống kê hôm nay** ở tab Vận hành đếm từ lịch sử này.
Thư mục `history/` không đưa lên git.

**Camera live** (thẻ *Camera*, tab Vận hành): ô trái **Camera live**, ô phải **Ảnh kết quả** (ảnh Pi dùng để kết
luận). Bấm **▶ Live**: app gửi lệnh `capture` lặp lại ở chế độ nền (không ghi Log, không làm Pi "bận"). Pi không có
stream nên tốc độ chỉ khoảng 0,5–1 khung/s (mỗi lần `fswebcam` chụp full-HD mất 1–2 s). Lệnh `inspect` luôn được ưu
tiên: live chỉ chụp tiếp khi không còn lệnh nào đang chờ, nên `inspect` chậm thêm tối đa 1 khung. Live tự dừng khi mất
kết nối Pi hoặc chụp lỗi 3 lần liên tiếp.
Toàn bộ giao diện điều khiển robot nằm trong tab **Robot**, mô tả dưới đây. Tab Robot có 4 tab con, cùng **nút ⛔ E-STOP**,
**nút ■ STOP màu đỏ** và **nút RESET** luôn hiện trên thanh đầu tab; log của robot ghi chung vào **Log ở đáy app master** (có tiền tố `Robot:`).

| Tab / khung | Chức năng |
|---|---|
| **Vận hành → JOG** | Hai kiểu, chọn bằng nút chuyển trên đầu khung: **Khớp** (J1, J2, J3, Z theo độ/mm) hoặc **Tọa độ** (X, Y, Z theo mm và θ theo độ của đầu công tác, dùng động học ngược). Bên dưới có nút **HOME** (tìm cảm biến **lần lượt Z → J1 → J2 → J3**, trục sau chỉ chạy khi trục trước đã xong; lỗi ở trục nào thì dừng cả 4) và nút **Kẹp** (bấm để đóng/mở, chữ trên nút cho biết trạng thái). JOG chỉ hoạt động ở chế độ JOG và sau khi đã HOME |
| **Vận hành → Operation Monitor** | Vị trí đặt và vị trí thực của từng khớp; TCP (X, Y, Z, θ) theo động học thuận; hàng **Point ▾ / Move Here / 💾 Ghi đè / Teach Point** để chọn điểm, đi tới điểm, sửa điểm đã có và dạy điểm mới mà không phải đổi tab; khung **Move to XYZθ**; trạng thái robot, home, pause, kẹp |
| **Vận hành → Move to XYZθ** | Nhập tọa độ đầu công tác, GUI tính động học ngược ra góc khớp rồi di chuyển. Nút "⤓ Hiện tại" điền sẵn vị trí đang đứng; ô nào không sửa thì dùng giá trị chính xác (không bị sai số làm tròn), và nếu đích trùng vị trí hiện tại thì không gửi lệnh |
| **Vận hành → Chạy chương trình** | Nút gạt **Chế độ JOG / CHƯƠNG TRÌNH**, chọn Program, thanh tiến độ, **START / PAUSE–RESUME**. Nút **RESET** nằm trên thanh đầu tab, cạnh STOP (RESET = như nút reset trên board: xóa FAULT/E-STOP và **đặt lại encoder** bằng `ZERO`, vị trí đang đứng thành Home; có hộp xác nhận). Bên dưới là danh sách Step, **Step đang chạy được tô sáng** |
| **Lập trình → Points** | Danh sách Point, Teach Point (lưu vị trí thực hiện tại), Save Position, đổi tên, xóa (bị chặn nếu Program đang dùng điểm đó). **💾 Ghi đè** (hàng Point ở tab Vận hành) = Save Position có hỏi xác nhận (hiện độ lệch): chọn `Pick` → Move Here → JOG chỉnh → Ghi đè; mọi chương trình dùng `Pick` tự chạy theo vị trí mới. Chỉ sửa đúng điểm đang chọn (`Upper pick` sửa riêng) |
| **Lập trình → Program Editor** | Tạo chương trình gồm các Step: **MOVE** (tới một Point), **GRIP ON/OFF**, **DELAY** (0.1–60 s); sửa, xóa, chèn Step. Ô **Stacking** (xếp chồng) dưới ô Point đánh dấu Step MOVE thả khay vào khay chứa Đạt / Lỗi 1 / Lỗi 2 (mục 6.3, bước 4b) |
| **Giám sát** | Đồ thị bám quỹ đạo (PID) của một trục, chiếm cả tab (mục 5.1). Hình robot 2D nhìn từ trên xuống đã bỏ (12/12/2026); muốn xem đường đi chương trình thì dùng mô phỏng 3D (mục 6.4) |
| **Settings** | 6 panel cấu hình (mục 7). Kết nối UART nằm ở tab **Cài đặt** của app master (thẻ Kết nối thiết bị) |

**Động học thuận** ([core/kinematics.py](UI/core/kinematics.py)):

```
x = h1 + l1·cos θ1 + l2·cos(θ1 + θ2)
y =      l1·sin θ1 + l2·sin(θ1 + θ2)
z = d_Z − h2
θ = θ1 + θ2 + θ3   (bọc về [−180°, 180°))
```

**Động học ngược** (cùng file, hàm `inverse_kinematics`), có lời giải đóng:

```
x' = x − h1
cos θ2 = (x'² + y² − l1² − l2²) / (2·l1·l2)      → |cos θ2| > 1: điểm ngoài vùng với tới
θ2 = ± arccos(cos θ2)                            → 2 nghiệm: khuỷu θ2 > 0 và θ2 < 0
θ1 = atan2(y, x') − atan2(l2·sin θ2, l1 + l2·cos θ2)
θ3 = θ − θ1 − θ2
d_Z = z + h2
```

- **Vùng với tới:** điểm phải cách trục J1 một khoảng nằm trong [|l1 − l2|, l1 + l2]. Đúng tại trục J1 là điểm kỳ dị (J1 có vô số nghiệm) nên bị từ chối.
- **Dung sai làm tròn:** điểm vượt biên tầm với hoặc trục Z dưới 0.01 mm, hoặc góc vượt giới hạn khớp dưới 0.01°, vẫn được nhận nhưng **kẹp đúng về biên**, nên không bao giờ ra lệnh vượt giới hạn.
- **Gần tư thế duỗi thẳng (J2 ≈ 0°):** động học ngược rất nhạy, sai lệch tọa độ rất nhỏ cũng làm góc khớp đổi đáng kể. Đây là đặc tính của SCARA ở gần điểm kỳ dị.
- **Chọn nghiệm:**
  - Mỗi góc được xét cả các giá trị tương đương ±360° để tìm giá trị nằm trong giới hạn khớp.
  - Trong 2 nghiệm khuỷu tay, nghiệm vượt giới hạn bị loại.
  - Nếu cả 2 đều hợp lệ thì chọn nghiệm **gần tư thế hiện tại nhất**, tức tổng **bình phương** Δθ của J1, J2, J3 nhỏ nhất.
    Không dùng tổng |Δθ|: khi 3 khớp cùng quay một chiều, tổng |Δθ| của hai nghiệm luôn bằng nhau (vì J1 + J2 + J3 = θ),
    nên việc chọn khuỷu tay sẽ chỉ do sai số làm tròn quyết định.
- **Báo lỗi** rõ lý do: quá xa, quá gần, Z ngoài giới hạn, hoặc cả 2 nghiệm đều vượt giới hạn khớp nào.
- **Kiểm chứng:** 20 000 tư thế ngẫu nhiên trong giới hạn khớp đều cho kết quả FK(IK(p)) = p.

**Đồng bộ khớp** ([uart_backend.py](UI/comm/uart_backend.py), hàm `_sync_profiles`).
Áp dụng cho mọi lệnh di chuyển: JOG, Move to XYZθ, Move Here và Step MOVE.

- **Vấn đề:** nếu mỗi khớp chạy với Vmax/Amax riêng, các khớp tới đích vào thời điểm khác nhau và đầu công tác đi vòng. Ví dụ JOG Y +5 mm có thể lệch khỏi đường thẳng khoảng 1.9 mm.
- **Cách làm:** PC tính một quỹ đạo hình thang **chung theo tỉ lệ quãng đường**, nhanh nhất mà không khớp nào vượt giới hạn của nó:
  ```
  V = min_i (Vmax_i / d_i),   A = min_i (Amax_i / d_i)      (d_i = quãng đường của khớp i, counts)
  VMAX_i = d_i · V,           AMAX_i = d_i · A
  ```
  rồi gửi `VMAX`/`AMAX` cho từng khớp trước lệnh `GOTO`. Chỉ gửi giá trị nào khác với giá trị STM32 đang dùng.
- **Kết quả:** mọi khớp có cùng hình dạng quỹ đạo, nên **cùng xuất phát và cùng tới đích** (lệch dưới 1 ms khi mô phỏng đúng thuật toán của firmware). Đầu công tác đi thẳng trong không gian khớp, rất gần đường thẳng khi bước ngắn. Ví dụ JOG Y +5 mm chỉ lệch 0.03 mm, Y +10 mm lệch 0.13 mm. Tổng thời gian bằng thời gian của khớp chậm nhất, nên không chậm hơn so với khi chạy độc lập.
- **Trước HOMING**, Vmax/Amax của mọi trục được trả về giá trị đầy đủ, vì tốc độ tìm home tính theo phần trăm Vmax.
- **Không cần sửa firmware:** chỉ dùng các lệnh `VMAX`/`AMAX` đã có sẵn.

**Chống nhận nhầm "Step đã xong":** trạng thái chỉ chuyển BUSY → READY khi mọi lệnh đã nhận `OK` **và** đã nhận thêm ít nhất một dòng `S` sau `OK` cuối cùng.

**Phát hiện mất kết nối:**

- Lệnh không có `OK`/`ERR` sau 0.5 s, hoặc không nhận được dòng `S` trong 1 s, thì PC coi là mất kết nối.
- Nhận `BOOT` sau khi đã cấu hình (STM32 vừa reset) cũng bị coi là mất kết nối.
- **Phía STM32 (watchdog):** khi Connect, PC gửi `WDT 600`, rồi một luồng riêng gửi `PING` mỗi 0.2 s. Luồng này độc lập với giao diện, nên kéo cửa sổ hay giao diện đơ một lúc không làm robot dừng oan. Nếu dây USB tuột hoặc chương trình trên PC chết, quá 0.6 s không nhận được gì thì STM32 cho mọi trục đang chạy **giảm tốc dừng rồi giữ vị trí** và gửi `LINKLOST`. Mốc vị trí vẫn đúng, nên Connect lại là chạy tiếp được, không cần HOME lại.

**E-Stop / Reset (PC báo cho STM32):** E-Stop thật nằm ở PLC (relay an toàn cắt nguồn động lực). Để STM32 biết, PC gửi `ESTOP 1`: cả 4 động cơ phanh, tắt PID, **bỏ mốc vị trí** (vì mất nguồn, cơ cấu có thể bị xê dịch) và khóa mọi lệnh chuyển động, kể cả kẹp. Khi người vận hành bấm Reset, PC gửi `ESTOP 0` (mở khóa và xóa luôn FAULT trip do mất nguồn gây ra), sau đó **phải HOME lại**. Trên GUI: nút **⛔ E-STOP** ở header làm đúng việc master sẽ làm; nút **RESET** gửi `ESTOP 0`; trong lúc E-Stop, badge trạng thái hiện `E-STOP`, các nút HOME / kẹp / JOG / START bị khóa. Master gọi `backend.emergency_stop()` và `backend.reset_estop()`.

### 5.1. Tab Giám sát

- **Đồ thị bám quỹ đạo:**
  - Chọn trục J1, J2, J3 hoặc Z, và cửa sổ thời gian 5, 10 hoặc 30 s.
  - Khung trên vẽ vị trí **đặt** (quỹ đạo), **thực** (encoder) và **đích**.
  - Khung dưới vẽ **sai số bám** cùng dải vùng chết. Bên dưới ghi sai số hiện tại, sai số lớn nhất và RMS. Dùng để chỉnh PID và lấy hình cho báo cáo.
  - Nút **Dừng hình** giữ nguyên đồ thị để chụp. Nút **Lưu CSV** xuất 60 s dữ liệu gần nhất để vẽ lại bằng Excel hoặc MATLAB; hộp thoại mở sẵn thư mục [Du_lieu_PID/](Du_lieu_PID/) ở gốc dự án.
- **Hiệu năng:**
  - Vẽ bằng `tk.Canvas` (không dùng matplotlib), 10 lần/giây, và **chỉ khi tab đang mở**.
  - Telemetry `T` 50 Hz (`SEL <trục>`) **ghi ngầm liên tục** từ lúc Connect, ở mọi tab (giữ 60 s gần nhất): JOG ở tab Vận hành rồi sang Giám sát vẫn thấy đủ đoạn vừa chạy → **⏸ Dừng hình → 💾 Lưu CSV**.
  - **Thử PID ngay trên tab Giám sát** (khỏi đổi tab): hàng công cụ dưới thanh chọn trục có **JOG mini − / +** cho trục đang xem (bước 1/5/10/30/90° hoặc 1/5/10/50 mm; dùng đúng kiểm tra an toàn của JOG tab Vận hành) và ô **Kp / Ki / Kd / DB + ✓ Apply PID** (ghi vào ô PID tab Settings rồi bấm Apply ở đó: lưu `robot_config.json` + gửi STM32). File CSV gợi ý tên kèm PID: `trace_J1_Kp4.2_Ki1.2_Kd0.01_DB10_<ngày>_<giờ>.csv`. Apply PID không làm mất dữ liệu; chỉ đổi trục mới xóa. Mỗi lúc chỉ ghi 1 trục (trục chọn lần cuối, mặc định J1).

---

## 6. Hướng dẫn sử dụng

### 6.1. Build và nạp firmware

1. Mở `STM32/MDK-ARM/Graduate_project.uvprojx` bằng **Keil µVision 5** (đã cài pack STM32F4xx_DFP).
2. Build (F7), rồi nạp qua ST-Link (F8).
3. Nếu sửa cấu hình chân bằng CubeMX (`Graduate_project.ioc`) và sinh lại code, phần code người dùng nằm trong các khối `USER CODE BEGIN/END` nên không bị mất. Nhớ kiểm tra lại các file `.c` tự thêm (`gripper.c`, `home_sen.c`, …) vẫn còn trong project Keil.

Các thông số **cảm biến home** đặt trực tiếp trong `main.c`, gồm chân cảm biến, tốc độ tìm (% Vmax), chiều tìm (+1/−1) và thời gian chờ:

```c
HomeSen_Init(&home_sen[1], GPIOD, GPIO_PIN_15, 60, -1, 10000);   /* Motor 2: J1 */
```

- **Vị trí home** (độ/mm) **không** đặt ở đây mà đặt trong Settings của GUI (mục 7).
- Trục nào chưa lắp cảm biến thì comment dòng `HomeSen_Init` của trục đó. PC sẽ bỏ qua trục ấy khi HOME.

### 6.2. Chạy giao diện

Yêu cầu Python 3.10 trở lên:

```bash
pip install customtkinter pyserial
cd UI
python main.py                 # mở app master (điều khiển robot ở tab Robot)
python main.py --scale 0.85    # thu nhỏ giao diện (máy yếu / màn hình độ phân giải cao)
```

### 6.3. Quy trình vận hành

1. **Kết nối:**
   - Vào tab **Cài đặt** của app → thẻ **Kết nối thiết bị** → mục **Robot SCARA · UART**, chọn cổng COM, baud 115200, bấm **Connect**.
   - GUI gửi toàn bộ cấu hình xuống STM32. Chờ Log báo `CONFIG_OK`.
2. **HOME:**
   - Bấm **HOME** (tab Vận hành, dưới khung JOG). Các trục chạy chậm về cảm biến và dừng; vị trí được đặt bằng giá trị Home trong Settings.
   - Chờ Log báo `HOME_DONE`.
   - Chưa HOME thì GUI chặn JOG và START. Có công tắc *"Bỏ qua kiểm tra HOME"* nhưng chỉ dùng khi debug.
3. **Dạy điểm** (tab **Vận hành**, chế độ **JOG**): đưa robot tới vị trí cần lưu. Có ba cách: JOG từng khớp, JOG theo
   **Tọa độ X Y Z θ**, hoặc nhập tọa độ ở **Move to XYZθ**. Sau đó bấm **📌 Teach Point** và đặt tên. Muốn sửa lại
   một điểm đã có thì sang tab **Lập trình**, chọn điểm rồi bấm **Save Position**.
4. **Soạn chương trình** (tab **Lập trình**): tạo Program, thêm các Step MOVE / GRIP / DELAY. Nên thêm DELAY sau GRIP để kẹp kịp đóng hoặc mở.
   Với pick and place, mỗi vị trí gắp hoặc đặt nên có **hai Point**: một điểm phía trên (Z cao) và một điểm phía dưới.
   Robot đi ngang ở độ cao an toàn rồi mới hạ thẳng xuống, để tránh va vào vật:
   ```
   MOVE P1_tren → MOVE P1_duoi → GRIP ON → DELAY → MOVE P1_tren → MOVE P2_tren → MOVE P2_duoi → GRIP OFF → DELAY → MOVE P2_tren
   ```
4b. **Stacking — xếp chồng khay vào khay chứa** (tùy chọn):
   - Chỉ teach điểm thả ở **tầng 1** (khay chứa đang trống).
   - Trong Program Editor, chọn Step MOVE xuống điểm thả, chọn ô **Stack: Khay Đạt / Khay Lỗi 1 / Khay Lỗi 2** rồi bấm **✎ Edit Step**
     (hoặc chọn trước khi bấm **+ MOVE**). Step hiện thêm chữ `· Stack → Khay …`; trong file lưu là `"stack": "DAT"`.
   - Lúc chạy: **Z thả = Z của Point + chiều cao 1 tầng × số khay đã có**. Ví dụ khay Đạt đã có 1 khay, cao 1 tầng 25 mm
     → khay thứ 2 thả cao hơn 25 mm. Số đếm tăng 1 sau Step **GRIP OFF** kế tiếp (lúc khay đã được thả).
   - **Chiều cao 1 tầng** và **số tầng tối đa** của từng khay chứa: tab **Cài đặt** của app master → thẻ
     *Khay chứa (Stacking)*, nhấn Enter là lưu.
   - **Số khay hiện có**: tab **Vận hành** → thẻ Thống kê hôm nay → mục *Khay chứa*. Còn 1 chỗ thì hiện màu vàng (sắp đầy); đầy thì
     START bị chặn (báo rõ khay nào đầy). Thay khay chứa rỗng rồi bấm **Đã thay khay** (đếm về 0); nút **Sửa** để nhập tay số khay.
   - Nếu Z tầng đó vượt giới hạn Z max thì cũng không cho START; giảm số tầng tối đa hoặc chiều cao 1 tầng.
   - Nút **🤖 Robot phân loại** (MANUAL) và chu trình AUTO chạy thật chương trình gán cho PCB Đạt / Lỗi 1 / Lỗi 2
     (mặc định **Chương trình 1 / 3 / 2**) khi robot đã kết nối và HOME (MANUAL chưa kết nối thì vẫn là giả lập).
     Nút **⌂ Robot về Home** (MANUAL) = nút HOME ở tab Robot.
   - Tab **Cài đặt** → thẻ **Quản lý chương trình robot**: danh sách chương trình trong `UI/data/programs.json` (số step,
     gán cho loại nào, cảnh báo thiếu Point); **gán chương trình** cho từng loại PCB (lưu ở `UI/data/master_settings.json`);
     **⟳ Tải lại** đọc lại `points.json` + `programs.json` (sau khi lưu từ mô phỏng 3D, không cần mở lại app);
     **▶ Chạy thử** chạy thật chương trình đang chọn (có hộp xác nhận); **👁 Xem step** (hoặc nhấp đúp) xem các Step.
5. **Chạy** (tab **Vận hành**, khung Chạy chương trình): gạt **Chế độ** sang **CHƯƠNG TRÌNH**, chọn Program và bấm
   **START**. Có thể PAUSE/RESUME bất kỳ lúc nào; nút **■ STOP** trên thanh tiêu đề dừng ngay ở mọi tab.
6. **Khi có FAULT:**
   - Kiểm tra cơ khí và encoder trước.
   - Bấm **RESET** (xóa lỗi + đặt lại encoder bằng `ZERO`, không cần nhấn reset trên board), rồi **HOME** lại vì trục đã mất mốc vị trí.

### 6.4. Mô phỏng 3D (không cần robot)

Nhấp đúp file **`mo_phong_scara.html`** ở thư mục gốc để mở bằng Chrome hoặc Edge. Lần đầu cần Internet để tải thư viện
3D (three.js); sau đó trình duyệt tự lưu lại.

- **Mô hình tính toán giống hệt GUI:** cùng FK/IK, cùng giới hạn khớp, cùng cách chọn nghiệm và cùng cách **đồng bộ khớp**.
  Đã kiểm tra trên 20 000 trường hợp ngẫu nhiên: kết quả IK của trang web trùng với `core/kinematics.py`.
- **Điều khiển:**
  - Kéo thanh trượt J1, J2, J3, Z.
  - Nhập tọa độ đầu công tác X, Y, Z, θ rồi bấm **Đi tới**, hoặc bấm − / + để dịch từng bước.
  - Bấm một **Point** để đi tới điểm đó; có nút Home và nút Kẹp.
- **Teach Point:** JOG robot tới vị trí cần lưu rồi bấm **📌 Teach Point** và đặt tên. Bấm một Point để chọn, sau đó có thể
  **Đi tới** (hoặc nhấp đúp), **Cập nhật** theo tư thế hiện tại, **Đổi tên** (tự sửa mọi Step MOVE dùng tên cũ) hoặc
  **Xóa** (bị chặn nếu chương trình đang dùng Point đó).
- **Soạn chương trình** giống tab Lập trình của GUI: tạo/xóa chương trình; thêm **MOVE / GRIP ON / GRIP OFF / DELAY**
  (Step mới chèn ngay sau Step đang chọn); **Sửa**, **▲ ▼** đổi thứ tự, **Xóa** Step.
- **📦 Vật thể (pick and place):**
  - Nhập tâm vật **X, Y** và **Z đáy** (độ cao mặt đặt) rồi bấm **＋ Đặt vật**.
  - Vật là khối **20 × 20 × 30 mm**, vừa tay kẹp: kẹp mở rộng 26 mm, mỗi bên hở 3 mm.
  - Vì đầu kẹp chỉ xuống tới z = Zmin − h2 (hiện là 100 mm), vật đặt trên **bệ**; Z đáy mặc định 90 mm.
  - **＋ Bệ trống** tạo chỗ để thả vật.
  - Khi đặt, trang kiểm tra robot có gắp được ở đó không và **tự tìm góc θ phù hợp**. Nút **🎯** cạnh mỗi vật điền sẵn
    tọa độ gắp (Z = đáy + 12 mm, θ gắp được) vào khung IK. Nên đi tới điểm phía trên vật trước rồi mới hạ xuống.
  - **GRIP ON** khi vật nằm giữa hai ngón (lệch ≤ 7 mm) thì vật bị kẹp và đi theo tay; không có vật thì tính là
    **kẹp hụt**. **GRIP OFF** thì vật rơi xuống chỗ đỡ cao nhất bên dưới (bệ, vật khác hoặc mặt bàn).
  - Chạy xong chương trình, trang báo **số lần kẹp được / kẹp hụt**. Mặc định các vật được đặt lại chỗ cũ mỗi lần bấm
    Chạy. Vị trí vật và bệ được trình duyệt nhớ, mở lại trang vẫn còn.
- **💾 Lưu** ghi `points.json` + `programs.json` vào thư mục data, **cùng định dạng với GUI** nên dùng được ngay trên robot
  thật. Chưa mở thư mục data thì Lưu sẽ tải 2 file xuống để bạn chép vào. Có dấu "● Có thay đổi chưa lưu", và trang hỏi
  lại nếu đóng khi chưa lưu.
  > ⚠ Giao diện điều khiển chỉ đọc các file này **lúc khởi động**. Lưu từ mô phỏng xong thì bấm **⟳ Tải lại** ở tab
  > Cài đặt → Quản lý chương trình robot (hoặc tắt và mở lại app). Đừng soạn Point / chương trình ở cả hai nơi cùng lúc, vì bên nào lưu sau sẽ ghi đè bên kia.
- **Chạy thử chương trình:** chọn Program rồi bấm **Chạy**, có thể Tạm dừng / Dừng và chọn tốc độ ×0.25 tới ×10.
  Step đang chạy được tô sáng. Thời gian mỗi chuyển động tính theo Vmax/Amax trong Settings nên gần với robot thật.
- **Hiển thị:**
  - Vùng làm việc, vết đầu công tác, các Point.
  - Đường đi dự kiến của chương trình, có số thứ tự Step.
  - Bốn góc nhìn: 3D, Trên xuống, Mặt trước, Mặt bên. Chuột trái xoay, chuột phải dời, lăn chuột phóng to.
- **Dữ liệu (nên dùng Chrome / Edge):**
  - Bấm **🔗 Mở thư mục data** và chọn thư mục `UI\data`. Trang đọc cấu hình, Point và chương trình
    **mới nhất**, robot đứng tại Home trong Settings. Trang nhớ thư mục này: lần sau mở lại, trang tự đọc (hoặc chỉ cần
    bấm "Mở lại thư mục data" một lần để cho phép).
  - Chưa mở thư mục thì trang dùng bản chụp nhúng sẵn lúc tạo file. Vẫn có thể **Nạp file JSON…** hoặc kéo-thả file vào trang.
- **Khác với robot thật:** Tạm dừng trong mô phỏng là dừng hình ngay, còn robot thật giảm tốc rồi mới dừng. Mô phỏng
  không mô phỏng PID, ma sát hay sai số bám.

### 6.5. Mô phỏng 3D toàn hệ thống (trình bày quy trình)

Nhấp đúp **`mo_phong_he_thong.html`** (Chrome / Edge; lần đầu cần Internet để tải three.js). Chỉ dùng để giải thích quy
trình cho nhóm, **không** phải phần mềm điều khiển thật.

- **Mô hình** (bố trí theo bản 3D SolidWorks của nhóm, kích thước ước lượng từ ảnh CAD):
  - tấm đế cam đỡ toàn bộ hệ thống; băng tải 1000 × 150 mm cao 150 mm, thành bên xanh tím, trụ chỉnh thanh dẫn;
    2 cảm biến CB1 (x = 336, sát thanh chặn) / CB2 (678). **Đã bỏ cảm biến đầu băng tải** (cấp phôi luôn thành công): động cơ bước quay xong
    1 vòng là băng tải chạy luôn; nếu kẹt / hết phôi thì quá thời gian chờ CB1 sẽ báo lỗi;
  - cấp phôi tay quay – con trượt (động cơ bước 1 vòng = 1 phôi), hộp chứa phôi màu đen (10 khay);
  - trạm kiểm tra ở x ≈ 300: camera, xi lanh 1 (thanh chặn gỗ, x = 340), xi lanh 2 (2 đầu kim cấp nguồn vào terminal);
  - PCB 70 × 70 trong khay; LED 7 đoạn đếm **0 → 9** khi được cấp nguồn;
  - robot SCARA đứng **bên hông băng tải** (đế tròn, 3 trục dẫn, vít me Z ở giữa, động cơ Z trên đỉnh), gắp ở x = 640;
    động học, Vmax / Amax, quỹ đạo đồng bộ khớp theo `robot_config.json`;
  - 3 hộp chứa hở 110 × 110 mm **xếp 1 hàng vuông góc băng tải** trên 1 bàn: xanh (Đạt) sát băng tải, vàng (Lỗi 1),
    đỏ (Lỗi 2). CAD vẽ hộp ~150 mm nhưng tay robot hiện tại (h1 180, l1 180, l2 85; J1/J2 −30…180°) không với tới hộp
    đỏ, nên mô phỏng dùng 110 mm (vị trí robot / hộp / chỗ gắp được dò bằng chính động học ngược của trang);
  - đèn tháp (CAD không có, giữ lại để báo trạng thái).
- **Điều khiển giống app master:**
  - E-STOP (bấm lại để nhả), AUTO / MANUAL, START / STOP / RESET;
  - MANUAL có giữ để chạy băng tải, cấp 1 PCB, thu / hạ xi lanh, test chức năng, chụp ảnh, robot phân loại, robot về home;
  - thẻ PCB hiện tại (ảnh camera Pi chụp, kết quả, kết luận), thống kê, Log.
- **Lưu đồ** bên trái tô sáng bước đang chạy, kèm thanh thời gian chờ và timeout. Có cả nhánh **Lỗi 1**, nhánh **B**
  (timeout / lỗi thiết bị) và lưu đồ **E-Stop / Reset**.
- **Chạy gối đầu:** robot nhấc PCB khỏi băng tải (CB2 tắt) là cấp PCB kế tiếp ngay, robot xếp khay song song.
  Trước khi gắp PCB kế tiếp luôn chờ robot xong việc cũ; STOP / hết phôi thì chờ robot xếp xong PCB cuối rồi mới dừng.
  Robot chạy xong mà CB2 vẫn sáng (gắp hụt / tuột kẹp) thì báo lỗi.
- **Khung Tín hiệu PLC** (X / Y / M) cho thấy PC ra lệnh qua bit M, PLC tự liên động:
  - thanh chặn (xi lanh 1) hạ **trước** khi khay tới, khay tì sát thanh chặn để giữ đúng vị trí; CB1 → PLC trễ 0,5 s rồi
    dừng băng tải;
  - CB2 → PLC dừng băng tải;
  - xi lanh không có cảm biến, "đã hạ / đã thu" là bit timer M204–M207.
- **Để trình bày:**
  - tốc độ ⏸ / ×0.5 … ×10;
  - tỉ lệ Lỗi 1 / Lỗi 2; ô nhập **số phôi trong ống** (tối đa 10) + nút Nạp;
  - nút **gây lỗi**: CB1 hỏng, Pi không phản hồi, robot FAULT;
  - các góc nhìn Tổng thể / Cấp phôi / Trạm kiểm tra / Robot / Trên xuống.
- **Robot:** nếu `UI/data/programs.json` có "Chương trình 1 / 2 / 3" (và đủ Point) thì dùng dữ liệu đó (bấm 📂 Mở thư mục
  UI\data). Không có thì dùng bộ điểm dựng sẵn, tên dễ hiểu: "Trên chỗ gắp (CB2)", "Gắp khay ở CB2", "Trên khay Đạt",
  "Thả vào khay Đạt"… Robot chạy đúng tốc độ cài đặt (trục Z 7 mm/s nên một lần gắp – xếp mất khoảng 1,5 phút; dùng ×5
  cho nhanh). Nút **📋 Xem step chương trình** hiện từng step bằng lời, giá trị khớp và step robot đang chạy.
- **Xếp chồng vào khay chứa** (app master cũng đã có, xem mục 6.3 bước 4b):
  - khay vàng xếp chồng giữa hộp chứa, đáy hộp cao 85 mm; tối đa **5 tầng** (giới hạn trục Z), chỉnh được từng khay;
  - **Z thả = điểm thả tầng 1 + độ cao 1 tầng (25 mm) × số khay đang có**, chỉ teach điểm thả tầng 1;
  - Step MOVE có `"stack": "DAT" | "LOI1" | "LOI2"` mới được cộng Z (tên Point đặt gì cũng được);
  - bộ đếm tăng sau khi khay đã nằm trong khay chứa; báo "sắp đầy" khi còn 1 chỗ; **đầy thì dây chuyền tạm dừng** (đèn
    vàng nhấp nháy, không phải lỗi), thay khay rỗng rồi bấm **Đã thay khay**; số đếm sửa tay được và được nhớ khi đóng trang.
- **Tùy chọn trên đường dẫn:** `mo_phong_he_thong.html#auto&speed=5` (tự START, tốc độ ×5) · `#view=station`
  (góc nhìn ban đầu) · `#prog` (mở sẵn bảng step) · `#selftest` (tự kiểm tra toàn bộ kịch bản: chạy, E-Stop, Reset, STOP,
  CB1 hỏng, Lỗi 1, robot FAULT, xếp chồng, khay đầy → thay khay).

---

## 7. Cấu hình (`UI/data/robot_config.json`)

Mọi thông số dưới đây chỉnh trong **Settings** và lưu bằng **Save** hoặc **Apply**. Apply gửi ngay xuống STM32 nếu đang kết nối; nếu chưa thì gửi khi Connect. File JSON là **nguồn cấu hình duy nhất** cho việc đổi đơn vị.

| Panel | Nội dung | Lệnh gửi xuống STM32 |
|---|---|---|
| 1. Robot Kinematics | h1, l1, l2, h2 (mm), chỉ dùng trên PC cho động học thuận | — |
| 2. Joint Limits + Home | Min/Max từng khớp; **Home** = vị trí gán khi chạm cảm biến | `LIMIT`, `HPOS` |
| 3. Encoder | PPR (counts/vòng, đã ×4), Gear (J: tỉ số truyền, Z: mm/vòng), Direction | dùng để đổi đơn vị |
| 4. Motion Profile | Vmax, Amax (°/s, °/s² hoặc mm/s, mm/s²) | `VMAX`, `AMAX` |
| 5. PID + Deadband | Kp, Ki, Kd, vùng chết (counts) | `PID`, `DB` |
| 6. Fault Thresholds | **Trip** (khi chạy) và **Home Trip** (khi HOMING), đơn vị độ/mm; **Kẹt**: quãng tối thiểu từng trục + PWM % và thời gian (chung) | `TRIP`, `STALL` |

> Đổi **Home** hoặc **Encoder** thì phải bấm **HOME** lại để vị trí được đặt theo giá trị mới.
> Gốc đổi đơn vị: lúc **Connect**, vị trí cấp nguồn (0 counts) được hiểu là vị trí **Home** trong Settings. Nếu muốn
> chạy khi chưa HOME (bật "Bỏ qua kiểm tra HOME"), hãy đưa robot về đúng tư thế Home trước khi cấp nguồn.
>
> **Giới hạn khớp:** đích ngoài giới hạn bị **chặn**, không kẹp về biên. JOG khi trục đang trong giới hạn thì bước cuối
> chỉ tới đúng biên; trục đang ở ngoài giới hạn (ô vị trí tô cam ⚠) thì chỉ JOG được về phía trong, mỗi lần đúng 1 bước.
> Move to XYZθ / Move Here / chương trình tới điểm ngoài giới hạn bị từ chối (chương trình được kiểm tra ngay lúc START).

---

## 8. Giao thức UART (tóm tắt)

PC → STM32: `<LỆNH> <động cơ 1..4> [tham số]`, đơn vị counts. Các lệnh:

- **Chuyển động:** `GOTO`, `JOG`, `HOME`, `HOMING`, `STOP`, `PAUSE`, `RESUME`
- **Cấu hình:** `PID`, `VMAX`, `AMAX`, `DB`, `LIMIT`, `HPOS`, `TRIP`, `STALL`
- **Khác:** `CLEAR` (xóa FAULT), `SEL` (chọn trục gửi telemetry, `SEL 0` = tắt)
- **Không kèm số động cơ:** `GRIP <0|1>`, `ESTOP <1|0>` (E-Stop / Reset), `WDT <ms>`, `PING` (không trả lời)

STM32 → PC:

- `OK <lệnh> <id>` hoặc `ERR <lệnh> <id> <lý do>`
- `S <ms> (st goal sp pos)×4 <grip>` (20 Hz)
- `FAULT <id> trip|home|stall`
- `BOOT`
- `LINKLOST` (STM32 tự dừng vì mất tín hiệu từ PC)
- `T …` (telemetry)

Chi tiết đầy đủ xem [STM32/PROTOCOL.md](STM32/PROTOCOL.md) và phần chú thích trong [control.h](STM32/Core/Inc/control.h).

Muốn thử phần cứng không cần GUI:

```bash
python "UI/tools/uart_tool.py" COM5        # gõ lệnh trực tiếp, vd: GOTO 2 109200
```

> **Firmware và GUI phải cùng phiên bản.** GUI mới gửi các lệnh `HPOS`/`TRIP`/`STALL`/`GRIP`/`ESTOP`/`WDT`/`PING`/`SEL 0` và đọc trạng thái kẹp ở cuối dòng `S`. Dùng lệch phiên bản sẽ bị lỗi cấu hình khi Connect.

---

## 9. Xử lý sự cố

| Hiện tượng | Nguyên nhân thường gặp / cách xử lý |
|---|---|
| Connect xong bị ngắt, Log báo "không nhận được dòng trạng thái (S)" | Sai cổng COM hoặc baud, STM32 chưa chạy firmware, dây TX/RX đảo |
| `STM32 từ chối cấu hình … firmware không biết lệnh này` | Firmware trên chip là bản cũ, cần build và nạp lại |
| `FAULT … trip` ngay khi chạy, trục vọt đi | Encoder ngược chiều so với động cơ: sửa dấu `enc_sign` trong `main.c` rồi nạp lại (ô Direction trong Settings **không** sửa được, nó chỉ đảo chiều phía PC). Hoặc Vmax/Amax quá cao so với động cơ, kẹt cơ khí, ngưỡng Trip quá nhỏ |
| `FAULT … stall` | Trục bị chặn (đầu hành trình, kẹt cơ khí) hoặc PID săn qua lại: giảm Kp, thêm Kd, tăng Deadband (vd Z: Kp 4.2, Deadband 273 counts). Nếu bị báo giả khi chạy tải nặng/chậm thì giảm quãng "Kẹt: đi ≥" hoặc tăng thời gian |
| JOG báo "đang ở … NGOÀI giới hạn" | Vị trí lúc cấp nguồn không nằm trong giới hạn khớp: HOME, hoặc kiểm tra Home / Min / Max trong Settings |
| `FAULT … home` | Không thấy cảm biến trong thời gian chờ (sai chiều tìm, sai chân, cảm biến hỏng) hoặc trục bị chặn; nếu bị báo giả khi tìm nhanh thì tăng *Home Trip* |
| Sau HOME vị trí hiển thị sai | Kiểm tra panel Encoder (PPR, Gear) đúng với cơ khí; JOG 10° rồi đo bằng thước đo góc để xác nhận |
| JOG / START bị chặn | Chưa Connect, chưa HOME, sai chế độ (nút gạt JOG / CHƯƠNG TRÌNH trong khung Chạy chương trình), hoặc chương trình đang chạy |
| Log báo "STM32 tự dừng vì quá 0.6 s không nhận được tín hiệu từ PC" | Dây USB lỏng hoặc bộ chuyển USB–UART chập chờn, cũng có thể máy tính bị treo. Robot đã tự dừng và giữ vị trí: kiểm tra dây, bấm RESET rồi chạy lại, không cần HOME lại |
| Giao diện chậm trên máy yếu | Chạy với `--scale 0.85`; có thể chỉnh `TICK_MS`, `DISPLAY_EVERY`, `MAX_LOG_LINES` trong `ui/perf.py` |

---

## 10. Giới hạn hiện tại và hướng phát triển

- **Chưa có nội suy đường thẳng trong không gian Descartes.** Các khớp đã được đồng bộ nên đầu công tác đi thẳng
  trong không gian khớp. Với bước ngắn, đường đi rất gần đường thẳng (dưới 1% bước ở tư thế thường). Với quãng dài
  (vài chục mm trở lên) đường đi vẫn hơi cong. Robot dùng cho **pick and place trong không gian thoáng**, chỉ cần tới
  đúng điểm đích và di chuyển ngang ở độ cao an toàn, nên không cần nội suy đường thẳng. Nếu sau này cần đi thẳng
  thật (trượt theo thanh dẫn, đưa vào khe hẹp, vẽ, dán keo…), PC phải chia nhỏ quãng đường và gửi liên tục, đồng thời
  firmware cần thêm hàng đợi điểm.
- **JOG theo tọa độ là JOG từng bước,** chưa có kiểu giữ nút để chạy liên tục.
- Kẹp không có cảm biến phản hồi; Step GRIP báo xong ngay khi STM32 xác nhận lệnh, nên cần DELAY để chờ kẹp đóng/mở.
- Giao thức UART không có checksum; dòng hỏng chỉ bị bỏ qua.
