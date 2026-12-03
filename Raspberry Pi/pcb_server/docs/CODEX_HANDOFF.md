# Bàn giao dự án kiểm tra PCB cho Codex Agent mới

Ngày kiểm tra và lập tài liệu 04/11/2026, múi giờ Asia/Bangkok. Workspace được kiểm tra là `C:\Users\Admin\PCB`. Người dùng đang chuyển sang tài khoản ChatGPT/Codex khác.

## 1. Điểm bắt đầu cho agent tiếp quản

Đọc `AGENTS.md`, sau đó đọc các mục 2, 4, 7, 10, 12 và 16 của tài liệu này. Tài liệu này tổng hợp trạng thái hiện tại từ mã nguồn, dữ liệu, kết quả chạy ngày bàn giao và những xác nhận của người dùng trong cuộc trò chuyện.

- Dự án Python/OpenCV kiểm tra một bố trí PCB cụ thể có 16 linh kiện. Camera đang dùng là VOVOVA USB 1080p, tốc độ danh định 30 fps do người dùng cung cấp. Bộ xử lý đích là Raspberry Pi 5.
- Người dùng đã xác nhận bo kiểm tra dùng **nguồn DC 12 V**. Đây là thông tin do người dùng cung cấp, chưa kiểm chứng bằng sơ đồ hoặc phép đo. Điện áp này dành cho PCB được kiểm tra. Cấu hình cấp nguồn Pi, motor và robot cần xác nhận riêng.
- `ffi/raw.jpg` là mẫu đúng chiều hiện hành, được người dùng xác nhận. U1 đúng khi dấu bán nguyệt hướng về nút nhấn.
- Kiểm tra chiều U1/U2/LED chạy được trên ảnh lưu. Có hồi quy bộ USB cũ do người dùng xác nhận và bộ raw mới dùng trong phát triển. Cần thêm tập ảnh độc lập để đánh giá độ chính xác tổng quát.
- **Presence, tức kiểm tra có/thiếu linh kiện, còn lỗi trên ảnh USB màu nhạt.** Chu trình tích hợp nhận biết lỗi mô hình nền và trả `UNKNOWN`, bỏ qua orientation. Cần hoàn thiện bước này trước khi coi luồng ngoại quan toàn bo hoạt động đầy đủ.
- `inspection_pipeline/live.py` đã viết chế độ camera liên tục, khung đặt bo, chờ ổn định 3–5 giây và chụp một lần. Đã kiểm thử các thành phần không GUI. Chưa xác nhận chạy camera/GUI thật trên Pi trong lần bàn giao.
- Cảm biến và băng tải vẫn mô phỏng theo yêu cầu trước đây của người dùng. Chưa có thông tin model, điện áp ngõ ra, driver motor hoặc GPIO.
- SCARA là định hướng người dùng bổ sung trong yêu cầu bàn giao ngày 04/11. Trong source đã kiểm tra chưa có module điều khiển robot, giao thức truyền lệnh, hiệu chuẩn tọa độ hoặc chương trình gắp.
- `led_counter/` đã viết riêng cho kiểm tra LED đếm 0–9. Người dùng yêu cầu giữ riêng và chưa tích hợp vào chu trình. Chưa có hiệu chuẩn hoặc video LED sáng thật.
- Thư mục hiện tại không có kho Git. Các tài liệu cũ mô tả từng mốc lịch sử và có nội dung đã được thay thế bởi thay đổi sau đó.

## 2. Phạm vi kiểm tra thực tế của lần bàn giao

### 2.1. Những việc đã thực hiện

1. Liệt kê đệ quy cấu trúc dự án, bao gồm file ẩn, dữ liệu, script trong `outputs/` và các script tự viết nằm ở cấp đầu `.venv/`.
2. Đọc nội dung 31 file Python ngoài môi trường/cache và 15 file Python tự viết hoặc bản sao lịch sử ở cấp đầu `.venv/`. Phân tích vai trò, hàm, import và các tác dụng ghi file của chúng.
3. Đọc 11 tài liệu Markdown hiện có, `.gitignore`, `requirements.txt`, cấu hình môi trường và các JSON cấu hình. Đọc/parse toàn bộ 77 JSON ngoài `.venv/`, xem cấu trúc và đối chiếu các kết quả quan trọng. Các log TXT được đọc bằng chương trình và trích các dòng kết luận/lỗi. Việc parse kết quả lưu không đồng nghĩa đã chạy lại từng thí nghiệm lịch sử.
4. Kiểm tra giải mã 314 ảnh JPG/PNG bằng OpenCV, tất cả đọc được. Đã xem trực quan `ffi/raw.jpg` và ảnh tổng hợp `ffi/test/tong_hop_ket_qua.jpg`. Chưa xem trực quan riêng từng ảnh debug trong 314 ảnh.
5. Kiểm tra AST/cú pháp 46 file Python do dự án tạo, kiểm tra import qua các CLI, kiểm tra phiên bản thư viện và `pip check`.
6. Chạy toàn bộ unittest discovery. Chạy thêm phân tích chiều cả 7 ảnh hiện có trong bộ test và chu trình phân tích ảnh trong bộ nhớ.
7. Kiểm tra `git status --short --branch`, `git log -5 --oneline` và tìm `.git` lồng trong cây thư mục.
8. Đối chiếu SHA-256 trước/sau của các file dự án đã có. Kết quả đối chiếu cuối cùng nằm ở cuối tài liệu.

Đã kiểm tra thư viện qua metadata, phiên bản import, build GUI và khả năng chạy. Chưa đọc toàn bộ mã nguồn/binary của thư viện bên thứ ba trong `.venv/Lib`, `.venv/runtime` hoặc gói ZIP Python. Cache `__pycache__` được nhận diện là dữ liệu sinh, chưa phân tích bytecode.

### 2.2. Giới hạn truy cập và bằng chứng

Lần bàn giao thực hiện trên Windows bằng dữ liệu đã lưu trong project. Chưa SSH vào Pi, mở camera vật lý, điều khiển motor, cấp nguồn PCB hoặc kết nối SCARA. Các thông tin phần cứng lấy từ lịch sử người dùng cung cấp được đánh dấu trong các mục tương ứng.

Chỉ tạo tài liệu bàn giao mới. Source, cấu hình, ảnh gốc và kết quả lịch sử được bảo toàn theo kiểm tra hash. Các lỗi tìm thấy được ghi lại để tiếp tục xử lý ở nhiệm vụ sau.

## 3. Mục đích và yêu cầu phát triển

### 3.1. Mục tiêu ban đầu

Kiểm tra chất lượng lắp ráp PCB bằng ảnh, gồm định vị bo, xác định vùng linh kiện, so sánh với mẫu đúng, phát hiện thiếu linh kiện và kiểm tra chiều IC/LED. Ban đầu dùng ảnh điện thoại/camera Pi, sau đó chuyển sang webcam USB. Mục tiêu thực tế là mô hình hệ thống kiểm tra và phân loại PCB trên băng tải, hướng tới dùng robot SCARA để gắp/phân loại.

PCB hiện được cấu hình theo 16 vị trí gồm R1–R9, U1, U2, DS1, SW1, C1, RV1 và J1. Các mã này là nhãn vị trí của chương trình. U1 là IC lớn 16 chân, U2 là IC nhỏ 8 chân, DS1 là LED bảy đoạn. Mã linh kiện chính xác và sơ đồ nguyên lý chưa được xác minh đầy đủ trong lần bàn giao.

### 3.2. Chu trình người dùng mong muốn

1. Băng tải đưa PCB tới vị trí kiểm tra.
2. Cảm biến phát hiện, băng tải dừng dưới camera.
3. Camera luôn mở để căn vị trí theo khung hướng dẫn. Chỉ chụp khi vị trí phù hợp và ảnh ổn định liên tục khoảng 3–5 giây.
4. Chụp ảnh mới từ luồng camera, căn chỉnh với mẫu.
5. Kiểm tra đủ linh kiện trước. Thiếu chắc chắn thì gán lỗi thiếu. Chưa đủ bằng chứng thì giữ trạng thái chưa kết luận.
6. Khi xác nhận đủ linh kiện mới kiểm tra chiều U1/U2/LED.
7. Tổng hợp một kết quả cuối cùng cho bo. Phạm vi đã yêu cầu triển khai tạm dừng tại đây.
8. Sau này bổ sung kiểm tra LED thực sự đếm 0–9 sau khi cấp nguồn, rồi tích hợp cơ cấu phân loại và nhận bo tiếp theo.

Định hướng SCARA bổ sung yêu cầu phân loại bằng tay gắp. Chưa có quyết định đã xác nhận về model robot, bộ điều khiển, kiểu tay gắp, điểm gắp, khay đạt/lỗi hoặc cơ chế phối hợp băng tải.

## 4. Kiến trúc và luồng dữ liệu

### 4.1. Cây thư mục theo chức năng

```text
PCB/
  AGENTS.md                       Quy tắc làm việc
  CODEX_HANDOFF.md                 Tài liệu bàn giao hiện tại
  BAN_GIAO_CODEX.md                Bàn giao lịch sử đến 23/10
  KIEM_THU.md                     Kiểm thử bộ điện thoại cũ
  requirements.txt, .gitignore
  locate_components.py            Tách bo, đề xuất ROI, GUI chọn ROI
  annotate_and_compare.py         GUI nhãn thủ công, đánh giá khung
  make_config.py                  truth -> config
  align.py                        Căn chỉnh ảnh
  check_presence.py               Có/thiếu linh kiện
  check_orientation.py            Chiều IC/LED
  undistort_board.py              Thử nghiệm giảm méo một ảnh
  truth.json, config.json          Tham chiếu điện thoại cũ, cần bảo toàn
  rois.json                       Khung tự động lịch sử
  result*.json                    Kết quả lịch sử
  inspection_pipeline/            Điều phối một bo, live preview, ổn định
  led_counter/                    Kiểm tra LED đếm số, độc lập
  tests/                          5 module unittest
  ffi/                            Ảnh đầu vào, một số kết quả mới
    test/                         7 ảnh hiện có và bảng/ảnh tổng hợp
      prepared/                   Ảnh xoay/cấu hình sinh từ các lần cũ
    verification/                 Thí nghiệm và kết quả lịch sử
  outputs/
    usb_20261021/                  Thử nghiệm USB cũ
      adapted/                    Bộ hồi quy USB đã thích nghi màu bo
    pi_camera_20261023/            Thử Pi với mẫu USB cũ
    pi_negative_20261023/          Thử ảnh negative
    raw_reference_20261023/        Mẫu raw hiện hành, runners, probes
    pipeline_20261028_01/          Chu trình tích hợp trả UNKNOWN
  .venv/                          Môi trường Windows và 15 script lịch sử
  __pycache__/                    Cache Python
```

### 4.2. Quan hệ gọi giữa các module

```mermaid
flowchart TD
  L[locate_components.find_board] --> A[align.py]
  A --> P[check_presence.py]
  A --> O[check_orientation.py]
  T[annotate_and_compare.py / truth.json] --> M[make_config.py]
  M --> C[config JSON]
  C --> P
  C --> O
  R[inspection_pipeline.run.py] --> E[engine.run_cycle]
  R --> I[AssemblyInspector]
  I --> A
  I --> P
  I --> O
  V[inspection_pipeline.live.py] --> S[stability.py]
  V --> G[engine.inspect_assembly]
  G --> I
  E --> G
  B[Batch runners trong outputs] --> A
  B --> O
  D[led_counter/check_led_counter.py]
```

Các runner cũ thường gọi CLI bằng `subprocess`. Trình tổng hợp mới import trực tiếp hàm để phân tích trong bộ nhớ. `led_counter` chỉ phụ thuộc thư viện chuẩn, NumPy và OpenCV, không import pipeline ngoại quan.

### 4.3. Luồng một ảnh và một chu trình

- Đường chiều riêng nhận ảnh tham chiếu, ảnh kiểm tra và cấu hình cùng hệ tọa độ. Căn chỉnh trả `aligned`, ma trận H và `info`. `inspect_orientation` trả danh sách kết quả `ok`, `reversed`, `unsure`.
- Đường tích hợp dùng `StageResult` cho từng bước với `state`, `errors`, `details`. Trạng thái bước là `pass`, `fail`, `unknown`. Kết quả tổng hợp là `PASS`, `FAIL`, `UNKNOWN`.
- `inspect_assembly` gọi presence trước. Chỉ `pass` mới gọi orientation. Thiếu trả `FAIL`. Presence không tin cậy trả `UNKNOWN` và `orientation.state=skipped`.
- `run_cycle` điều khiển các interface start/stop/wait/capture bằng driver mô phỏng hiện có. Nó giữ dừng ở cuối và ghi nhật ký events vào kết quả.
- `live.py` lấy bản sao frame trước khi vẽ overlay, lưu `capture.png`, phân tích trên một worker và tiếp tục cập nhật preview trên luồng chính. Một phiên chỉ phân tích một bo rồi giữ kết quả.

## 5. Phân tích các file Python đang sử dụng

### 5.1. Các file ở gốc

| File | Hàm/lớp quan trọng và vai trò | Cách dùng, phụ thuộc và đầu ra |
|---|---|---|
| `locate_components.py` | `find_board` tìm vùng bo. `boxes_from`, `overlap_frac`, `find_candidates`, `guess_type` đề xuất khung và loại sơ bộ theo màu/hình. `add_notch_roi` ước lượng khe. `merge_overlaps` gộp khung. `draw`, `manual` hiển thị/chọn ROI | CLI tự động hoặc `--manual`. Ghi cố định `rois.json`, `preview.png`, nhánh đề xuất còn ghi `debug_mask.png`. Không chạy tùy tiện ở gốc khi cần giữ dữ liệu |
| `annotate_and_compare.py` | `Annotator` quản lý chuột/phím, vẽ, đặt tên và lưu nhãn. `iou`, `match` ghép khung tham lam theo IoU giảm dần. `compare` tính precision/recall, sai loại và lệch khung | `annotate` cần GUI. `compare` không cần mở cửa sổ nhưng ghi `compare.png`, `compare_report.json`. So nhãn/khung giữa hai JSON trên cùng ảnh |
| `make_config.py` | `build` lấy linh kiện từ truth, gắn ROI notch theo tâm nằm trong IC. `side_of` tìm đầu gần khe. `add_notch_roi` dự đoán khi chưa khoanh tay. `iou`, `center_inside`, `preview` hỗ trợ kiểm tra | CLI tạo JSON theo `--out`, còn ghi `config_preview.png` cố định. Mặc định có thể ghi đè root config nên phải chọn đường dẫn mới khi thay mẫu |
| `align.py` | `board_mask`, `detect`, `_align_features_only`, `board_quad`, `coarse_candidates`, `refine_with_features`, `refine_ecc`, `refine_with_rois`, `alignment_score`, `align_to_reference`, `align_with_golden`, `draw_check` | Được presence/orientation/pipeline import. CLI dùng `--out` nhưng còn ghi `align_check.png` và `H.npy` cố định. `warp_small`, `prep_gray` là tiện ích nội bộ |
| `check_presence.py` | `prep`, `nonboard_map` ước lượng nền. `valid_masks` loại giao ROI. `roi_score` NCC tham khảo. `check_presence` tính ratio và cờ. `load_components`, `draw_result` nạp/vẽ | CLI nhận ref/img/config/golden. Ghi ảnh và JSON cạnh nhau theo `--out`. Chặn đầu ra trùng đầu vào, chặn căn chỉnh không đạt. Lỗi mô hình nền USB vẫn còn |
| `check_orientation.py` | `find_dp`, `check_led` kiểm tra chấm LED. `_locate_body_h`, `_locate_once`, `locate_body` tìm thân IC. `_dot_blob`, `_dot_side` nhánh chấm. `check_body_template` so thân. `check_notch`, `_notch_scores` so khe. `_end_curvature`, `check_notch_curvature` dự phòng U2. `_notch_edge_scores`, `check_normalized_notch_edges` dự phòng U1. `check_ic`, `inspect_orientation`, `orientation_summary` điều phối/kết luận | CLI ghi PNG, JSON và ảnh `_debug.png`. Hàm phân tích giả định ref đã được người dùng xác nhận đúng. Nhánh dùng phụ thuộc cấu hình. Cần đọc JSON để biết kết quả, exit code CLI không mã hóa PASS/FAIL của PCB |
| `undistort_board.py` | `board_boundary`, `estimate_distortion`, `straighten_points`, `correct_image`, `flatten_board`, `rotate`, `comparison`, `main` | CLI độc lập thử mô hình division một tham số từ hai cạnh. Ghi ảnh mới, toàn ảnh, so sánh và JSON. Chưa tích hợp vào kiểm tra linh kiện |

`body_interior`, `_prep`, `_body_patch`, `_best_ncc` trong orientation hỗ trợ lấy vùng giữa thân và so mẫu. Các nhánh khác nhau tồn tại để giữ tương thích cấu hình cũ. Không đổi tên hàm nội bộ khi các probe/test vẫn import chúng mà chưa rà caller.

### 5.2. `inspection_pipeline/`

| File | Trách nhiệm |
|---|---|
| `__init__.py` | Khai báo package, không tự chạy kiểm tra |
| `engine.py` | `StageResult`, `inspect_assembly`, `run_cycle`. Điều phối và truyền lỗi, giữ dừng ở cuối chu trình |
| `run.py` | `SimulatedConveyor`, `SimulatedSensor`, `AssemblyInspector`, `main`. Nạp ảnh hoặc gọi fswebcam, xoay ảnh, kiểm tra config, phân tích và lưu một bộ kết quả |
| `live.py` | `analyze`, `main`. Mở VideoCapture một lần, chọn khung, đọc liên tục, giữ bộ đếm ổn định và phân tích nền |
| `stability.py` | `live_board_box`, `board_in_guide`, `frame_quality`, `StabilityGate`. Các điều kiện vị trí/chất lượng/chuyển động độc lập GUI, có unit test |

`AssemblyInspector.presence` căn chỉnh với nhóm IC/LED để giữ đường căn đã dùng cho raw, đánh giá mô hình nền rồi gọi thuật toán presence cũ khi mô hình đủ tin cậy. `orientation` dùng ảnh đã căn trong thuộc tính `self.aligned`. `visualization` vẽ kết quả và banner. Một inspector được tạo mới cho mỗi lần phân tích.

### 5.3. `led_counter/`

`check_led_counter.py` có bảng `PATTERNS` cho 10 chữ số và `WINDOWS` cho bảy thanh a–g. `segment_levels` lấy độ sáng thanh, `calibration` tạo tham chiếu tắt/số 8, `validate_config` kiểm tra dữ liệu, `decode_levels` đọc tổ hợp thanh. `SequenceTracker` xác nhận chuỗi và thời gian. Các hàm `select_roi`, `calibrate`, `check`, `main` là các lệnh CLI. `rotate`, `read_image`, `positive` hỗ trợ đầu vào.

`__init__.py` chỉ khai báo package. Module này chưa có file hiệu chuẩn hợp lệ trong dữ liệu hiện tại.

### 5.4. Runner và probe trong `outputs/`

| File | Vai trò và lưu ý |
|---|---|
| `usb_20261021/run_tests.py` | Tạo ảnh xoay 90° ngược chiều kim đồng hồ, cấu hình 16 ROI USB cũ, chạy cả presence/orientation. `--adapted` chọn bộ sau sửa tách bo. Hiện thiếu các ảnh gốc cần cho runner nên không dùng để tái tạo trực tiếp |
| `pi_camera_20261023/run_check.py` | Thử camera-manual với mẫu USB cũ, xoay ngược chiều kim đồng hồ. Tạo log/kết quả và kiểm tra hash. Kết quả lịch sử không phải mốc raw mới |
| `pi_negative_20261023/run_orientation.py` | So ảnh negative trực tiếp và bản đảo màu trở lại với mẫu USB cũ |
| `raw_reference_20261023/run_orientation.py` | Dựng raw/camera-manual/camera-negative đã xoay thuận chiều kim đồng hồ, tạo config 3 linh kiện có cờ mới, gọi CLI. Đảo lại negative ở bản xử lý |
| `raw_reference_20261023/run_123.py` | Chuẩn bị raw/1/2/3 từ ảnh gốc, chạy CLI, ghi `ffi/ket_qua_[123]_chieu.*`, bảo vệ hash gốc. Chạy lại sẽ cập nhật kết quả cùng tên |
| `raw_reference_20261023/recheck_four.py` | Dựng và kiểm tra raw cùng camera-manual, negative, 2, 3 trong `four_recheck`. Tên script là lịch sử, vòng lặp thực tế gồm cả mẫu tự so |
| `raw_reference_20261023/run_test_folder.py` | Runner cũ tạo PNG/JSON/TXT/debug riêng từng ảnh và bảng. Tiêu đề báo cáo có chữ 15 cố định dù số ảnh có thể đã giảm |
| `raw_reference_20261023/summarize_test_folder.py` | Runner ưu tiên theo sở thích mới. Đọc các `my_photo-*.jpg` đang tồn tại theo số, xoay/căn/phân tích trong bộ nhớ, chỉ ghi CSV/Markdown và ảnh tổng hợp khi có `--image` |
| `raw_reference_20261023/probe_u2_shape.py` | Thử khớp cung và cạnh thẳng của U2. Có mã chạy ngay khi import, phụ thuộc ảnh audit. Không dùng như module production |
| `raw_reference_20261023/probe_u1_normalization.py` | Thử ước lượng góc từ hàng chân rồi xoay/chuẩn hóa thân, chưa được chọn vào production |
| `raw_reference_20261023/probe_u1_edges.py` | Khảo sát khoảng cách biên với độ phủ ngược |
| `raw_reference_20261023/probe_u1_edges_symmetric.py` | Khảo sát điểm biên phiên bản khác. Tên file không bảo đảm thuật toán giống nhánh production hiện hành |

Một số probe import module gốc nhưng không thêm ROOT vào `sys.path`. Khi cần dùng phải kiểm tra đường import/môi trường. Chúng phục vụ nghiên cứu và có thể ghi kết quả hoặc đòi fixture cũ.

### 5.5. 15 file Python tự viết trong `.venv/`

Các file này có giá trị lịch sử và không được coi toàn bộ `.venv` là thư viện có thể bỏ qua khi sao lưu.

| File | Vai trò |
|---|---|
| `align_before_golden_fix.py` | Snapshot align trước sửa mốc ROI/golden bridge, chưa có các bảo vệ hiện hành |
| `orientation_before_golden_fix.py` | Snapshot orientation cũ, chứa ngưỡng và tổng kết từng gây nhầm. Không phục hồi đè bản đang dùng |
| `presence_before_golden_fix.py` | Snapshot presence trước thêm golden/chặn căn kém/đầu ra cạnh ảnh |
| `check_caro_target.py` | Kiểm tra tìm góc chessboard trong ảnh caro lịch sử, ghi ảnh/JSON. Mẫu hoa văn chưa xác minh hình học |
| `inspect_pcb.py` | Tạo baseline từ bộ điện thoại cũ, cắt ảnh IC và kiểm tra presence |
| `probe_alignment.py` | Thử nhiều cách căn góc/đặc trưng/ECC, ghi bảng so sánh và ảnh |
| `probe_body_template.py` | Quét phần cắt thân U2 và đặc trưng mức xám/highpass/gradient |
| `probe_distortion.py` | Khảo sát mask bo và mô hình division trước `undistort_board.py` |
| `probe_flexible_template.py` | Thử cửa sổ tìm rộng hơn và nhiều scale cho mẫu thân |
| `probe_ic_body.py` | Thử thay ngưỡng tìm chân bằng exec trong bộ nhớ, có ghi ảnh debug |
| `probe_new_cases.py` | Khảo sát IC1/IC2 và đường căn qua golden |
| `probe_notch.py` | Khảo sát điểm so khe ở hai đầu U2 |
| `probe_pins.py` | Phân tích chân U1 trong ảnh IC2 và các nhóm hàng chân |
| `probe_roi_alignment.py` | Thử mốc ROI tĩnh và affine/homography |
| `verify_presence_regression.py` | So kết quả presence với baseline cũ, ghi báo cáo hồi quy |

Phần lớn các script trên chạy ở cấp module, có tác dụng ghi file và phụ thuộc ảnh hiện đã thiếu. Chỉ đọc chúng trong lần bàn giao. Khi chuyển môi trường, giữ bản sao lịch sử của chúng nếu cần bảo tồn toàn bộ nghiên cứu, đồng thời tạo môi trường Python mới cho máy đích.

## 6. Cấu hình, hệ tọa độ và cách cập nhật

### 6.1. `truth.json`

Root truth là danh sách 18 đối tượng gồm 16 linh kiện và 2 khung notch N1/N2. Mỗi đối tượng có `name`, `type`, `roi`.

| Trường | Ý nghĩa |
|---|---|
| `name` | Nhãn duy nhất theo vị trí, ví dụ R1/U1/DS1/N1 |
| `type` | resistor, ic, led7, button, cap, trimpot, terminal, other hoặc notch |
| `roi` | `[x,y,w,h]` theo pixel ảnh gốc đã dùng để khoanh, gốc tọa độ trên trái, x sang phải và y xuống dưới |

Truth là dữ liệu khoanh tay lịch sử của ảnh điện thoại. Nó không lưu nhãn đúng/ngược cho từng ảnh test hoặc pose robot.

### 6.2. Root `config.json`

Có `image="board.jpg"`, `image_size=[2154,2556]` và `components` gồm 16 linh kiện. Các khung notch từ truth được gắn vào IC tương ứng thay vì giữ thành linh kiện riêng.

| Trường | Ý nghĩa và cách sử dụng |
|---|---|
| `image` | Tên/đường dẫn mô tả ảnh mẫu. Các CLI gốc vẫn nhận ref qua tham số vị trí, không tự chọn ref chỉ vì trường này tồn tại |
| `image_size` | `[width,height]` của ảnh tạo cấu hình, cần kiểm tra khi chuyển hệ tọa độ |
| `components` | Danh sách linh kiện với name/type/roi |
| `notch_roi` | Khung nhỏ chứa dấu bán nguyệt, cùng hệ tọa độ với roi |
| `notch_side` | top/bottom/left/right của dấu đúng trên mẫu |
| `notch_source` | manual nếu khoanh tay, estimated nếu tự dự đoán theo tỷ lệ |
| `expected_value` | Giá trị điện trở dự kiến. Root config hiện null, chưa có kiểm tra giá trị điện trở được tích hợp |
| `tolerance_side` | Vị trí vạch dung sai nếu có. Hiện null, chưa có nhánh kiểm tra sử dụng |

`make_config.build` lấy khung notch có tâm nằm trong IC và xác định cạnh gần nhất. Nếu thiếu notch, nó có thể ước lượng và cảnh báo. Không coi một khung estimated là dữ liệu xác nhận chiều đúng.

### 6.3. Các cấu hình mới

| Cấu hình | Hệ tọa độ và mục đích |
|---|---|
| `outputs/usb_20261021/adapted/config_usb.json` | 16 ROI trên reference USB cũ xoay 90° ngược chiều kim đồng hồ, kích thước `[1080,1531]` |
| `outputs/raw_reference_20261023/config_raw.json` | 3 ROI U1/U2/DS1 trên raw mới xoay 90° thuận chiều kim đồng hồ, kích thước `[1080,1920]`, là cấu hình chiều hiện hành |
| `inspection_pipeline/config_raw.json` | 16 ROI trên cùng hệ raw mới. `reference="ffi/raw.jpg"`, `required_components` liệt kê đủ nhãn. ROI 13 linh kiện ngoài IC/LED mới là thử nghiệm, chưa kiểm chứng bằng mẫu thiếu thật |
| `ffi/test/prepared/config_raw.json` | Bản sinh từ lần chạy cũ, thiếu cờ fallback U1 hiện hành. Không chọn làm nguồn chuẩn mới |
| Các config trong `four_recheck`, `u2_shape_run` | Snapshot theo từng giai đoạn. Có thể thiếu các cờ mới mặc dù tên đều là config_raw |

Các trường bổ sung `orientation_marker="notch_gradient"`, `notch_edge_fallback=true` cho U1 và `notch_shape_fallback=true` cho U2 quyết định nhánh xử lý. `note` chỉ mô tả. Pipeline dùng `reference` tương đối với ROOT và kiểm tra `required_components` để phát hiện thiếu/trùng nhãn.

ROI chiều hiện hành sau xoay thuận chiều kim đồng hồ được ghi lại dưới đây.

| Nhãn | ROI | notch_roi | Đầu đúng và nhánh |
|---|---|---|---|
| U1 | `[335,910,295,155]` | `[343,968,37,39]` | left, manual, notch_gradient, notch_edge_fallback |
| U2 | `[430,1110,150,155]` | `[490,1122,35,26]` | top, manual, notch_gradient, notch_shape_fallback |
| DS1 | `[420,515,215,310]` | Không có | DP trên ảnh đã xoay, nhận hướng từ mẫu |

Trên `ffi/raw.jpg` chưa xoay, U1 đứng giữa, dấu bán nguyệt ở phía nút nhấn, U2 nằm ngang phía bên terminal. Sau xoay CW, LED ở trên, U1 ngang có khe bên trái và U2 dọc có khe ở trên. Các bộ USB cũ xoay CCW vì bố trí gốc khác. Không trộn hai quy ước.

### 6.4. Quy trình cập nhật được giữ lại

Chỉ thay cấu hình khi có yêu cầu và có ảnh mẫu đúng đã xác nhận. Khoanh trên đúng ảnh/hệ tọa độ, lưu truth mới theo tên riêng, tạo config mới và kiểm tra preview. Giữ root truth/config lịch sử, đối chiếu ảnh gốc và chạy hồi quy sau thay đổi. Các runner raw có thể tạo lại dữ liệu dẫn xuất nhưng cập nhật một số file kết quả cùng tên.

`annotate` hỗ trợ phím 0–8 chọn loại sau khi vẽ khung, phím 8 là notch, chuột phải xóa, u hoàn tác, s lưu, q/Esc lưu và thoát, +/- phóng, f vừa màn hình. Tọa độ được quy về ảnh gốc từ tỷ lệ hiển thị.

## 7. Thuật toán và thông số thực tế

### 7.1. Tách bo và đề xuất linh kiện

`find_board` chuyển HSV, chọn màu phíp `(5,90,90)` đến `(28,255,255)`, đóng hình thái học kernel 41×41, tìm contour lớn nhất và lấy convex hull. Nếu không có hoặc diện tích dưới 15% ảnh, thử vùng màu nhạt `(0,0,100)` đến `(45,255,255)`. Fallback chỉ được nhận nếu đủ diện tích.

`find_candidates` làm việc ở bề rộng 860. Nó tách terminal xanh lá, biến trở xanh dương, vật đen/xám lớn và vùng nhỏ khác nền cục bộ Lab. Các luật kích thước/tỷ lệ tạo nhãn sơ bộ. Cách này cần hiệu chỉnh theo mẫu cụ thể và chưa được kiểm chứng tổng quát cho PCB bất kỳ.

### 7.2. Alignment

- Mask bo hạn chế ghép nhầm nền vải lặp.
- Bốn góc từ minAreaRect tạo bốn hướng 0/90/180/270. Chọn bằng score trên ảnh warp cùng cách với ảnh đầu ra.
- SIFT tối đa 5000 đặc trưng, ORB dự phòng. BFMatcher và ratio test, mặc định nhánh trực tiếp 0.75, ít nhất 20 inlier, homography với USAC_MAGSAC nếu có hoặc RANSAC. Ngưỡng reprojection trực tiếp 4 pixel ở ảnh làm việc.
- Nhánh tinh chỉnh feature dùng width 1400, ratio 0.8, ít nhất 12 inlier, reprojection 3 pixel.
- ECC là tinh chỉnh bằng hệ số tương quan tăng cường, width 500, 40 vòng, epsilon 1e-6. Chỉ giữ biến đổi khi score tăng.
- Khi caller truyền linh kiện tĩnh, `refine_with_rois` tìm NCC cục bộ rồi RANSAC với ngưỡng 18 pixel. Cần ít nhất 6 mốc, độ trải mỗi trục ít nhất 25% kích thước ảnh, diện tích biến đổi 0.7–1.4 lần và dịch góc không quá 20% cạnh dài. Nhánh này loại IC/LED khỏi mốc ROI tĩnh.
- `alignment_score` đo tương quan độ lớn gradient sau Gaussian sigma 2, chuẩn hóa width 700, ngưỡng đạt mặc định **lớn hơn 0.4**. Score không phải xác suất đúng và không bảo đảm mọi ROI khớp cục bộ.
- Nếu trực tiếp không đạt và golden đã đạt, `align_with_golden` thử nối ảnh mới→golden→ref. Loại vùng IC/LED mở rộng khỏi đặc trưng phía golden, yêu cầu inlier ratio ít nhất 0.4, độ trải mỗi trục ít nhất 0.25 và score cuối cao hơn trực tiếp, đồng thời trên 0.4.

Homography ánh xạ ảnh mới sang ref. Ma trận dùng với `warpPerspective` để tạo ảnh cùng kích thước ref. Parallax của linh kiện cao, méo ống kính và blur vẫn ảnh hưởng.

### 7.3. Presence và lỗi còn tồn tại

`nonboard_map` làm trơn sigma 1.5, chuyển Lab và dùng khoảng cách Euclid trên hai kênh a,b. Màu nền lấy bằng median của pixel HSV `(5,80,80)` đến `(28,255,255)` nằm trong mask bo. Chỉ dùng median khi có **hơn 100** pixel. Nếu ít hơn, dùng màu a,b cố định `[144,172]`. Pixel cách màu này hơn `T=12` được coi là khác nền, rồi mở hình thái học 5×5.

`valid_masks` loại phần giao với ROI linh kiện khác. Trong từng ROI hợp lệ tính tỷ lệ khác nền của ảnh mẫu và ảnh mới, rồi lấy ratio mới/mẫu. Ngưỡng thiếu mặc định 0.30, vùng nghi ngờ `[0.30,0.45)`. Khi mẫu có tỷ lệ khác nền không quá 0.05, code gán ratio=1 và thêm `note`. NCC có cửa sổ tìm rộng hơn chỉ làm chỉ số tham khảo, không quyết định thiếu.

Trên ảnh USB nhạt, bộ chọn HSV nền cũ không tìm đủ mẫu. Màu dự phòng khiến gần toàn bộ bo bị coi là khác nền. Các ROI có thể cùng ratio=1 và báo đủ dù mô hình không phân biệt được nền/linh kiện. CLI cũ còn có thể in DAT khi có note/uncertain.

`AssemblyInspector.presence` chặn khi số mẫu nền <=100 hoặc tỷ lệ nonboard trên mask >=0.95 ở ref/ảnh kiểm tra. Nó trả `PRESENCE_BACKGROUND_UNRELIABLE`. Đây là bước phát hiện dữ liệu chưa tin cậy, còn thuật toán nền bên dưới chưa được sửa.

Ngày bàn giao chạy lại với `ffi/test/my_photo-1.jpg` ghi nhận ref và inspection cùng background_samples=0, nonboard_fraction=1.0, score căn 0.816. Kết quả `UNKNOWN`, orientation bị bỏ qua đúng điều phối.

### 7.4. Orientation IC

Thân IC được tìm lại qua các hàng chân sáng. Thử độ sáng chân 140 rồi 120, mở rộng ROI 0.35/0.8/1.4 lần. Nhánh dự phòng cho phép một số chân tối/mất nhưng đối chiếu hai hàng để loại đốm ngoài lưới. Kiểm tra kích thước thân không vượt 1.35 ROI và tâm đủ gần.

Nhánh cấu hình raw chọn `notch_gradient` ưu tiên khe khoanh tay. Chuyển trục IC ngang bằng transpose để dùng chung phép tìm đầu trên/dưới. Gaussian sigma 2, Sobel ngang giảm viền socket thẳng. So ở scale 0.9/1.0/1.1. Khi xoay mẫu đạo hàm 180°, đổi dấu đạo hàm. Mẫu phải tự phân biệt hai đầu. Điểm hướng thắng ít nhất 0.8, chênh ít nhất 0.2, nếu chưa đủ thì unsure.

U2 dùng dự phòng hình học `notch_curve` khi nhánh trên unsure. Định vị thân, lấy vùng giữa tránh hàng chân, chuẩn hóa độ mạnh biên từng cột, so hỗ trợ cung bán nguyệt với cạnh thẳng ở cả hai đầu. Mẫu cần chênh bằng chứng >=0.10 và hỗ trợ cung >=0.80. Ảnh mới cần độ lớn chênh >=max(0.10, 0.5×chênh mẫu), hỗ trợ cung >=0.80. Điều kiện hình học gồm rộng thân >=40 pixel và tỷ lệ cao/rộng trong khoảng 1.3–2.5.

U1 dùng dự phòng `notch_edges`. Chuẩn hóa vị trí/kích thước thân về mẫu, giới hạn scale mỗi trục 0.75–1.33. Canny 20/60 sau Gaussian sigma 1, mẫu có >=12 pixel biên. Dùng khoảng cách biên với độ rộng Gaussian 1.5 pixel, kiểm tra độ phủ hai chiều. Điểm >=0.8, chênh >=0.2, độ phủ ngược >=0.7. Số pixel biên vùng đối chiếu phải trong 0.5–2 lần mẫu. Mẫu phải tự phân biệt hai đầu.

Các config cũ còn dùng chấm đen hoặc `body_template`. Mẫu thân được so 0/180 với NCC và highpass, yêu cầu NCC>=0.7 và chênh>=0.2, highpass>=0.55 và chênh>=0.15. Từ chối mẫu thiếu chi tiết hoặc gần đối xứng. Các ngưỡng đều là thực nghiệm trên dữ liệu dự án.

### 7.5. LED và các dạng lỗi khác

`find_dp` tìm chấm thập phân bằng HoughCircles trong ROI, Gaussian 5×5 sigma 1.5, param2 lần lượt 18/14/10, param1=80. Chỉ nhận hai góc chéo trên trái/dưới phải trong hệ ảnh đã xoay. So góc với ref để xác định 0/180. Chưa có khả năng kiểm tra mọi góc xoay tùy ý hoặc mọi mẫu LED.

Sai vị trí/sai loại hiện có dưới dạng đánh giá khung trong `annotate_and_compare.compare` với IoU mặc định 0.5 và đối chiếu nhãn type. Đây là công cụ đánh giá annotation/đề xuất trên cùng ảnh. Luồng `inspection_pipeline` chưa có bộ kết luận lỗi lắp sai loại hoặc sai vị trí tổng quát. Các trường type trong config là nhãn cung cấp sẵn, không tự chứng minh linh kiện thực tế đúng mã.

Chưa có kiểm tra trị số điện trở bằng vòng màu, OCR mã IC, kiểm tra chất lượng mối hàn, AXI/SPI/ICT hoặc đo điện được triển khai trong pipeline.

### 7.6. Live preview và ổn định

Camera được yêu cầu MJPG 1920×1080 ở 30 fps, buffer size 1 tùy backend. Kích thước nhận thực tế được lưu trong guide.json. Khởi động chờ 2 giây. Detector preview riêng resize width tối đa 640, HSV `(0,0,80)` đến `(50,200,255)`, đóng 9×9, diện tích >=15%, lấy convex hull.

Bo được chấp nhận trong guide khi tỷ lệ chiều rộng/cao 0.90–1.06, lệch tâm mỗi trục <=3% kích thước guide, ít nhất 97% khung bo nằm trong guide và rectangularity>=0.75. Khung là chữ nhật theo bố cục PCB, chưa có yêu cầu ép tỷ lệ vuông tuyệt đối.

Chất lượng crop được đo sau resize width tối đa 480, Laplacian variance>=20, phần pixel mức xám>=250 không quá20%, chênh percentile95–5>=20. Ngưỡng nét đổi bằng `--min-sharpness`.

`StabilityGate` resize crop về width320, Gaussian5×5 sigma1.2. Sai khác frame liên tiếp có trung bình<=2 và tỷ lệ pixel diff>10 không quá1%. So thêm frame mốc để bắt trôi chậm, trung bình<=3 và tỷ lệ không quá2%. Sai vị trí/chất lượng, chuyển động hoặc gap>0.25 giây làm tính lại ổn định. Thời gian phải liên tục 3–5 giây, mặc định4. Timestamp phải tăng và hữu hạn.

Các ngưỡng này đã thử headless trên pixel ảnh thật, chưa đo hiệu năng trên Pi hoặc video live. Bộ tách bo giả định PCB sáng trên nền xanh/tối hiện tại.

## 8. Hình ảnh, kết quả và nhãn

### 8.1. Dữ liệu gốc hiện có

Tất cả 13 ảnh gốc đang dùng ở `ffi/` và `ffi/test/` có kích thước 1920×1080 và giải mã được ngày bàn giao.

| Nhóm | Vai trò |
|---|---|
| `ffi/raw.jpg` | Mẫu người dùng xác nhận đủ và đúng chiều. Giữ nguyên nội dung |
| `ffi/1.jpg`, `2.jpg`, `3.jpg` | Bộ thử thay chiều, dùng raw làm chuẩn. Tên 3.jpg hiện tại không cùng nội dung 3.jpg của bộ USB cũ |
| `ffi/camera-manual.jpg` | Ảnh webcam chụp từ Pi sau chỉnh thông số |
| `ffi/camera-negative.jpg` | Ảnh qua filter negative, chỉ đảo lại màu ở bản dẫn xuất khi so với mẫu dương |
| `ffi/test/my_photo-{1,2,3,4,7,10,13}.jpg` | 7 ảnh còn lại sau khi người dùng loại ảnh nghiêng/méo. Bộ ban đầu có15, các ảnh khác đã không còn |

Các file `ket_qua_*`, `*_debug`, `tong_hop_*`, ảnh trong prepared và outputs là dữ liệu dẫn xuất. Không dùng chúng làm ảnh đầu vào sản xuất hoặc coi các bản prepared của ảnh đã loại là mẫu gốc còn hoạt động.

Thiếu hiện tại gồm `ffi/board.jpg`, `board_ok.jpg`, `test.jpg`, `thieu_tro.png`, `IC1.jpg`, `IC2.jpg`, `board_usb_ok.jpg`, `2_1.jpg`, `2_2.jpg`, `2_3.jpg` và ảnh caro lịch sử. Cần xác minh đúng nội dung nếu khôi phục, do tên ảnh đã từng được tái sử dụng.

### 8.2. Kết quả raw và bộ mới

Kiểm thử raw/1/2/3 được chạy lại qua unittest ngày bàn giao.

| Ảnh | U1 | U2 | DS1 | Nguồn xác nhận |
|---|---|---|---|---|
| raw tự so | Đúng | Đúng | Đúng | Mẫu do người dùng xác nhận, tự so là kiểm tra nhất quán |
| 1.jpg | Đúng | Ngược | Đúng | Kết quả code/hồi quy và đối chiếu dấu trên bộ phát triển |
| 2.jpg | Ngược | Đúng | Đúng | Kết quả code/hồi quy trên bộ phát triển |
| 3.jpg | Ngược | Ngược | Ngược | Kết quả code/hồi quy trên bộ phát triển |

Bảy ảnh được chạy lại độc lập trong bộ nhớ ngày 04/11, không ghi lại kết quả cũ.

| Ảnh | U1 | U2 | LED | Score căn |
|---|---|---|---|---|
| my_photo-1.jpg | Đúng | Đúng | Đúng | 0.816 |
| my_photo-2.jpg | Đúng | Đúng | Đúng | 0.831 |
| my_photo-3.jpg | Đúng | Đúng | Đúng | 0.720 |
| my_photo-4.jpg | Đúng | Đúng | Ngược | 0.652 |
| my_photo-7.jpg | Ngược | Đúng | Đúng | 0.619 |
| my_photo-10.jpg | Đúng | Ngược | Đúng | 0.607 |
| my_photo-13.jpg | Ngược | Ngược | Ngược | 0.569 |

Các kết quả khớp `ffi/test/TONG_HOP_CHIEU.md` và ảnh tổng hợp. Bộ này đã dùng điều chỉnh phương pháp, gồm cả ảnh7. Chưa có bảng nhãn độc lập đầy đủ do người dùng cung cấp cho bộ mới, nên không công bố độ chính xác tổng quát từ bảng này.

### 8.3. Bộ USB cũ đã được người dùng xác nhận

Ảnh gốc đã thiếu nhưng ảnh xoay thực còn trong `outputs/usb_20261021/adapted/`, đủ cho bài regression. Người dùng từng xác nhận “4 ảnh chính xác hết r đấy”.

| Tên lịch sử | U1 | U2 | LED |
|---|---|---|---|
| 2_1 | Ngược | Ngược | Đúng |
| 2_2 | Đúng | Ngược | Đúng |
| 2_3 | Ngược | Đúng | Đúng |
| 3 | Ngược | Ngược | Ngược |

Test hồi quy bốn ảnh này chạy đạt ngày bàn giao. Có 12 kết luận linh kiện khớp nhãn trên bộ nhỏ đã xác nhận. Presence trong báo cáo cũ cùng thư mục từng báo đủ nhưng mắc lỗi nền, không sử dụng làm bằng chứng kiểm tra thiếu.

### 8.4. Cách đọc kết quả lịch sử

- `ffi/verification/` và `KIEM_THU.md` ghi các thí nghiệm điện thoại trước đây, bao gồm ảnh thiếu R3/R4/R5 và IC1 chỉU1 ngược, IC2 chỉU2 ngược theo người dùng. Fixtures gốc đang thiếu.
- `outputs/usb_20261021/` cấp cha chứa kết quả trước sửa tách bo. `adapted/` là bộ USB sau sửa.
- `outputs/pi_camera_20261023/` với mẫu USB cũ score0.470, U1/U2 chưa chắc. Sau đổi sang raw cùng thiết lập, các nhánh đã phát triển tiếp. Không lấy log cũ làm kết luận phiên bản mới.
- `RA_SOAT_IC.md`, `U2_KET_QUA.md`, `U1_CHUAN_HOA_KET_QUA.md` là các mốc nối tiếp. Các JSON/txt raw cấp cha, four_recheck và prepared có thể dừng ở phiên bản khác nhau. Không suy ra kết quả hiện hành chỉ từ tên thư mục/ngày.
- `outputs/pipeline_20261028_01/result.json` ghi `UNKNOWN` do nền, đã tái hiện ngày bàn giao bằng gọi hàm trong bộ nhớ.

## 9. Lịch sử lỗi, quyết định và phương án đã thử

| Vấn đề | Nguyên nhân, hướng xử lý đã thực hiện | Trạng thái |
|---|---|---|
| ROI lệch dù score toàn bo khá | Chấm ứng viên trên ảnh thu nhỏ khác cách warp cuối, parallax và mốc không đều. Chấm cùng cách warp, thêm mốc linh kiện tĩnh và RANSAC | Hồi quy ảnh hiện có đạt, góc quá nghiêng vẫn hạn chế |
| IC1/IC2 cũ căn trực tiếp thất bại | Mẫu khác điều kiện. Thêm golden bridge loại vùng IC/LED khỏi feature phía golden | Lịch sử có xác nhận, ảnh gốc hiện thiếu |
| Bỏ sót thân IC do chân tối | Ngưỡng/diện tích chân và chuỗi chân quá cứng. Thêm thử120, điều kiện theo ROI, ghép hai hàng và cho phép khoảng trống | Có hồi quy bộ hiện có |
| Mẫu thân U2 lẫn socket hoặc khác vị trí chữ | Crop quá dài/cửa sổ nhỏ, nền sáng chi phối. So phần giữa thân, nhiều scale và highpass | Giữ cho config cũ |
| Tách bo webcam sai màu | HSV vàng/cam bão hòa cao không chọn được bo nhạt. Thêm fallback diện tích/màu nhạt | Đã có hồi quy |
| U1 bị chấm tròn ghi đè hướng khe | Heuristic dot có thể nhận nhầm. Config raw chỉ định notch_gradient, không để dot ghi đè | Đã sửa cho config raw |
| U2 đảo nhưng khe sát viền đế khó khớp | NCC khe khoảng0.59–0.62 chưa đủ. Thêm so cung trừ cạnh thẳng ở hai đầu | Hồi quy phát triển đạt, cần ảnh độc lập |
| U1 ảnh7 unsure nhưng13 reverse | Điểm gradient0.768 và0.816 nằm hai bên ngưỡng0.8. Thêm chuẩn hóa thân và khoảng cách biên | Ảnh7 notch_edges0.478/0.835, độ phủ0.796, hồi quy đạt |
| Negative trông rõ hơn bằng mắt | Đảo cả mẫu và ảnh không tạo thêm chi tiết, thử NCC không cải thiện điểm. Đảo lại ảnh negative chỉ để cùng miền màu | Không dùng negative làm giải pháp mặc định |
| Dùng cung U2 cho U1 | Có thể nhầm chấm tròn ở đầu kia. Không bật fallback hình cung cho U1 | Giữ cấu hình tách nhánh theo IC |
| Chuẩn hóa góc từ hàng chân U1 | Thử trong probe không giúp ảnh7 vượt ngưỡng một cách phù hợp | Chưa chọn vào production, giữ probe |
| Khử méo bằng nền caro vải | Chưa tìm được các mẫu góc đã thử, nền bị che và chưa xác nhận chuẩn phẳng | Chưa có calibration camera |
| Ước lượng radial từ hai cạnh | Có script thử một ảnh, đánh giá trên chính cạnh dùng fit | Chưa coi là hiệu chuẩn độc lập |
| Presence USB báo đủ giả | Thiếu mẫu nền HSV, fallbackLab sai. Pipeline thêm quality guard | Thuật toán presence còn cần sửa |
| Chỉnh manual exposure gây ảnh đen | Giá trị exposure thấp không phù hợp thiết lập hiện tại. Người dùng đã thử lại auto/chỉnh sáng | Chưa có bộ thông số manual cuối cùng được đo/khóa |
| Venv Windows mất Python cũ | Runtime embedded3.11.9, pyvenv.cfg trỏ runtime trong project | Hiện chạy được trên máy này |

Các quyết định giữ lại gồm cấu hình riêng theo camera/mẫu, bảo toàn ảnh gốc, ba trạng thái kết luận, kiểm tra đủ trước chiều, giữ LED counter độc lập và chạy một bo rồi giữ kết quả. Chưa có quyết định chuyển toàn bộ sang deep learning/OCR.

## 10. Phần cứng, Pi và SCARA

### 10.1. Dữ kiện đã được người dùng cung cấp

- Raspberry Pi 5 được chọn làm nền tảng đích. Người dùng từng cân nhắc Pi4 2GB rồi quyết định giữ Pi5. Chưa xác minh RAM, OS, Python hoặc package hiện đang cài trên Pi.
- Webcam VOVOVA USB1080, USB ID `5258:4a55`, Jieli Technology USB Composite Device. Pi liệt kê `/dev/video0`, `/dev/video1`, `/dev/media3`, thiết bị chụp đã dùng là video0.
- Camera hỗ trợ MJPG1920×1080,1280×720 và các độ phân giải thấp hơn ở30/25fps theo output v4l2 người dùng gửi. 30fps là chế độ hỗ trợ, chưa có benchmark pipeline thực tế.
- Khoảng cách chụp khoảng15cm được người dùng chấp nhận. Đã thử đèn bổ sung và giảm sharpness/saturation. Ảnh mới qua Pi là dữ liệu đầu vào thực tế của các thí nghiệm.
- PCB được người dùng xác nhận dùng DC12V. Sơ đồ cấp nguồn, cực tính đầu nối, dòng và cơ cấu đóng/cắt chưa được cung cấp đầy đủ.

Thông số mặc định người dùng từng xuất từ v4l2 gồm brightness0, contrast256, saturation256, gamma20, gain4, white_balance_temperature4500, sharpness128, backlight_compensation0, power_line_frequency0, auto_exposure3. Exposure_absolute mặc định80 nhưng inactive ở auto. Đây là bản ghi mặc định lịch sử, không khẳng định cấu hình Pi hiện thời. Không có flash/torch control trong danh sách đã cung cấp.

### 10.2. Vai trò và triển khai trên Pi

Pi dự kiến thu ảnh USB, chạy xử lý, nhận cảm biến và điều phối hệ thống. Phần thu ảnh từng được người dùng chạy trên Pi rồi chuyển về PC bằng SCP. Code live/pipeline hiện có ở workspace Windows, chưa có bằng chứng xác nhận đã được chép và chạy thành công trên Pi.

Các CLI ảnh tĩnh dùng NumPy/OpenCV. `run.py --camera` cần chương trình hệ thống fswebcam. `live.py` cần OpenCV có GUI và phiên desktop/VNC của Pi. Phiên SSH không có display chưa đủ cho cửa sổ preview. Bản cài headless dành cho kiểm tra không GUI.

### 10.3. Cảm biến và băng tải

Xác nhận cuối của người dùng về phần cứng là chưa nối, làm mô phỏng trước. Chưa có model cảm biến, nguồn cấp, NPN/PNP/relay, NO/NC, mức kích hoạt, chân BCM hoặc driver motor. `SimulatedConveyor` chỉ đổi biến bool. `SimulatedSensor` dùng Enter hoặc tự trigger, tham số timeout chưa được thực thi thực sự trong lời nhắc Enter.

Live dùng phát hiện vị trí bằng ảnh để mô phỏng sự có mặt của bo, JSON ghi `sensor_mode=visual_placement`, `conveyor_control=not_connected`. Nó chưa xác nhận motor đã dừng bằng tín hiệu phần cứng.

### 10.4. Robot SCARA và tay gắp

Người dùng xác định định hướng tích hợp robot SCARA trong yêu cầu bàn giao. Không tìm thấy controller, firmware robot, driver, cấu hình tọa độ, lệnh gắp hoặc thư viện serial/Modbus/MQTT/robot SDK trong mã dự án đã đọc. Các chữ socket trong xử lý IC chỉ nói về đế IC.

Trạng thái giao tiếp Pi–SCARA, SCARA đã có sẵn hay chưa, model/bộ điều khiển, số trục và loại tay gắp đều **chưa xác minh**. Chưa có giao thức đã lựa chọn hoặc đã triển khai.

Khi người dùng yêu cầu tích hợp cần thu thập các dữ kiện còn thiếu và thiết kế tiếp những phần sau. Đây là công việc tương lai.

1. Xác nhận controller và giao thức được robot hỗ trợ, định nghĩa lệnh/ack/busy/done/error và timeout.
2. Xác định gắp tại điểm cố định có gá hay dùng tọa độ camera. Nếu theo ảnh, cần hiệu chuẩn camera–robot và hệ tọa độ làm việc cùng đơn vị, chiều trục và mặt phẳng gắp.
3. Xác nhận vị trí lấy/đặt, hướng bo, độ cao, tay gắp và vùng làm việc được phép.
4. Gắn mã chu trình/bo với kết quả để tránh dùng kết quả cũ. Chờ xác nhận gắp/đặt xong rồi mới nhận bo tiếp theo.
5. Thử cơ cấu và giao tiếp theo quy trình phần cứng đã xác nhận trước khi nối quyết định PASS/FAIL vào thao tác phân loại.

Hiện JSON phân tích có status, stages và errors có thể làm đầu vào thiết kế giao tiếp sau này. Chưa có hợp đồng giao tiếp robot ổn định hoặc giao dịch điều khiển bảo đảm khi retry.

## 11. Module kiểm tra LED đếm số

Đã có thuật toán đọc bảy thanh với ảnh dựng đứng, ROI chỉ ôm các thanh và loại DP/vỏ. Crop chuẩn hóa100×160. Cần ảnh LED tắt và LED thực sự sáng số8 cùng bố trí/kích thước. Chênh mức sáng từng thanh ít nhất15/255. Cấu hình chứa version, rotation_cw, frame_size, roi, off_levels, on_levels, min_gap, segment_order và sources.

Chuẩn hóa thanh về mức tắt/bật, ngưỡng0.5, vùng mơ hồ0.35–0.65 thành unknown. Giá trị ngoài khoảng chuẩn hóa -0.5–1.5 cũng chưa đọc được. Các tổ hợp sai kéo dài được xử lý unknown vì chưa đủ cơ sở phân biệt lỗi mạch với ảnh/PWM.

Theo dõi yêu cầu thấy `0→1→…→9→0`. Mặc định0.5giây/số, dung sai±50%, ít nhất3frame và0.06giây ổn định. Gap>0.2giây hoặc không đọc được sau bắt đầu quá0.25giây thànhUNKNOWN. Chờ số0 tối đa3giây, tổng quan sát12giây. Video dùng frame_index/nominal_fps nên cần CFR. Webcam dùng monotonic sau read. Buffer/PWM chưa được đo.

Đã thử logic bằng chuỗi nhãn và vector độ sáng. Chưa có ảnh tắt/số8 thật để hiệu chuẩn, video đếm hoặc xác nhận đọc số live trên Pi. Mặt LED trắng chưa cấp nguồn không được dùng thay ảnh sáng số8. Cấu hình ROI/góc xoay của module này phải chọn riêng theo ảnh hiệu chuẩn.

## 12. Môi trường, cách cài và cách chạy

### 12.1. Môi trường Windows đã xác minh

| Thành phần | Giá trị ngày bàn giao |
|---|---|
| Python | 3.11.9, 64bit AMD64, `.venv\Scripts\python.exe` |
| NumPy | 2.4.6 |
| OpenCV package | opencv-python5.0.0.93, `cv2.__version__=5.0.0` |
| GUI build | WIN32UI |
| Công cụ package | pip24.0, setuptools65.5.0 |
| pip check | No broken requirements found |
| Framework ứng dụng | Script Python và package nội bộ, chưa có web framework/service |
| requirements.txt | numpy và opencv-python-headless, chưa pin phiên bản |

requirements hiện mô tả đường headless trong khi môi trường Windows đang cài bản GUI. Muốn preview/annotation cần chọn một bản OpenCV hỗ trợ GUI. Các ví dụ cài dưới đây là hướng dẫn cho môi trường mới, chưa được thực hiện cài lại trong lần bàn giao.

### 12.2. Cài máy Windows mới

Giữ project và dữ liệu, tạo venv mới bằng Python phù hợp. Không chạy lệnh tạo môi trường đè lên `.venv` đang chứa script lịch sử.

```powershell
py -3.11 -m venv .venv_new
.\.venv_new\Scripts\python.exe -m pip install numpy opencv-python
.\.venv_new\Scripts\python.exe -B -m unittest discover -s tests -v
```

Với môi trường chỉ xử lý ảnh không GUI có thể dùng `pip install -r requirements.txt`. Phiên bản chưa pin nên cần chạy hồi quy và ghi lại package sau cài. Venv hiện tại dùng đường dẫn tuyệt đối tới embedded runtime, không bảo đảm portable khi di chuyển project.

### 12.3. Cài trên Pi

Một phương án cho Raspberry Pi OS có desktop là dùng gói OpenCV hệ thống. Cần xác minh OS/khả năng gói và build GUI trên Pi thực trước khi dùng.

```bash
sudo apt update
sudo apt install -y python3-venv python3-opencv python3-numpy fswebcam v4l-utils
python3 -m venv --system-site-packages .venv_pi
source .venv_pi/bin/activate
python -c "import cv2,numpy; print(cv2.__version__,numpy.__version__)"
python -B -m unittest discover -s tests -p test_raw_orientation.py -v
```

Giữ `.venv` Windows như dữ liệu sao lưu riêng khi cần, tạo `.venv_pi` trên Pi. Kiểm tra camera, quyền video, display và phiên bản OpenCV thực tế. Chưa có Docker, systemd service, bộ cài đóng gói hoặc CI được cấu hình trong project.

### 12.4. Lệnh kiểm thử và chạy hiện hành

Các lệnh dưới đây chạy từ thư mục gốc project. Lệnh có ghi kết quả được ghi rõ. Trong lần bàn giao chỉ chạy unittest, --help và phân tích trong bộ nhớ.

Kiểm thử theo nhóm đang có dữ liệu.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_raw_orientation.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_inspection_pipeline.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_live_stability.py -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_led_counter.py -v
```

Tạo lại bảng và ảnh tổng hợp của bộ test hiện có. Lệnh cập nhật ba file tổng hợp cùng tên, không sinh kết quả riêng từng ảnh.

```powershell
.\.venv\Scripts\python.exe -B outputs\raw_reference_20261023\summarize_test_folder.py --image
```

Chạy riêng chiều một ảnh prepared còn sẵn với cấu hình raw hiện hành. Chọn tên đầu ra mới mỗi lần.

```powershell
.\.venv\Scripts\python.exe -B check_orientation.py outputs\raw_reference_20261023\raw.png outputs\raw_reference_20261023\u2_shape_run\1_input.png --config outputs\raw_reference_20261023\config_raw.json --out outputs\orientation_lan_moi\anh_1.png
```

CLI trên nhận ảnh đã xoay. Muốn tái tạo raw/1/2/3 và cập nhật `ffi/ket_qua_[123]_chieu.*` theo yêu cầu người dùng thì dùng runner sau.

```powershell
.\.venv\Scripts\python.exe -B outputs\raw_reference_20261023\run_123.py
```

Chu trình mô phỏng một bo bằng ảnh thật, tạo thư mục kết quả mới. Hiện dự kiến UNKNOWN vì mô hình nền đã mô tả.

```powershell
.\.venv\Scripts\python.exe -B inspection_pipeline\run.py --image ffi\test\my_photo-1.jpg --auto-trigger --settle 0 --out outputs\chu_trinh_lan_moi
```

Bỏ `--auto-trigger` để nhấn Enter giả lập cảm biến, `--settle` mặc định3giây. Script từ chối output directory đã có. Kết quả gồm result.json/result.png, thêm capture.jpg khi chụp bằng fswebcam. `run.py` dự định exit0/1/2 tương ứngPASS/FAIL/UNKNOWN, cần đọc JSON để quyết định trạng thái.

Chế độ live trên desktop/VNC Pi sau khi chép project và chuẩn bị môi trường GUI. Đóng ứng dụng khác đang giữ camera.

```bash
python -B inspection_pipeline/live.py --camera /dev/video0 --stable-seconds 4 --select-guide --out outputs/live_lan_moi
```

Vẽ khung sát toàn bộ bo rồi Enter. Q/Esc kết thúc. Có thể nhập `--guide X Y W H`. Output gồm guide.json, capture.png, result.json và result.png nếu phân tích hoàn tất. Chương trình giữ preview sau kết quả và chưa tự nhận bo tiếp theo.

### 12.5. Camera và chuyển file

Các lệnh Pi sau là thao tác đã trao đổi với người dùng, chưa chạy trên Pi trong lần bàn giao.

```bash
v4l2-ctl -d /dev/video0 --list-formats-ext
v4l2-ctl -d /dev/video0 --list-ctrls-menus
guvcview -d /dev/video0
```

Chụp riêng bằng fswebcam khi đã đóng preview đang dùng camera.

```bash
fswebcam -d /dev/video0 -p MJPEG -r 1920x1080 --fps 30 -D 2 -S 30 -F 1 --no-banner --jpeg 95 /home/<pi-user>/pcb_test_01.jpg
```

Chuyển nhiều ảnh về Downloads bằng PowerShell. Thay `<pi-user>` và `<pi-ip>` bằng thông tin máy đang dùng. Thông tin đăng nhập và khóa SSH không được chép vào tài liệu.

```powershell
scp '<pi-user>@<pi-ip>:/home/<pi-user>/my_photo-*.jpg' "$env:USERPROFILE\Downloads"
```

## 13. Kết quả kiểm thử ngày bàn giao

Lệnh đã chạy thực tế.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Unittest báo `Ran 40 tests in 37.361s`, `FAILED (errors=1, skipped=2)`. Phân biệt số test chạy với số phương thức được định nghĩa.

| Nhóm | Kết quả | Phạm vi được chứng minh |
|---|---|---|
| test_inspection_pipeline.py | 7/7 đạt | Trình tự, gating presence trước orientation, giữ dừng, timeout driver giả, lỗi camera giả |
| test_live_stability.py | 6/6 đạt | Bộ đếm ổn định, đặt bo/chất lượng/gap/drift trên dữ liệu ảnh thật, chưa phải camera live |
| test_led_counter.py | 18 đạt, 2 skip | Chuỗi nhãn thời gian và vector thanh. Hai bài ảnh thật skip vì thiếu board_usb_ok.jpg |
| test_raw_orientation.py | 7/7 đạt | Raw/1/2/3, U1 bảy ảnh mới, từ chối marker/ROI không đủ và hồi quy bốn ảnh USB cũ |
| test_orientation.py | Lỗi setUpClass | Thiếu ffi/board.jpg. 14 phương thức của nhóm này chưa được chạy |

Tổng cộng38 bài đạt và2 bỏ qua trong40 bài thực sự chạy, cộng1 lỗi khởi tạo nhóm lịch sử. Có54 phương thức test định nghĩa trong5module, nhưng không được báo thành54 test đã chạy đạt.

Kiểm tra bổ sung đã hoàn thành gồm AST46file, parse77JSON, giải mã314ảnh, pipcheck, --help của8CLI và phân tích đủ3linh kiện trên7ảnh trong bộ nhớ. Kiểm tra `inspect_assembly` trên my_photo-1 tái hiệnUNKNOWN đúng lỗi nền. Chưa chạy một chu trình camera/GPIO/robot thật hoặc một bài kiểm tra LED sáng thật.

Các bài hồi quy thuật toán dùng lại tập phát triển. Để đánh giá độ chính xác cần tập ảnh độc lập có nhãn thực tế, gồm ảnh lỗi thật, biến đổi ánh sáng và vị trí trong phạm vi vận hành.

## 14. Git và các file mới chỉnh gần đây

`git status --short --branch` và `git log -5 --oneline` cùng trả `fatal: not a git repository (or any of the parent directories): .git`. Tìm trong workspace không thấy `.git` lồng. Chưa xác minh được branch, commit gần nhất, remote hoặc diff chưa commit. Có thể tồn tại bản kho khác ngoài workspace, chưa được cung cấp. Có `.gitignore` nhưng file này không tạo kho Git.

Các file mới nhất theo mtime trước bàn giao là nhóm `inspection_pipeline/live.py`, `stability.py`, `engine.py`, `run.py`, config_raw và tests tương ứng ngày28/10. Nhóm orientation/fallback/raw runners/test gần nhất ngày23/10, core align/presence ngày09/10, locate ngày21/10. Mtime chỉ là dấu thời gian file, không thay thế lịch sử commit.

Công việc kỹ thuật cuối trước phần viết báo cáo là thêm live preview, khung đặt bo, kiểm tra ổn định3–5giây và gọi chu trình một lần. Trong các lượt trao đổi gần đây người dùng tập trung viết báo cáo chương2/3, công thức cơ bản, thuật ngữ, trích dẫn và hình minh họa. Chưa có yêu cầu hoàn thiện presence sau đó trước lần bàn giao này.

## 15. Những giới hạn cần theo dõi khi phát triển tiếp

1. Presence là chặn chính của luồng tích hợp. Cần mô hình nền phù hợp và ảnh thiếu thật cùng camera, không ép vượt quality guard.
2. Góc chụp, vị trí bo, ánh sáng, độ nét và socket ảnh hưởng marker. Người dùng đã loại ảnh méo nên dữ liệu còn lại thiên về điều kiện thuận lợi.
3. Root/config snapshots có các hệ tọa độ khác nhau. Chưa có trình quản lý profile camera thống nhất.
4. GUI/thu camera trên Pi chưa được chạy xác nhận trong lượt này. Các lệnh yêu cầu FPS, độ phân giải và buffersize phụ thuộc driver.
5. Nhánh live chưa validate đầy đủ bounds ROI như run.py. Dữ liệu config hiện có hợp lệ, đầu vào config bất thường chưa được kiểm thử toàn diện.
6. Lỗi worker ở live trước khi ghi kết quả, lỗi ghi JSON hoặc mất camera có thể kết thúc chương trình mà chưa có result.json cuối cùng. Chưa có kiểm thử hoàn tất giao dịch lưu file/khôi phục sau gián đoạn.
7. SimulatedSensor nhận timeout nhưng input Enter chờ không áp timeout thực. Chưa có logic chống kích lặp khi sensor giữ mức.
8. Một chu trình rồi giữ, chưa có nhận bo rời/trở lại, reset cho bo tiếp theo, lưu định danh duy nhất hoặc đồng bộ robot.
9. Một số CLI sinh đầu ra cố định và runner cập nhật kết quả cũ. Cần chọn đường output mới khi thử nhằm giữ dữ liệu so sánh.
10. Thiếu fixtures cũ làm full test suite hiện không xanh. Cần khôi phục đúng ảnh hoặc quyết định chính sách skip/fixture sau khi được yêu cầu phát triển, không sửa trong bàn giao.
11. README LED và tài liệu cũ có thông tin số lượng/độ phân giải theo mốc cũ. Dùng bảng trạng thái và kết quả ngày bàn giao làm ưu tiên.
12. Chưa benchmark trên Pi5, kiểm tra độ trễ, nhiệt, tỉ lệ bỏ frame hoặc hiệu năng khi robot/camera cùng hoạt động.

## 16. Công việc ưu tiên và các bước tiếp quản

### 16.1. P0 — Nắm baseline và bảo toàn dữ liệu

1. Đọc AGENTS và tài liệu này, xác định đúng máy/project, kiểm tra ảnh/config và môi trường. So hash nếu dữ liệu đã di chuyển.
2. Chạy bốn nhóm test có dữ liệu và ghi nhận nhóm lịch sử bị chặn. Phân biệt ảnh gốc với ảnh kết quả và snapshot.
3. Giữ `.venv` lịch sử khi sao lưu toàn bộ, tạo venv riêng cho máy đích. Nếu cùng máy chỉ đổi tài khoản, workspace có thể đã tồn tại nhưng quyền đọc/công cụ cần kiểm tra lại.

### 16.2. P1 — Hoàn thiện kiểm tra đủ/thiếu

1. Thu thập ảnh USB có nhãn rõ, gồm đầy đủ, thiếu từng điện trở, thiếu IC và trường hợp còn socket. Giữ cùng camera/đèn/bố trí mẫu.
2. Tái hiện `nonboard_map` và ratio giả1.0. Thiết kế lấy mẫu nền từ vùng bo hợp lệ có loại linh kiện/bóng/lóa, đánh giá chất lượng nền.
3. Đối chiếu các ROI full-board thử nghiệm, xác minh cửa sổ từng linh kiện. Giữ trạng thái unknown khi chưa đủ thông tin.
4. Kiểm tra lại tổng kết presence cũ có note/uncertain, chạy hồi quy chiều và alignment để xác nhận ảnh hưởng.

### 16.3. P2 — Kiểm chứng live trên Pi5

1. Xác minh OS, Python/OpenCVGUI, camera mode, ánh sáng và vị trí tương ứng raw.
2. Chạy live bằng sensor hình ảnh mô phỏng, quan sát đếm ổn định, chụp frame không overlay và giữ kết quả. Đo FPS thu thực, gap và thời gian phân tích.
3. Thử bo dịch/ra khung, ánh sáng đổi, mất camera và lỗi output. Điều chỉnh ngưỡng bằng dữ liệu thật theo yêu cầu tiếp theo.

### 16.4. P3 — Cảm biến/băng tải và SCARA

1. Nhận model cảm biến/driver, sơ đồ điện, mức tín hiệu, nguồn và GPIO. Thống nhất BCM/physical pin.
2. Bổ sung driver phần cứng theo interface có sẵn, xác nhận dừng trước chụp và xử lý timeout/reset.
3. Nhận thông số robot/controller và thiết kế giao tiếp/handshake, vị trí gắp/đặt, hiệu chuẩn nếu cần tọa độ ảnh.
4. Gắn mã bo–kết quả–lệnh gắp, chỉ chuyển chu trình khi có xác nhận phù hợp.

### 16.5. P4 — Chức năng LED và đánh giá độc lập

Chỉ kích hoạt LED counter khi người dùng yêu cầu. Cần ảnh tắt/số8, video0–9 thật và hiệu chuẩn riêng. Xác nhận cơ cấu cấpDC12V cho PCB, timing, exposure/PWM, sau đó mới thiết kế ghép vào chu trình. Bổ sung tập độc lập, thống kê đúng/sai/chưa kết luận theo linh kiện và theo bo.

## 17. Quy tắc và sở thích của người dùng

- Trả lời tiếng Việt, giải thích rõ nguyên nhân, file thay đổi, thuật toán, lệnh chạy và kết quả đã kiểm chứng.
- Đọc code trước khi sửa, ưu tiên sửa nhỏ và giữ chức năng đang hoạt động. Không thay truth/config root tùy tiện. Không xóa/đổi tên/di chuyển hoặc ghi đè ảnh gốc.
- Không kết luận IC ngược nếu chưa có hướng chuẩn xác nhận. U1 chuẩn là khe phía nút nhấn. Không suy nhãn từ tên/thứ tự ảnh.
- Khi người dùng yêu cầu chỉ chạy chiều, chỉ thực hiện phạm vi chiều. Khi yêu cầu tổng hợp nhiều ảnh, ưu tiên bảng và ảnh tổng hợp, tránh sinh hàng loạt kết quả riêng ngoài yêu cầu.
- Camera luôn hiển thị trực tiếp khi vận hành live, có khung căn và thời gian ổn định3–5giây. Kết quả cuối được tổng hợp cho một bo, chưa tự tiến tới kiểm tra LED/chạy bo tiếp theo.
- Người dùng đã mua webcam và chọn Pi5. Tiếp tục từ phần cứng đã chọn khi không có yêu cầu thay đổi.
- Người dùng muốn báo cáo cơ sở lý thuyết dễ hiểu, thuật ngữ như ROI/ECC có giải thích ngắn tại lần xuất hiện đầu, công thức vừa đủ và nguồn tham khảo đầy đủ.
- Các mục lý thuyết xác định đạt/lỗi và phân loại cần trình bày khái quát các phương pháp nhà máy, còn phần thiết kế mới mô tả project. Phân biệt các công nghệ công nghiệp được giới thiệu với tính năng thật trong source.
- Trong bàn giao này chỉ tạo tài liệu, không sửa lỗi/source, không commit/push hoặc đưa bí mật vào tài liệu. Các hạn chế đã ghi là công việc tương lai cần theo yêu cầu tiếp theo.

## 18. Ngữ cảnh viết báo cáo và tài liệu tham khảo

Đã soạn trong chat các mục2.4 về thu ảnh/tiền xử lý/ROI/căn chỉnh/so mẫu và2.5 về kiểm tra/phân loại. Mục3.5 từng đề cập lựa chọn camera/chiếu sáng/bố trí/thu ảnh/xử lý kết quả và giao tiếpPC–Pi. Chưa tìm thấy file Word/PDF báo cáo trong project hiện có, nên nội dung chat chưa thể coi đã được cập nhật vào một báo cáo hoàn chỉnh.

Công thức đã đề xuất gồm tỷ lệ diện tích khác nền `f=A_khác_nền/A_ROI`, ratio kiểm tra/mẫu `r=f_test/f_ref`, chênh điểm hai chiều `deltaS=S0-S180` và tỷ lệ kết luận đúng ở chương thực nghiệm. Công thức chênh điểm chỉ mô tả một phần quyết định, code có kiểm tra điểm tuyệt đối, chất lượng mẫu và các điều kiện riêng từng nhánh. Tỷ lệ đúng cần mẫu có nhãn, ghi rõ cách tính unknown và đơn vị theo bo/linh kiện.

Nguồn sau đã được trao đổi/tra cứu ở các lượt viết báo cáo trước. Lần bàn giao không truy cập lại toàn bộ URL. Chúng giải thích cơ sở phương pháp, chưa chứng minh source được sao chép nguyên từ một tài liệu cụ thể.

| Nội dung | Tài liệu |
|---|---|
| Thu nhận ảnh | Torralba, Isola, Freeman, Foundations of Computer Vision,2024. https://visionbook.mit.edu/imaging.html |
| Gaussian | OpenCV Image Smoothing. https://docs.opencv.org/4.13.0/d4/d13/tutorial_py_filtering.html |
| HSV | OpenCV Changing Colorspaces. https://docs.opencv.org/4.13.0/df/d9d/tutorial_py_colorspaces.html |
| Hình thái học | https://docs.opencv.org/4.13.0/d9/d61/tutorial_py_morphological_ops.html |
| SIFT | Lowe,2004, Distinctive Image Features from Scale-Invariant Keypoints, IJCV60(2),91–110, DOI10.1023/B:VISI.0000029664.99615.94. https://www.cs.ubc.ca/~lowe/papers/ijcv04.pdf |
| Homography | https://docs.opencv.org/4.13.0/d1/de0/tutorial_py_feature_homography.html |
| ECC | Evangelidis và Psarakis,2008, Parametric Image Alignment Using Enhanced Correlation Coefficient Maximization, TPAMI30(10),1858–1865, DOI10.1109/TPAMI.2008.113 |
| So khớp mẫu | https://docs.opencv.org/4.13.0/d4/dc6/tutorial_py_template_matching.html |
| Canny | https://docs.opencv.org/4.13.0/da/d22/tutorial_py_canny.html |
| Khoảng cách biên | https://docs.opencv.org/4.13.0/d2/dbd/tutorial_distance_transform.html |
| Tổng quan kiểm tra PCB | Moganti,Ercal,Dagli,Tsunekawa,1996, Automatic PCB Inspection Algorithms—A Survey, CVIU63(2),287–313, DOI10.1006/cviu.1996.0020 |
| AOI/SPI/AXI | https://automation.omron.com/en/us/products/category/automated-inspection |
| ICT/chức năng | https://www.keysight.com/mx/en/products/in-circuit-test-for-manufacturing.html |
| Dữ liệu kiểm tra dây chuyền | https://www.omron.com/global/en/technology/omrontechnics/vol54/009.html |
| Webcam Pi | https://www.raspberrypi.com/documentation/accessories/camera-software.html#use-a-usb-webcam |

Hình ưu tiên đã thống nhất trong chat gồm bố trí camera/đèn/PCB, trước–sauGaussian, PCB cóROI, trước–saucăn chỉnh, đủ/thiếu và đúng/ngượcIC. Ảnh minh họa nhà máy dùng AOI/AXI/ICT và sơ đồ dây chuyền từ nguồn gốc. Hình tác giả xử lý từ ảnh dự án ghi Tác giả thực hiện, hình bên ngoài ghi tên tài liệu/nguồn và ngày truy cập thực tế.

## 19. Nội dung khởi động cho tài khoản mới

> Hãy đọc AGENTS.md và CODEX_HANDOFF.md trong gốc project. Đây là dự án Python/OpenCV kiểm tra một mẫu PCB, dùng Pi5 và webcam USB1080p30fps. Mẫu đúng hiện hành là ffi/raw.jpg, U1 có khe hướng về nút nhấn. Kiểm tra chiều có hồi quy đang đạt trên dữ liệu hiện có. Presence còn lỗi nền ảnhUSB và pipeline trảUNKNOWN khi không tin cậy. Live preview/chờ ổn định đã viết nhưng chưa kiểm chứng camera thật trênPi. Cảm biến/băng tải vẫn mô phỏng, SCARA là định hướng chưa có mã điều khiển. PCB dùngDC12V theo xác nhận của tôi. Giữ moduleLEDcounter riêng, bảo vệ ảnh gốc và cấu hình root. Hãy nắm baseline rồi tiếp tục theo yêu cầu tiếp theo, báo rõ phần đã kiểm thử và phần chưa xác minh.

## 20. Phụ lục kiểm kê và dấu vết xác minh

Phụ lục tiếp theo được lập từ cây file hiện tại. Danh sách hàm/import được lấy bằng AST để hỗ trợ tìm mã. Danh sách dữ liệu ghi nhận sự tồn tại, kích thước và kiểm tra định dạng đã nêu ở mục2, không khẳng định mọi thí nghiệm sinh ra chúng đã được chạy lại.

### 20.1. Danh mục hàm và import của 46 file Python

Đường dẫn tương đối với gốc project. Số dòng giúp định vị tại thời điểm bàn giao. Danh sách gồm hàm cấp module và phương thức của lớp cấp module.

#### .venv/align_before_golden_fix.py

Hàm/lớp `board_mask@21`, `prep_gray@33`, `detect@37`, `_align_features_only@52`, `alignment_score@106`, `board_quad@126`, `coarse_candidates@139`, `warp_small@149`, `refine_with_features@156`, `refine_ecc@180`, `align_to_reference@206`, `draw_check@260`.

Import cấp module `sys`, `json`, `argparse`, `cv2`, `numpy`, `locate_components`.

#### .venv/check_caro_target.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `pathlib`, `hashlib`, `json`, `time`, `cv2`, `numpy`.

#### .venv/inspect_pcb.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `json`, `pathlib`, `cv2`, `check_orientation`, `align`, `check_presence`.

#### .venv/orientation_before_golden_fix.py

Hàm/lớp `find_dp@27`, `check_led@45`, `_locate_body_h@59`, `_locate_once@137`, `locate_body@157`, `_dot_blob@175`, `_dot_side@196`, `body_interior@209`, `_prep@218`, `_body_patch@222`, `_best_ncc@227`, `_notch_scores@233`, `check_notch@264`, `check_ic@324`, `load_components@386`, `inspect_orientation@392`.

Import cấp module `sys`, `json`, `argparse`, `pathlib`, `cv2`, `numpy`, `align`.

#### .venv/presence_before_golden_fix.py

Hàm/lớp `roi_score@23`, `prep@46`, `nonboard_map@51`, `valid_masks@62`, `check_presence@81`, `draw_result@107`, `load_components@126`.

Import cấp module `sys`, `json`, `argparse`, `cv2`, `numpy`, `align`.

#### .venv/probe_alignment.py

Hàm/lớp `quad@15`.

Import cấp module `json`, `pathlib`, `cv2`, `numpy`, `align`, `locate_components`, `check_presence`, `check_orientation`.

#### .venv/probe_body_template.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `pathlib`, `cv2`, `numpy`, `check_orientation`, `align`.

#### .venv/probe_distortion.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `cv2`, `numpy`, `pathlib`.

#### .venv/probe_flexible_template.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `cv2`, `numpy`, `check_orientation`, `align`.

#### .venv/probe_ic_body.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `inspect`, `pathlib`, `cv2`, `check_orientation`, `align`.

#### .venv/probe_new_cases.py

Hàm/lớp `quad@14`.

Import cấp module `json`, `pathlib`, `cv2`, `numpy`, `align`, `locate_components`, `check_orientation`.

#### .venv/probe_notch.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `cv2`, `json`, `numpy`, `align`, `check_orientation`.

#### .venv/probe_pins.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `json`, `cv2`, `numpy`, `align`, `check_orientation`.

#### .venv/probe_roi_alignment.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `json`, `pathlib`, `cv2`, `numpy`, `align`, `check_presence`, `check_orientation`.

#### .venv/verify_presence_regression.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `json`, `pathlib`, `cv2`, `align`, `check_presence`.

#### align.py

Hàm/lớp `board_mask@21`, `prep_gray@33`, `detect@37`, `_align_features_only@57`, `alignment_score@115`, `board_quad@135`, `coarse_candidates@148`, `warp_small@158`, `refine_with_features@165`, `refine_ecc@189`, `refine_with_rois@215`, `align_to_reference@267`, `align_with_golden@334`, `draw_check@375`.

Import cấp module `sys`, `json`, `argparse`, `cv2`, `numpy`, `locate_components`.

#### annotate_and_compare.py

Hàm/lớp `Annotator@30`, `Annotator.__init__@31`, `Annotator.fit_scale@38`, `Annotator.to_img@50`, `Annotator.render@53`, `Annotator.on_mouse@74`, `Annotator.add_item@98`, `Annotator.save@107`, `Annotator.run@111`, `iou@141`, `match@150`, `compare@167`.

Import cấp module `sys`, `json`, `argparse`, `cv2`, `numpy`.

#### check_orientation.py

Hàm/lớp `find_dp@30`, `check_led@48`, `_locate_body_h@62`, `_locate_once@154`, `locate_body@174`, `_dot_blob@194`, `_dot_side@215`, `body_interior@228`, `_prep@237`, `_body_patch@241`, `_best_ncc@246`, `check_body_template@252`, `_notch_scores@306`, `check_notch@340`, `_end_curvature@407`, `check_notch_curvature@461`, `_notch_edge_scores@496`, `check_normalized_notch_edges@539`, `check_ic@595`, `load_components@670`, `inspect_orientation@676`, `orientation_summary@694`.

Import cấp module `sys`, `json`, `argparse`, `pathlib`, `cv2`, `numpy`, `align`.

#### check_presence.py

Hàm/lớp `roi_score@24`, `prep@47`, `nonboard_map@52`, `valid_masks@63`, `check_presence@82`, `draw_result@108`, `load_components@127`.

Import cấp module `sys`, `json`, `argparse`, `pathlib`, `cv2`, `numpy`, `align`.

#### inspection_pipeline/__init__.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module không có.

#### inspection_pipeline/engine.py

Hàm/lớp `StageResult@7`, `inspect_assembly@13`, `run_cycle@44`.

Import cấp module `dataclasses`, `time`.

#### inspection_pipeline/live.py

Hàm/lớp `analyze@18`, `main@37`.

Import cấp module `argparse`, `concurrent.futures`, `json`, `pathlib`, `sys`, `time`, `cv2`, `inspection_pipeline.run`, `inspection_pipeline.engine`, `inspection_pipeline.stability`.

#### inspection_pipeline/run.py

Hàm/lớp `SimulatedConveyor@19`, `SimulatedConveyor.__init__@20`, `SimulatedConveyor.start@23`, `SimulatedConveyor.stop@26`, `SimulatedSensor@30`, `SimulatedSensor.__init__@31`, `SimulatedSensor.wait_for_board@34`, `AssemblyInspector@40`, `AssemblyInspector.__init__@41`, `AssemblyInspector.presence@50`, `AssemblyInspector.orientation@82`, `AssemblyInspector.visualization@91`, `main@109`.

Import cấp module `argparse`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`, `numpy`, `align`, `check_presence`, `check_orientation`, `inspection_pipeline.engine`.

#### inspection_pipeline/stability.py

Hàm/lớp `live_board_box@7`, `StabilityGate@29`, `StabilityGate.__init__@30`, `StabilityGate.reset@39`, `StabilityGate.difference@46`, `StabilityGate.update@50`, `board_in_guide@83`, `frame_quality@98`.

Import cấp module `math`, `cv2`, `numpy`.

#### led_counter/__init__.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module không có.

#### led_counter/check_led_counter.py

Hàm/lớp `rotate@38`, `segment_levels@42`, `calibration@56`, `validate_config@71`, `decode_levels@92`, `SequenceTracker@106`, `SequenceTracker.__init__@108`, `SequenceTracker.finish@121`, `SequenceTracker.update@126`, `read_image@188`, `select_roi@195`, `calibrate@204`, `check@217`, `positive@306`, `main@313`.

Import cấp module `argparse`, `datetime`, `json`, `math`, `pathlib`, `time`, `cv2`, `numpy`.

#### locate_components.py

Hàm/lớp `find_board@11`, `boxes_from@42`, `overlap_frac@52`, `find_candidates@58`, `add_notch_roi@136`, `merge_overlaps@150`, `guess_type@173`, `draw@192`, `manual@207`.

Import cấp module `sys`, `json`, `cv2`, `numpy`.

#### make_config.py

Hàm/lớp `add_notch_roi@18`, `iou@31`, `center_inside@38`, `side_of@43`, `build@52`, `preview@101`.

Import cấp module `sys`, `json`, `argparse`, `cv2`, `numpy`.

#### outputs/pi_camera_20261023/run_check.py

Hàm/lớp `main@15`.

Import cấp module `ast`, `hashlib`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`.

#### outputs/pi_negative_20261023/run_orientation.py

Hàm/lớp `main@14`.

Import cấp module `hashlib`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`.

#### outputs/raw_reference_20261023/probe_u1_edges.py

Hàm/lớp `edges@10`, `scores@14`.

Import cấp module `cv2`, `numpy`, `json`, `pathlib`, `align`.

#### outputs/raw_reference_20261023/probe_u1_edges_symmetric.py

Hàm/lớp `edges@10`, `scores@14`.

Import cấp module `cv2`, `numpy`, `json`, `pathlib`, `align`.

#### outputs/raw_reference_20261023/probe_u1_normalization.py

Hàm/lớp `angle@10`.

Import cấp module `cv2`, `numpy`, `json`, `pathlib`, `align`, `check_orientation`.

#### outputs/raw_reference_20261023/probe_u2_shape.py

Hàm/lớp không có khai báo cấp module, cần xem mã chạy trực tiếp.

Import cấp module `cv2`, `numpy`, `pathlib`, `check_orientation`.

#### outputs/raw_reference_20261023/recheck_four.py

Hàm/lớp `main@13`.

Import cấp module `hashlib`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`.

#### outputs/raw_reference_20261023/run_123.py

Hàm/lớp `main@12`.

Import cấp module `hashlib`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`.

#### outputs/raw_reference_20261023/run_orientation.py

Hàm/lớp `main@12`.

Import cấp module `hashlib`, `json`, `pathlib`, `subprocess`, `sys`, `cv2`.

#### outputs/raw_reference_20261023/run_test_folder.py

Hàm/lớp `main@17`.

Import cấp module `csv`, `hashlib`, `json`, `pathlib`, `re`, `subprocess`, `sys`, `cv2`.

#### outputs/raw_reference_20261023/summarize_test_folder.py

Hàm/lớp `main@18`.

Import cấp module `csv`, `hashlib`, `json`, `pathlib`, `re`, `sys`, `cv2`, `numpy`, `align`, `check_orientation`.

#### outputs/usb_20261021/run_tests.py

Hàm/lớp `digest@21`, `main@25`.

Import cấp module `hashlib`, `json`, `subprocess`, `sys`, `pathlib`, `cv2`.

#### tests/test_inspection_pipeline.py

Hàm/lớp `FlowTests@6`, `FlowTests.cycle@7`, `FlowTests.test_complete_assembly_cycle_and_hold@37`, `FlowTests.test_missing_stops_before_orientation@43`, `FlowTests.test_uncertain_presence_never_becomes_pass@50`, `FlowTests.test_reverse_orientation_is_final_fail@55`, `FlowTests.test_uncertain_orientation_is_not_a_failed_electrical_test@61`, `FlowTests.test_sensor_timeout_never_captures@66`, `FlowTests.test_camera_failure_stops_conveyor@72`.

Import cấp module `unittest`, `inspection_pipeline.engine`.

#### tests/test_led_counter.py

Hàm/lớp `SequenceTests@21`, `SequenceTests.feed@22`, `SequenceTests.test_complete_loop_passes@29`, `SequenceTests.test_missing_digit_fails@34`, `SequenceTests.test_wrong_order_fails@39`, `SequenceTests.test_stuck_digit_fails@43`, `SequenceTests.test_fast_clock_fails@48`, `SequenceTests.test_only_zero_to_nine_is_incomplete@53`, `SequenceTests.test_no_zero_is_not_circuit_failure@58`, `SequenceTests.test_power_on_after_one_second_of_blank_is_allowed@63`, `SequenceTests.test_never_powered_on_ends_unknown@67`, `SequenceTests.test_capture_gap_is_unknown@72`, `SequenceTests.test_blurry_or_invalid_observations_are_unknown@78`, `SequenceTests.test_one_bad_frame_does_not_create_transition@83`, `SequenceTests.test_duplicate_timestamp_rejected@91`, `SequenceTests.test_pass_is_terminal@97`, `ReaderTests@103`, `ReaderTests.setUp@104`, `ReaderTests.test_all_ten_patterns@110`, `ReaderTests.test_reflected_off_segments_are_blank@117`, `ReaderTests.test_ambiguous_and_glare_are_not_digits@122`, `ReaderTests.test_corrupt_calibration_rejected@126`, `ReaderTests.test_real_unpowered_photo_cannot_calibrate_itself_as_eight@131`, `ReaderTests.test_real_photo_roi_bounds_rejected@144`.

Import cấp module `hashlib`, `pathlib`, `unittest`, `cv2`, `numpy`, `led_counter.check_led_counter`.

#### tests/test_live_stability.py

Hàm/lớp `StabilityTests@11`, `StabilityTests.setUpClass@13`, `StabilityTests.test_fixed_real_photo_requires_four_continuous_seconds@21`, `StabilityTests.test_outside_guide_and_bad_quality_reset_timer@28`, `StabilityTests.test_frame_gap_prevents_false_stability@36`, `StabilityTests.test_accumulated_exposure_drift_resets_despite_small_pair_difference@43`, `StabilityTests.test_board_presence_is_required_and_cloth_does_not_arm@53`, `StabilityTests.test_real_board_quality_and_invalid_timestamps@60`.

Import cấp module `pathlib`, `unittest`, `cv2`, `inspection_pipeline.stability`.

#### tests/test_orientation.py

Hàm/lớp `OrientationTests@17`, `OrientationTests.setUpClass@19`, `OrientationTests.test_reference_board_all_correct_without_separate_golden@45`, `OrientationTests.test_u2_reference_works_even_when_pins_cannot_locate_body@52`, `OrientationTests.test_real_test_boards_preserve_visible_reversals_and_u2_uncertainty@58`, `OrientationTests.test_bad_alignment_never_classifies_orientation@68`, `OrientationTests.test_bad_golden_alignment_blocks_ics@75`, `OrientationTests.test_invalid_notch_roi_and_wrong_side_are_uncertain@81`, `OrientationTests.test_presence_regression_on_all_real_boards@91`, `OrientationTests.test_golden_board_all_correct@101`, `OrientationTests.test_real_u2_opposite_print_structure_matches_rotated_golden@108`, `OrientationTests.test_alignment_anchors_exclude_components_whose_orientation_changes@119`, `OrientationTests.test_blank_reference_u2_cannot_be_classified_from_printed_golden@125`, `OrientationTests.test_new_photos_match_user_confirmed_labels@131`, `OrientationTests.test_invalid_golden_cannot_rescue_failed_alignment@146`, `OrientationTests.test_summary_does_not_pass_board_with_unknown_orientation@152`.

Import cấp module `copy`, `json`, `pathlib`, `unittest`, `cv2`, `align`, `check_orientation`, `check_presence`.

#### tests/test_raw_orientation.py

Hàm/lớp `RawOrientationTests@15`, `RawOrientationTests.setUpClass@17`, `RawOrientationTests.inspect@21`, `RawOrientationTests.test_confirmed_reference_and_same_direction_photo@29`, `RawOrientationTests.test_u1_reversed_not_overridden_by_dot@37`, `RawOrientationTests.test_new_photo7_and_photo13_have_the_same_u1_direction@41`, `RawOrientationTests.test_curve_fallback_rejects_reference_with_wrong_notch_end@57`, `RawOrientationTests.test_curve_fallback_rejects_empty_board_region@62`, `RawOrientationTests.test_blank_marker_cannot_produce_a_direction@66`, `LegacyUsbRegressionTests@73`, `LegacyUsbRegressionTests.test_previously_confirmed_usb_results_unchanged@74`.

Import cấp module `json`, `pathlib`, `unittest`, `cv2`, `align`, `check_orientation`.

#### undistort_board.py

Hàm/lớp `board_boundary@15`, `straighten_points@51`, `estimate_distortion@58`, `correct_image@111`, `flatten_board@122`, `rotate@133`, `comparison@137`, `main@148`.

Import cấp module `argparse`, `hashlib`, `json`, `pathlib`, `cv2`, `numpy`.

### 20.2. Kiểm kê toàn bộ file dự án ngoài thư viện và cache

Trước bàn giao có 471 file ngoài .venv và __pycache__, gồm 31 Python, 77 JSON, 36 TXT, 11 Markdown, 44 JPG, 270 PNG, 1 CSV và .gitignore. File bàn giao này được tạo thêm sau kiểm kê.

#### .

| File | Byte |
|---|---:|
| `.gitignore` | 236 |
| `AGENTS.md` | 2475 |
| `BAN_GIAO_CODEX.md` | 24587 |
| `KIEM_THU.md` | 10860 |
| `align.py` | 19004 |
| `annotate_and_compare.py` | 11680 |
| `check_orientation.py` | 41646 |
| `check_presence.py` | 8305 |
| `config.json` | 3229 |
| `locate_components.py` | 10643 |
| `make_config.py` | 5950 |
| `requirements.txt` | 29 |
| `result.json` | 4075 |
| `result_orientation.json` | 930 |
| `rois.json` | 1961 |
| `truth.json` | 2199 |
| `undistort_board.py` | 9289 |

#### ffi

| File | Byte |
|---|---:|
| `1.jpg` | 179778 |
| `2.jpg` | 265043 |
| `3.jpg` | 190638 |
| `camera-manual.jpg` | 268726 |
| `camera-negative.jpg` | 184804 |
| `ket_qua_1_chieu.json` | 1613 |
| `ket_qua_1_chieu.png` | 1962023 |
| `ket_qua_1_chieu_debug.png` | 1262894 |
| `ket_qua_2_chieu.json` | 1232 |
| `ket_qua_2_chieu.png` | 1474244 |
| `ket_qua_2_chieu_debug.png` | 1248176 |
| `ket_qua_3_chieu.json` | 1625 |
| `ket_qua_3_chieu.png` | 2007926 |
| `ket_qua_3_chieu_debug.png` | 1297585 |
| `raw.jpg` | 275403 |

#### ffi/test

| File | Byte |
|---|---:|
| `TONG_HOP_CHIEU.md` | 901 |
| `my_photo-1.jpg` | 193089 |
| `my_photo-10.jpg` | 202055 |
| `my_photo-13.jpg` | 196062 |
| `my_photo-2.jpg` | 203885 |
| `my_photo-3.jpg` | 198049 |
| `my_photo-4.jpg` | 197221 |
| `my_photo-7.jpg` | 199331 |
| `tong_hop_chieu.csv` | 355 |
| `tong_hop_ket_qua.jpg` | 738384 |

#### ffi/test/prepared

| File | Byte |
|---|---:|
| `config_raw.json` | 986 |
| `my_photo-1.png` | 2044911 |
| `my_photo-10.png` | 2122239 |
| `my_photo-11.png` | 2201647 |
| `my_photo-12.png` | 2011645 |
| `my_photo-13.png` | 2043291 |
| `my_photo-14.png` | 2136507 |
| `my_photo-15.png` | 2160189 |
| `my_photo-2.png` | 2174052 |
| `my_photo-3.png` | 2110100 |
| `my_photo-4.png` | 2095343 |
| `my_photo-5.png` | 2132767 |
| `my_photo-6.png` | 2016474 |
| `my_photo-7.png` | 2119675 |
| `my_photo-8.png` | 2101741 |
| `my_photo-9.png` | 2000145 |
| `reference.png` | 1888002 |

#### ffi/verification/alignment_fix

| File | Byte |
|---|---:|
| `board_direct_1000.png` | 17270787 |
| `board_direct_1400.png` | 17270787 |
| `board_direct_1800.png` | 17270787 |
| `board_ok_old.png` | 14671278 |
| `board_ok_quad.png` | 13046518 |
| `board_ok_quad_features.png` | 14388600 |
| `board_ok_roi_affine.png` | 14732023 |
| `board_ok_roi_homography.png` | 14359226 |
| `board_old.png` | 17458745 |
| `board_quad.png` | 17270787 |
| `board_quad_ecc.png` | 17458745 |
| `board_quad_features.png` | 17270787 |
| `body_board_U1_100_3.png` | 671835 |
| `body_board_U1_100_5.png` | 672016 |
| `body_board_U1_120_3.png` | 672016 |
| `body_board_U1_120_5.png` | 671909 |
| `body_board_U1_140_3.png` | 671920 |
| `body_board_U1_140_5.png` | 671585 |
| `body_board_U1_80_3.png` | 676446 |
| `body_board_U1_80_5.png` | 672488 |
| `body_board_U2_100_3.png` | 366933 |
| `body_board_U2_100_5.png` | 368148 |
| `body_board_U2_120_3.png` | 369328 |
| `body_board_U2_120_5.png` | 369328 |
| `body_board_U2_140_3.png` | 369328 |
| `body_board_U2_140_5.png` | 369328 |
| `body_board_U2_80_3.png` | 368303 |
| `body_board_U2_80_5.png` | 367595 |
| `body_board_ok_U1_100_3.png` | 352744 |
| `body_board_ok_U1_100_5.png` | 352979 |
| `body_board_ok_U1_120_3.png` | 353285 |
| `body_board_ok_U1_120_5.png` | 353059 |
| `body_board_ok_U1_140_3.png` | 354877 |
| `body_board_ok_U1_140_5.png` | 354877 |
| `body_board_ok_U1_80_3.png` | 354877 |
| `body_board_ok_U1_80_5.png` | 352780 |
| `body_board_ok_U2_100_3.png` | 248904 |
| `body_board_ok_U2_100_5.png` | 248479 |
| `body_board_ok_U2_120_3.png` | 247991 |
| `body_board_ok_U2_120_5.png` | 247677 |
| `body_board_ok_U2_140_3.png` | 247692 |
| `body_board_ok_U2_140_5.png` | 247714 |
| `body_board_ok_U2_80_3.png` | 249110 |
| `body_board_ok_U2_80_5.png` | 248789 |
| `body_test_U1_100_3.png` | 261001 |
| `body_test_U1_100_5.png` | 261001 |
| `body_test_U1_120_3.png` | 260905 |
| `body_test_U1_120_5.png` | 260905 |
| `body_test_U1_140_3.png` | 260950 |
| `body_test_U1_140_5.png` | 260944 |
| `body_test_U1_80_3.png` | 261633 |
| `body_test_U1_80_5.png` | 261267 |
| `body_test_U2_100_3.png` | 216504 |
| `body_test_U2_100_5.png` | 216673 |
| `body_test_U2_120_3.png` | 214986 |
| `body_test_U2_120_5.png` | 214968 |
| `body_test_U2_140_3.png` | 214469 |
| `body_test_U2_140_5.png` | 214506 |
| `body_test_U2_80_3.png` | 215984 |
| `body_test_U2_80_5.png` | 215998 |
| `body_thieu_tro_U1_100_3.png` | 293193 |
| `body_thieu_tro_U1_100_5.png` | 293121 |
| `body_thieu_tro_U1_120_3.png` | 293005 |
| `body_thieu_tro_U1_120_5.png` | 292988 |
| `body_thieu_tro_U1_140_3.png` | 292920 |
| `body_thieu_tro_U1_140_5.png` | 292920 |
| `body_thieu_tro_U1_80_3.png` | 294244 |
| `body_thieu_tro_U1_80_5.png` | 294244 |
| `body_thieu_tro_U2_100_3.png` | 229674 |
| `body_thieu_tro_U2_100_5.png` | 229689 |
| `body_thieu_tro_U2_120_3.png` | 229463 |
| `body_thieu_tro_U2_120_5.png` | 229480 |
| `body_thieu_tro_U2_140_3.png` | 229014 |
| `body_thieu_tro_U2_140_5.png` | 228991 |
| `body_thieu_tro_U2_80_3.png` | 230059 |
| `body_thieu_tro_U2_80_5.png` | 230000 |
| `golden_right.png` | 418181 |
| `golden_step1.json` | 1732 |
| `golden_step1.png` | 6239687 |
| `golden_step1_debug.png` | 1750806 |
| `golden_step2.json` | 2200 |
| `golden_step2.png` | 6239473 |
| `golden_step2_debug.png` | 1750274 |
| `missing_step3.json` | 2033 |
| `missing_step3.png` | 5692358 |
| `missing_step3_debug.png` | 1658922 |
| `probe.json` | 88945 |
| `template_test_0.06.png` | 23931 |
| `template_test_0.1.png` | 23085 |
| `template_test_0.15.png` | 22255 |
| `template_test_0.24.png` | 19857 |
| `template_thieu_tro_0.06.png` | 24323 |
| `template_thieu_tro_0.1.png` | 23455 |
| `template_thieu_tro_0.15.png` | 22661 |
| `template_thieu_tro_0.24.png` | 20011 |
| `test_final.json` | 2001 |
| `test_final.png` | 6099679 |
| `test_final_debug.png` | 1403094 |
| `test_old.png` | 14224011 |
| `test_quad.png` | 14333428 |
| `test_quad_ecc.png` | 11116559 |
| `test_quad_features.png` | 15234457 |
| `test_roi_affine.png` | 14206331 |
| `test_roi_homography.png` | 14300846 |
| `test_step2.json` | 2250 |
| `test_step2.png` | 6101600 |
| `test_step2_debug.png` | 1646432 |
| `test_step3.json` | 2250 |
| `test_step3.png` | 6101600 |
| `test_step3_debug.png` | 1646432 |
| `thieu_tro_direct_1000.png` | 13455714 |
| `thieu_tro_direct_1800.png` | 13371347 |
| `thieu_tro_old.png` | 13482813 |
| `thieu_tro_quad.png` | 13696097 |
| `thieu_tro_quad_ecc.png` | 13599088 |
| `thieu_tro_quad_features.png` | 13417160 |
| `thieu_tro_roi_affine.png` | 13549506 |
| `thieu_tro_roi_homography.png` | 13407087 |

#### ffi/verification

| File | Byte |
|---|---:|
| `baseline.json` | 15649 |
| `board_DS1.png` | 855570 |
| `board_U1.png` | 626683 |
| `board_U2.png` | 314884 |
| `board_ok_U2_aligned.png` | 235055 |
| `board_ok_U2_roi_check.png` | 234881 |
| `board_ok_notch_sample.png` | 3466 |
| `board_ok_self.json` | 1370 |
| `board_ok_self.png` | 6719798 |
| `board_ok_self_debug.png` | 1780187 |
| `board_ok_v2_U2_roi.png` | 220620 |
| `board_ok_v2_notch_sample.png` | 3859 |
| `board_ok_v2_self.json` | 1293 |
| `board_ok_v2_self.png` | 6402324 |
| `board_ok_v2_self_debug.png` | 1708549 |
| `board_orientation.json` | 1203 |
| `board_orientation.png` | 8487267 |
| `board_orientation_debug.png` | 2286379 |
| `missing_orientation.json` | 1103 |
| `missing_orientation.png` | 5693180 |
| `missing_orientation_debug.png` | 2082059 |
| `presence_regression.json` | 13826 |
| `probe_board_bottom.png` | 19666 |
| `probe_board_top.png` | 19868 |
| `probe_test_bottom.png` | 14643 |
| `probe_test_top.png` | 14091 |
| `probe_thieu_tro_bottom.png` | 17131 |
| `probe_thieu_tro_top.png` | 16078 |
| `test_DS1.png` | 429178 |
| `test_U1.png` | 263535 |
| `test_U2.png` | 194731 |
| `test_orientation.json` | 1123 |
| `test_orientation.png` | 6053966 |
| `test_orientation_debug.png` | 2052968 |
| `test_with_board_ok.json` | 1385 |
| `test_with_board_ok.png` | 6054692 |
| `test_with_board_ok_debug.png` | 1666939 |
| `test_with_board_ok_v2.json` | 1286 |
| `test_with_board_ok_v2.png` | 6052775 |
| `test_with_board_ok_v2_debug.png` | 1612752 |
| `thieu_tro_DS1.png` | 449341 |
| `thieu_tro_U1.png` | 292976 |
| `thieu_tro_U2.png` | 201681 |

#### ffi/verification/distortion

| File | Byte |
|---|---:|
| `mask_20_100.jpg` | 226674 |
| `mask_20_120.jpg` | 226819 |
| `mask_30_100.jpg` | 226620 |
| `mask_30_120.jpg` | 226753 |
| `mask_40_110.jpg` | 226367 |
| `probe_fixed.jpg` | 1084851 |
| `probe_rectified.jpg` | 771584 |

#### ffi/verification/final

| File | Byte |
|---|---:|
| `board_ok_orientation.json` | 2200 |
| `board_ok_orientation.png` | 6227318 |
| `board_ok_orientation_debug.png` | 1320789 |
| `board_ok_presence.json` | 4313 |
| `board_ok_presence.png` | 5872912 |
| `test_orientation.json` | 2001 |
| `test_orientation.png` | 6099679 |
| `test_orientation_debug.png` | 1403094 |
| `test_presence.json` | 4324 |
| `test_presence.png` | 5779759 |
| `thieu_tro_orientation.json` | 1783 |
| `thieu_tro_orientation.png` | 5691719 |
| `thieu_tro_orientation_debug.png` | 1429292 |
| `thieu_tro_presence.json` | 4111 |
| `thieu_tro_presence.png` | 5489615 |

#### ffi/verification/new_cases

| File | Byte |
|---|---:|
| `IC1_bridge_base.jpg` | 3052742 |
| `IC1_bridge_rois.jpg` | 3049779 |
| `IC1_fixed.json` | 2136 |
| `IC1_fixed.png` | 5394005 |
| `IC1_fixed_debug.png` | 1620702 |
| `IC1_gold_sift1000_base.jpg` | 3046994 |
| `IC1_gold_sift1000_rois.jpg` | 3053644 |
| `IC1_gold_sift1400_base.jpg` | 3044813 |
| `IC1_gold_sift1400_rois.jpg` | 3051159 |
| `IC1_old_base.jpg` | 3049158 |
| `IC1_presence.json` | 4472 |
| `IC1_presence.png` | 5114979 |
| `IC1_quad_base.jpg` | 2811524 |
| `IC2_bridge_base.jpg` | 3155411 |
| `IC2_bridge_rois.jpg` | 3157855 |
| `IC2_fixed.json` | 2108 |
| `IC2_fixed.png` | 5716122 |
| `IC2_fixed_debug.png` | 1538482 |
| `IC2_gold_sift1000_base.jpg` | 3142527 |
| `IC2_gold_sift1000_rois.jpg` | 3159569 |
| `IC2_gold_sift1400_base.jpg` | 3159201 |
| `IC2_gold_sift1400_rois.jpg` | 3157254 |
| `IC2_old_base.jpg` | 3002138 |
| `IC2_presence.json` | 4442 |
| `IC2_presence.png` | 5411951 |
| `IC2_quad_base.jpg` | 2889203 |
| `IC2_without_golden.json` | 1028 |
| `IC2_without_golden.png` | 5382767 |
| `U1_pins.jpg` | 101866 |

#### inspection_pipeline

| File | Byte |
|---|---:|
| `README.md` | 9188 |
| `__init__.py` | 67 |
| `config_raw.json` | 3196 |
| `engine.py` | 3859 |
| `live.py` | 7676 |
| `run.py` | 8756 |
| `stability.py` | 4426 |

#### led_counter

| File | Byte |
|---|---:|
| `README.md` | 6409 |
| `__init__.py` | 83 |
| `check_led_counter.py` | 16906 |

#### outputs/pi_camera_20261023

| File | Byte |
|---|---:|
| `KET_QUA.md` | 2752 |
| `input_rotated.png` | 1808189 |
| `orientation.json` | 1859 |
| `orientation.png` | 1596591 |
| `orientation.txt` | 757 |
| `orientation_debug.png` | 825068 |
| `orientation_only.json` | 1859 |
| `orientation_only.png` | 1596591 |
| `orientation_only_debug.png` | 825068 |
| `presence.json` | 4075 |
| `presence.png` | 1577999 |
| `presence.txt` | 830 |
| `report.json` | 3660 |
| `run_check.py` | 1984 |

#### outputs/pi_negative_20261023

| File | Byte |
|---|---:|
| `negative_raw.txt` | 668 |
| `negative_raw_input.png` | 1945817 |
| `negative_raw_orientation.json` | 1393 |
| `negative_raw_orientation.png` | 218963 |
| `negative_restored.txt` | 817 |
| `negative_restored_input.png` | 1945704 |
| `negative_restored_orientation.json` | 1922 |
| `negative_restored_orientation.png` | 1616943 |
| `negative_restored_orientation_debug.png` | 840032 |
| `report.json` | 3524 |
| `run_orientation.py` | 1901 |

#### outputs/pipeline_20261028_01

| File | Byte |
|---|---:|
| `result.json` | 1521 |
| `result.png` | 1949409 |

#### outputs/raw_reference_20261023

| File | Byte |
|---|---:|
| `RA_SOAT_IC.md` | 3866 |
| `U1_CHUAN_HOA_KET_QUA.md` | 3852 |
| `U2_KET_QUA.md` | 3032 |
| `audit_1.png` | 1950746 |
| `audit_2.png` | 1816892 |
| `audit_3.png` | 1994372 |
| `audit_raw.png` | 1888002 |
| `camera-manual.png` | 1805050 |
| `camera-manual.txt` | 773 |
| `camera-manual_orientation.json` | 1116 |
| `camera-manual_orientation.png` | 1829144 |
| `camera-manual_orientation_debug.png` | 1244149 |
| `camera-negative.png` | 1942883 |
| `camera-negative.txt` | 769 |
| `camera-negative_orientation.json` | 1204 |
| `camera-negative_orientation.png` | 1991773 |
| `camera-negative_orientation_debug.png` | 1278482 |
| `config_raw.json` | 1030 |
| `doi_chieu_dau_hieu.jpg` | 209769 |
| `probe_u1_edges.py` | 1934 |
| `probe_u1_edges_symmetric.py` | 2250 |
| `probe_u1_normalization.py` | 1851 |
| `probe_u2_shape.py` | 1506 |
| `raw.png` | 1888002 |
| `raw.txt` | 748 |
| `raw_orientation.json` | 1151 |
| `raw_orientation.png` | 1900922 |
| `raw_orientation_debug.png` | 1232397 |
| `recheck_four.py` | 2062 |
| `report.json` | 4669 |
| `run_123.py` | 2068 |
| `run_orientation.py` | 2303 |
| `run_test_folder.py` | 4637 |
| `summarize_test_folder.py` | 3884 |
| `u1_7_vs_13.jpg` | 85829 |
| `u1_photo7_compare.jpg` | 43915 |
| `u1_reference_crop.png` | 362555 |
| `u2_audit.jpg` | 180945 |
| `u2_end_strips.jpg` | 84702 |
| `u2_reference_crop.png` | 266347 |

#### outputs/raw_reference_20261023/four_recheck

| File | Byte |
|---|---:|
| `2.txt` | 734 |
| `2_input.png` | 1805050 |
| `2_orientation.json` | 1232 |
| `2_orientation.png` | 1830079 |
| `2_orientation_debug.png` | 1248176 |
| `3.txt` | 842 |
| `3_input.png` | 1978529 |
| `3_orientation.json` | 1230 |
| `3_orientation.png` | 2007337 |
| `3_orientation_debug.png` | 1302068 |
| `camera-manual.txt` | 770 |
| `camera-manual_input.png` | 1805050 |
| `camera-manual_orientation.json` | 1232 |
| `camera-manual_orientation.png` | 1830079 |
| `camera-manual_orientation_debug.png` | 1248176 |
| `camera-negative.txt` | 766 |
| `camera-negative_input.png` | 1942883 |
| `camera-negative_orientation.json` | 1320 |
| `camera-negative_orientation.png` | 1992691 |
| `camera-negative_orientation_debug.png` | 1282014 |
| `config_raw.json` | 975 |
| `raw.txt` | 763 |
| `raw_input.png` | 1888002 |
| `raw_orientation.json` | 1209 |
| `raw_orientation.png` | 1900988 |
| `raw_orientation_debug.png` | 1235133 |
| `report.json` | 8371 |

#### outputs/raw_reference_20261023/negative_u2_test

| File | Byte |
|---|---:|
| `1_u2_comparison.png` | 464466 |
| `2_u2_comparison.png` | 448108 |
| `3_u2_comparison.png` | 485516 |
| `raw_u2_comparison.png` | 450021 |
| `report.json` | 1987 |

#### outputs/raw_reference_20261023/test_1_2_3

| File | Byte |
|---|---:|
| `1_input.png` | 1985220 |
| `2_input.png` | 1805050 |
| `3_input.png` | 1978529 |

#### outputs/raw_reference_20261023/test_2_3

| File | Byte |
|---|---:|
| `2_input.png` | 1805050 |
| `2_orientation.json` | 1116 |
| `2_orientation.png` | 1829144 |
| `2_orientation_debug.png` | 1244149 |
| `3_input.png` | 1978529 |
| `3_orientation.json` | 1173 |
| `3_orientation.png` | 2006580 |
| `3_orientation_debug.png` | 1297005 |

#### outputs/raw_reference_20261023/u2_shape_run

| File | Byte |
|---|---:|
| `1.txt` | 631 |
| `1_input.png` | 1985220 |
| `2.txt` | 620 |
| `2_input.png` | 1805050 |
| `3.txt` | 640 |
| `3_input.png` | 1978529 |
| `config_raw.json` | 1012 |
| `raw_input.png` | 1888002 |
| `report.json` | 4670 |

#### outputs/usb_20261021

| File | Byte |
|---|---:|
| `2_1_input.png` | 2353465 |
| `2_1_orientation.txt` | 151 |
| `2_1_presence.txt` | 105 |
| `2_2_input.png` | 2365361 |
| `2_2_orientation.txt` | 151 |
| `2_2_presence.txt` | 105 |
| `2_3_input.png` | 2391771 |
| `2_3_orientation.txt` | 151 |
| `2_3_presence.txt` | 105 |
| `3_input.png` | 2229898 |
| `3_orientation.txt` | 151 |
| `3_presence.txt` | 105 |
| `KET_QUA.md` | 4015 |
| `board_usb_ok_orientation.json` | 1225 |
| `board_usb_ok_orientation.png` | 1622906 |
| `board_usb_ok_orientation.txt` | 692 |
| `board_usb_ok_presence.txt` | 90 |
| `config_preview.png` | 1866388 |
| `config_usb.json` | 2779 |
| `reference.png` | 1842275 |
| `report.json` | 11128 |
| `run_tests.py` | 4306 |

#### outputs/usb_20261021/adapted

| File | Byte |
|---|---:|
| `2_1_input.png` | 2353465 |
| `2_1_orientation.json` | 1611 |
| `2_1_orientation.png` | 1851739 |
| `2_1_orientation.txt` | 714 |
| `2_1_orientation_debug.png` | 1285309 |
| `2_1_presence.json` | 4084 |
| `2_1_presence.png` | 1792407 |
| `2_1_presence.txt` | 842 |
| `2_2_input.png` | 2365361 |
| `2_2_orientation.json` | 1604 |
| `2_2_orientation.png` | 1918536 |
| `2_2_orientation.txt` | 711 |
| `2_2_orientation_debug.png` | 1232799 |
| `2_2_presence.json` | 4085 |
| `2_2_presence.png` | 1862902 |
| `2_2_presence.txt` | 842 |
| `2_3_input.png` | 2391771 |
| `2_3_orientation.json` | 1604 |
| `2_3_orientation.png` | 1961383 |
| `2_3_orientation.txt` | 710 |
| `2_3_orientation_debug.png` | 1266346 |
| `2_3_presence.json` | 4082 |
| `2_3_presence.png` | 1901725 |
| `2_3_presence.txt` | 842 |
| `3_input.png` | 2229898 |
| `3_orientation.json` | 1615 |
| `3_orientation.png` | 1844478 |
| `3_orientation.txt` | 713 |
| `3_orientation_debug.png` | 1237265 |
| `3_presence.json` | 4079 |
| `3_presence.png` | 1787354 |
| `3_presence.txt` | 838 |
| `board_usb_ok_orientation.json` | 1581 |
| `board_usb_ok_orientation.png` | 1846337 |
| `board_usb_ok_orientation.txt` | 761 |
| `board_usb_ok_orientation_debug.png` | 1254776 |
| `board_usb_ok_presence.json` | 4037 |
| `board_usb_ok_presence.png` | 1786854 |
| `board_usb_ok_presence.txt` | 860 |
| `config_preview.png` | 1866388 |
| `config_usb.json` | 2788 |
| `reference.png` | 1842275 |
| `report.json` | 54689 |
| `tong_hop_chieu.jpg` | 439046 |

#### tests

| File | Byte |
|---|---:|
| `test_inspection_pipeline.py` | 3286 |
| `test_led_counter.py` | 6166 |
| `test_live_stability.py` | 2723 |
| `test_orientation.py` | 8566 |
| `test_raw_orientation.py` | 4566 |

### 20.3. Hash mã nguồn và cấu hình/ảnh tham chiếu quan trọng

Các giá trị SHA-256 đã được đối chiếu với bộ hash lúc bắt đầu.

| File | SHA-256 |
|---|---|
| `.venv/align_before_golden_fix.py` | `4bcfc0477af1b610625e772830c63c275fe510d0c1c4bece170c42100eb371df` |
| `.venv/check_caro_target.py` | `147e8ac82ae6f5d932faff4ca25f245cfed129d4cbf80fcf84384a9ecf4b6a57` |
| `.venv/inspect_pcb.py` | `321b799d1350128e8b2835c38f4fbd0c55257e06b5c0eb00412997ae5b86fa46` |
| `.venv/orientation_before_golden_fix.py` | `5e39cf7e77f2cb4b3a23b60bf3238d9a53d9761fd1413fb511fbb9c91c29089c` |
| `.venv/presence_before_golden_fix.py` | `cffb1b24a2273d8e97ab95d3025e3de2070ea269f86c03f880e59592222d3729` |
| `.venv/probe_alignment.py` | `4432b9850ddef7d9442bae5a56f48081b36d2ba6093c1127a1e8559a891cd01e` |
| `.venv/probe_body_template.py` | `cfb212c1729773d63dd58d3f25b3d1bc3c05702366999193cd25cdfa61a61914` |
| `.venv/probe_distortion.py` | `7eaec9c7133c72d12fb19543d545aba3aae32b1c4e3546b8580e4fda79591503` |
| `.venv/probe_flexible_template.py` | `f0d8a763feba69616bcfe58fb4390af1b1569350b5744f7271a4d8cd6d9a0ce1` |
| `.venv/probe_ic_body.py` | `70d2b9deba002d4db0695162c0e7d551ae508582423a7cb698ecc4abc40fa010` |
| `.venv/probe_new_cases.py` | `6a32033e03ed7b369728616208158753c12f36a6e3168d3ec845934f9c072947` |
| `.venv/probe_notch.py` | `d5c844ea8355f46cb633fee3cbc57ee34c2eeef2fa1d2a36d41278179b34868d` |
| `.venv/probe_pins.py` | `d3520e9bac4971b7cbc737d61adb98183e7572d43251de02bf955d5c6cda3363` |
| `.venv/probe_roi_alignment.py` | `ed765df2dad0b33e613eecd5424afa1cdbc0157d06ebd9c80ef97cb6db00d75b` |
| `.venv/verify_presence_regression.py` | `0f3ed2abedfca2b20ef0cfaaa054aa3cca8c02b685e45092a91f2c48e132e99c` |
| `AGENTS.md` | `6879c2b808c2a3c73e00c0ebdbc01bf2e11a8fa4c2e08a0787adca3b92e4a0e9` |
| `align.py` | `b44da4d640fe6f80a7ca34cb07c730400e4c8178b00153136dca4c6ca5735d1c` |
| `annotate_and_compare.py` | `275bad1844978aef96a56b541976f5249729df3d60ba6bb4378ad77010fadfed` |
| `check_orientation.py` | `4d401a9a2680055d5b76b1753663e51a8488adc5d07fd4fce3a232bcaa5c3623` |
| `check_presence.py` | `2ef325b3b60530d34cce81c561f907a033b01ca881e479679c42959853c44286` |
| `config.json` | `daa1909ae4a593984c6d0e0db29ffc6ee143331778ada42d56ab69ca9d369aa9` |
| `ffi/1.jpg` | `a2c728ffcb8488c550653984e54e437b7024b56a34061d89d9e61070c573342b` |
| `ffi/2.jpg` | `b09c2b3abaf6d9b4e27017b5340804a519e258c10c9f4d24d65ed6719a646fee` |
| `ffi/3.jpg` | `c8c9059f44fb26f8602d5b61b362805b814546d35f5c145d4b100ecc5222c927` |
| `ffi/camera-manual.jpg` | `e497e316f5574d55658f4fbb1b33ae8af0dd1605c40b0914f9e723b012eee247` |
| `ffi/camera-negative.jpg` | `6e382ac791f9e99240544f93d646c6a518e2838613672034618b38419c0efe32` |
| `ffi/raw.jpg` | `461f346c7bca5edbae06a19d44e270476f95eaa71289a18b0781f6a367f6d39b` |
| `ffi/test/my_photo-1.jpg` | `6c904b3027244daa09d0453cfdf8130bfa75145904b2fa38208bff549e6ee080` |
| `ffi/test/my_photo-10.jpg` | `0068f661b0fb501d2075f42b10f6f222ee94a74637897759d747472d0a31bc75` |
| `ffi/test/my_photo-13.jpg` | `2226608e5eff2bd14928bf01475d6b4de475860587c4aecf8666ba3fbd46cf40` |
| `ffi/test/my_photo-2.jpg` | `df87891adcf936c22ac2be60d080c1310cc632ff0d4ac998b9fe56358f7ac030` |
| `ffi/test/my_photo-3.jpg` | `0bbdf4bcd5757b6ffd466f23dee9c6bdb2c3b4cf4cd0de69da0f71e516b80547` |
| `ffi/test/my_photo-4.jpg` | `6b8618fda114c1b4874a912b13c0780171c4152dfc5bfb12b911c440ac07a668` |
| `ffi/test/my_photo-7.jpg` | `227aaf7048426a43577882f945e9672663bf34b92fabe8dc2a7c6cb94f4b855d` |
| `ffi/test/prepared/config_raw.json` | `a4cd2f3844449e953074dff32dbb470db0d493200b75408b3ca1e454b1830ec6` |
| `inspection_pipeline/__init__.py` | `25c3cb27553bc3f8f80f5f14b66f0ef5ef693959259b89ce2c8bcb94f4fd479b` |
| `inspection_pipeline/config_raw.json` | `7a0679d6487791e2476ba41b30b66d42cf0e3119311b7a7ea9c808ba32f4e5a1` |
| `inspection_pipeline/engine.py` | `07db591b15401dc8763143fa383cd07fce23f1c846dbcc67afcb469528bff700` |
| `inspection_pipeline/live.py` | `15437cbbb850a8c71355f70b0ceaaa90ad8cf591d9f09b6d8d1585a624bd0b6b` |
| `inspection_pipeline/run.py` | `a5bd5876fec5c2fec40c4da74a5a47c92f6a46014a089a9c51a5796dd47ce3de` |
| `inspection_pipeline/stability.py` | `c180e4abc58c4077eaac16e6c96c6448bfa70fc8d51a67aaefb14ebe4638fea5` |
| `led_counter/__init__.py` | `f711d769c91aa6391b8aa0f3d502f3a31b7a8f80763b7c7debdcf0704ffb5e64` |
| `led_counter/check_led_counter.py` | `9bc9c063b961c4de557263c28737eccf6227f0af5f327ad2e373c2ebeb0c01be` |
| `locate_components.py` | `6b3f48e4eec35537c9011fa39450732a26786bebc5f5e0e4f4dee5e49036e869` |
| `make_config.py` | `bf9f8f722bd1db565f34f093bdf65940491be69f78869ddc119bdf11626a3ee0` |
| `outputs/pi_camera_20261023/run_check.py` | `311987e5559a52c7d7478107125802792946f0e3e2a7b6086351c9eef4f757a7` |
| `outputs/pi_negative_20261023/run_orientation.py` | `be6cf70f2d8ca4aa28de92cfaeb2ee0dede2c29ac8a463efae9047b291de71b6` |
| `outputs/raw_reference_20261023/config_raw.json` | `c58d4cbac7bc3b37869d6607542c65218ff6509ea5dfc6a96962d09223793a75` |
| `outputs/raw_reference_20261023/four_recheck/config_raw.json` | `4892d2f05485c4babd0270a297a58bd601d01824556f5b128ea13e19543185ec` |
| `outputs/raw_reference_20261023/probe_u1_edges.py` | `8e20fcc440a330f26ede3a413236e80efd367d85567b36dc9e82d8fad59f9871` |
| `outputs/raw_reference_20261023/probe_u1_edges_symmetric.py` | `ffe4534c8d3ec7b5879dad0abdc1bc91176c898cc90ac99cba7b7cdc0672c59e` |
| `outputs/raw_reference_20261023/probe_u1_normalization.py` | `1a88ba0ae6251bcbb73e703bb3ada66e45fadf2f83d2193127e4571d5e46dcb3` |
| `outputs/raw_reference_20261023/probe_u2_shape.py` | `e410cee216773a627be659bac2074ecdd61e96a071a105345bfb0af35313c1b0` |
| `outputs/raw_reference_20261023/recheck_four.py` | `4ffd138ee07c3320db460d0104c8242222cca058f2fa8f384c32e5f587ba5f36` |
| `outputs/raw_reference_20261023/run_123.py` | `1eb254fcc274c2ed455aecb08d4a8dfec11e26e20331b744f4b77ca16a0df097` |
| `outputs/raw_reference_20261023/run_orientation.py` | `ada411f7a183d06c741c3681faa3d74def08b3885988ae3026371122d8851f1b` |
| `outputs/raw_reference_20261023/run_test_folder.py` | `89500ddf9374e22308b8c3fa37a774204a92832a6bdedc1a06834fc867b04ee1` |
| `outputs/raw_reference_20261023/summarize_test_folder.py` | `7ec49ed035bcc0747e01827d6b7f3b6daa9d122eb04efc48e8277656ea6bce55` |
| `outputs/raw_reference_20261023/u2_shape_run/config_raw.json` | `5de27bb6e1bcbc8e91f3b0f11e473201c2c32e189f881ea1751c1d6b79337d37` |
| `outputs/usb_20261021/adapted/config_usb.json` | `e029cce699b7b56d29cda2b671a9870307266569a6885ce7771b3410c72e9fc0` |
| `outputs/usb_20261021/config_usb.json` | `e6c8a1cb9b1cf940ebea7771e8c6b0625d2185e099cab9fdaa2163c5a2e18692` |
| `outputs/usb_20261021/run_tests.py` | `0f5c30f19bb0b9fdddf9d6abbbbcfc04de3028cbcc142603fb92f5d1c8280938` |
| `requirements.txt` | `61a73130febb5f01ddefddfb64e9eff11cc6ef5596588230e76273e170313339` |
| `rois.json` | `ff545b071637309fccf8ed4eb7845ae13c31dd8c48f5d2bc02af3cb1e219777d` |
| `tests/test_inspection_pipeline.py` | `ee42f24a0829fb494ed6ec1f8fc4b547021817905336321be17dc93fbb35f930` |
| `tests/test_led_counter.py` | `978fd257926e6743bc63b46e93bfdc24e01b059b3e94eb5863146a1c1f390f08` |
| `tests/test_live_stability.py` | `98745807d9030e9f1c6043cb39256d5e6daba18a1a4ae1cf052574af828bf262` |
| `tests/test_orientation.py` | `48538fe2e51c9a119a1f4aad1055333e6de37a40c1285d70d090e1d266cf8833` |
| `tests/test_raw_orientation.py` | `a4113c65e5a0a4239e6579f601fee1a23b79d9d4aee70388ac32b6148cae4364` |
| `truth.json` | `caf76f4b75447e35e32cf4d16f7f08547e09b94942fcdaf12f8b49aba5a0bb1e` |
| `undistort_board.py` | `fabe5d8d1a116390cc711e8d13eb63d20b3b71bfbfed4a9c53f50d22fc816032` |

### 20.4. Xác nhận hoàn tất lần bàn giao

Đối chiếu 486 file đã có gồm 471 file dự án và 15 script lịch sử trong .venv cho thấy toàn bộ hash khớp, không có file mất tại thời điểm hoàn tất. Chỉ tạo mới CODEX_HANDOFF.md ở gốc. Kiểm tra source/config/ảnh được thực hiện bằng hash, thư viện và cache không nằm trong bộ hash này.

Không có commit hoặc push. Các lỗi và hạn chế được lưu trong tài liệu để agent tiếp quản giải quyết theo yêu cầu tiếp theo.

## 21. Cập nhật tiếp nhận và phát triển sau bàn giao — 18/11/2026

> Mục này bổ sung cho các mốc lịch sử bên trên. Khi có khác biệt, trạng thái trong
> mục 21 được ưu tiên hơn các kế hoạch hoặc nhận định cũ. Ký hiệu: **[XM]** là đã
> kiểm bằng source/test/ảnh lưu; **[ND]** là người dùng xác nhận; **[GT]** là giả
> thuyết. Không suy ra rằng các thay đổi local đã được chép sang Raspberry Pi.

### 21.1. Trạng thái source hiện hành [XM]

- Dự án vẫn **chưa có Git repository**. Không có commit hoặc điểm khôi phục Git.
- Profile runtime hiện hành vẫn là `ffi/raw.jpg` và
  `inspection_pipeline/config_raw.json`. Hai file này **không được sửa** trong P0
  hoặc P1. Không trộn profile này với `truth.json`, `config.json` hay các profile
  USB/điện thoại lịch sử.
- `truth.json`, `config.json` và `rois.json` vẫn ở thư mục gốc. Đây là lựa chọn có
  chủ ý: `annotate_and_compare.py` dùng mặc định `truth.json`/`rois.json`,
  `locate_components.py` ghi `rois.json`, và `check_presence.py`,
  `check_orientation.py`, `make_config.py`/test cũ vẫn có mặc định hoặc đường dẫn
  tới `config.json`/`truth.json` ở gốc.
- `ffi/profiles/usb_fixed_20261113/` đã được tạo, hiện chưa có ảnh. Đây là nơi dự
  kiến nhận bộ dữ liệu khi người dùng cố định camera, ánh sáng, nền và gá PCB.

### 21.2. P0 hoàn tất — an toàn kết luận chiều U2 [XM, ND]

Mục tiêu P0 là loại bỏ quy tắc nguy hiểm “không thấy dấu bán nguyệt thì kết luận
U2 ngược”. `check_orientation.py` đã được sửa tối thiểu trong nhánh dự phòng U2:

| Bằng chứng khe U2 | Kết quả cho phép |
|---|---|
| Điểm đầu chuẩn `s0 >= 0.75` và `s0 - s180 >= 0.20` | `OK` |
| Điểm đầu đối diện `s180 >= 0.75` và `s180 - s0 >= 0.20` | `REVERSED` |
| Không đủ bằng chứng ở cả hai đầu | `UNKNOWN` |

- Nhánh `notch_local_consensus` đã bị loại bỏ khỏi quyết định; nhánh cong chỉ lưu
  `curve_state` để chẩn đoán và không được trả `OK` hay `REVERSED`.
- File có thay đổi: `check_orientation.py`, `tests/test_raw_orientation.py`,
  `tests/test_u2_orientation_safety.py` (mới),
  `outputs/p0_u2_safety_20261113/` (báo cáo/patch/kết quả). Bản trước P0 bước 2
  được giữ tại `outputs/p0_backup_buoc1_20261113/`.
- Trên 30 ảnh có nhãn phát triển: U2 đúng có bằng chứng `OK` 18/20; U2 ngược được
  `REVERSED` 0/10; 12 ảnh là `UNKNOWN`. Không có false `OK` hoặc false
  `REVERSED` trong tập này. U1 và DS1 không đổi so với baseline.
- Giới hạn chủ động: với setup hiện tại, U2 ngược thật thường trả `UNKNOWN`, chưa
  thể thay kiểm tra thủ công. Không được hạ ngưỡng để ép ra `FAIL` khi chưa có ảnh
  và bằng chứng dương tốt hơn.

### 21.3. P1 hoàn tất — chẩn đoán Alignment, không đổi thuật toán [XM]

P1 chỉ bổ sung khả năng quan sát; không thay ngưỡng, thứ tự căn chỉnh hay quyết
định PASS/FAIL/UNKNOWN.

- `inspection_pipeline/run.py`: thêm `alignment_summary()` và lưu cả dữ liệu
  `align` gốc cùng `alignment` tóm tắt trong **mọi** nhánh Presence, kể cả
  `MISSING_COMPONENT`, `PRESENCE_UNCERTAIN` và `BOARD_MASK_UNCERTAIN`.
- `align.py`: thêm hai trường chẩn đoán `fallback_from` và `fallback_attempt`
  cho lần chuyển từ board quad sang SIFT trực tiếp. Không đổi cách chọn kết quả.
- `inspection_pipeline/diagnose_alignment.py` (mới): đo đỉnh NCC theo từng ROI
  trong cửa sổ rộng, độ lệch ROI và residual affine; chỉ đọc ảnh/profile và ghi
  báo cáo mới.
- Test mới: `tests/test_alignment_diagnostics.py` và
  `tests/test_diagnose_alignment.py`. Kết quả/baseline nằm tại
  `outputs/P1_alignment_diag_20261113/` và `outputs/P1_roi_offset_20261113/`.
- Replay 56 `tcp_runs` sau thay đổi cho trạng thái, errors, Presence và
  Orientation trùng 100% bản trước; chỉ 8 JSON trước đó thiếu metadata Alignment
  nay có thêm dữ liệu. [XM]

Chẩn đoán trên 56 lần chạy cho thấy các false missing R4/R5 không đơn thuần là
score toàn bo thấp: sau căn chỉnh, đỉnh NCC của R4/R5 có thể lệch 19–25 px trong
khi cửa sổ production là khoảng 17 px. Nới cửa sổ mù quáng là không an toàn vì
ảnh thiếu điện trở có thể khớp với lân cận. Đây là lý do **P2 chưa được bắt đầu**.

### 21.4. Kiểm thử local gần nhất [XM]

Lần chạy sau P1 trên Windows `.venv` ghi nhận **70 test: 67 pass, 2 skip, 1 lỗi
đã có từ trước**. Lỗi là `tests/test_orientation.py` vì thiếu fixture
`ffi/board.jpg`; hai skip LED do thiếu `ffi/board_usb_ok.jpg`. Đây không phải
chứng nhận Pi. Không chạy lại test chỉ vì cập nhật Markdown này.

Lệnh hồi quy dùng khi cần kiểm lại source:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests
```

### 21.5. Raspberry Pi, TCP và hai giao diện PC [XM, ND]

1. **Bộ UI/TCP hiện đã thử với Pi:**
   - `inspection_pipeline/tcp_server.py` là server chạy trên Pi, nhận `ping`,
     `capture`, `inspect`; dùng `fswebcam`, rồi gọi pipeline. Dữ liệu phiên chạy
     được lưu dưới `ffi/tcp_runs/<timestamp>/` trên Pi.
   - `pi_tcp_test_ui.py` ở gốc là UI PC đã dùng để kết nối Pi qua TCP cổng 5000.
     PC/Pi đã xác nhận được kết nối, ping, capture ảnh USB 1080p và nhận JSON
     inspect. `fswebcam` với `-D 1 -S 5` đã chụp ổn định hơn cấu hình cũ `-D 2 -S
     30` trên camera `/dev/video0`.
   - Trong protocol server hiện tại, Pipeline `PASS` trả `PASS`, Pipeline `FAIL`
     trả `FAIL1`; `UNKNOWN` hiện trả `status: error` để tránh phân loại sai. UI
     cũ có thể hiện `ERROR` và chi tiết lỗi trong JSON.

2. **`Raspberry Pi/` là phần mới, không phải archive:**
   - Người dùng xác nhận thư mục được bạn họ cung cấp ngày 18/11/2026, là bản UI
     đang phát triển cho hệ thống PC-master/Pi-server, không phải giao diện cũ.
   - Nó chứa `pi_test_ui.py` và `README.md`; file README mô tả mục tiêu `PASS`,
     `FAIL1` (ngoại quan) và `FAIL2` (chức năng: LED phải đếm 1→9 sau cấp nguồn),
     cũng như mock Pi và giao thức TCP length-prefixed JSON/JPEG.
   - `pi_test_ui.py` khác với `pi_tcp_test_ui.py` ở gốc. Chưa đối chiếu đầy đủ
     giao diện/protocol, chưa tích hợp hai UI, và chưa kết luận UI nào sẽ là UI
     chính thức. **Giữ nguyên thư mục này tại gốc, không đưa vào `archive/` và
     không đổi tên trong đợt dọn hiện tại.**

3. P0/P1 local **chưa được xác nhận đã chép lên Pi**. Trước khi chạy Pi theo
profile mới, cần chép đúng source/config đã duyệt và kiểm tra lại trên Pi.

### 21.6. Setup vật lý và công việc ưu tiên [ND, XM]

Người dùng chưa cố định hoàn toàn camera, khoảng cách, ánh sáng, nền băng tải và
vị trí PCB. Điều này là nguồn nhiễu chính cho Alignment/Presence/Orientation.
Trước P2 hoặc P3, cần cố định setup rồi chụp vào
`ffi/profiles/usb_fixed_20261113/` (hoặc một profile mới cùng quy ước):

- `reference_candidate.jpg`: bo đủ linh kiện, đúng chiều, dùng làm ứng viên mẫu;
- `full_1.jpg` đến `full_5.jpg`: bo tốt, không thay vị trí;
- `full_reseat_1.jpg` đến `full_reseat_5.jpg`: nhấc và đặt lại bo;
- `missing_R4_1.jpg` đến `missing_R4_5.jpg`;
- `missing_R5_1.jpg` đến `missing_R5_5.jpg`;
- `missing_all_R_1.jpg` đến `missing_all_R_3.jpg`.

Giữ cùng chiều đặt bo. Tên file là nhãn phát triển; cần tách tập development và
validation trước khi tuyên bố accuracy. Không thay `ffi/raw.jpg` hoặc
`inspection_pipeline/config_raw.json` để tạo profile mới; khi có dữ liệu mới sẽ
tạo profile/config riêng và hồi quy cả Presence lẫn Orientation.

Ưu tiên tiếp theo:

1. Cố định fixture và thu bộ dữ liệu trên.
2. Dùng `diagnose_alignment.py` đánh giá độ lệch ROI; chỉ sau đó mới lập kế hoạch
   P2 cho Presence R4/R5.
3. Thu ảnh U2 ngược có dấu đầu đối diện rõ để P3 có bằng chứng dương.
4. Quyết định UI PC chính thức và map `FAIL2` với module LED counter sau khi có
   video/ảnh LED thật. GPIO, băng tải, PLC và SCARA vẫn chưa được triển khai.

### 21.7. Dọn cấu trúc thư mục — đã thực hiện 18/11/2026 [XM, ND]

> Cập nhật: phương án dưới đây đã được người dùng duyệt và thực hiện (xem 21.8).
> Bảng giữ lại để đối chiếu.

Người dùng muốn dự án dễ tìm nhưng ưu tiên bảo toàn runtime. Phương án số hoá
toàn bộ module bị loại vì sẽ phá bare imports, package `inspection_pipeline`,
đường dẫn `parents[1]`, và `"ffi/..."`; Pi cũng đang theo cấu trúc cũ.

Phương án đang chờ duyệt là **chỉ dọn file không runtime**:

| Dự kiến chuyển | Đích | Trạng thái |
|---|---|---|
| `BAN_GIAO_CODEX.md`, `KIEM_THU.md`, `OPTIMIZATION_BASELINE_20261113.md`, `PROJECT_MAP.md` | `docs/` | Đã làm 18/11 |
| `Claude outputs/` | `archive/claude_outputs/` | Đã làm 18/11 |
| `result.json`, `result_orientation.json` | `archive/root_legacy_results/` | Đã làm 18/11 |

Giữ ở gốc: `AGENTS.md`, `CODEX_HANDOFF.md`, source Python, `truth.json`,
`config.json`, `rois.json`, `inspection_pipeline/`, `led_counter/`, `tests/`,
`ffi/`, `outputs/`, và **`Raspberry Pi/`**. Trước mọi di chuyển phải tạo backup
toàn project (trừ `.venv`) hoặc khởi tạo Git theo quyết định người dùng; sau đó
cập nhật link Markdown cần thiết, so hash `ffi/raw.jpg` và
`inspection_pipeline/config_raw.json`, grep đường dẫn cũ và chạy test hồi quy.

Lưu ý: chạy `check_presence.py` bằng tham số mặc định vẫn có thể tạo lại
`result.json`/`result.png` tại thư mục làm việc. Đây là hành vi cũ, không làm sai
runtime nhưng có thể tạo file lẻ ở gốc.

### 21.8. Việc đã làm ngày 18/11/2026 (Claude Code) [XM, ND]

**Git local.** Project đã có Git (chỉ local, không có remote). Commit `ec840e1`
là ảnh chụp toàn bộ trước khi dọn, gồm cả `ffi/` và `outputs/`; `.venv` và cache
bị bỏ qua. Repo đặt `core.autocrlf=false` để file giữ nguyên byte, khớp hash với Pi.

**Dọn thư mục.** Chuyển bằng `git mv` theo bảng 21.7; không sửa dòng code nào.
`docs/PROJECT_MAP.md` được viết lại link tương đối (thêm `../`); 92/93 link trỏ
đúng file, link `ffi/camera-negative.jpg` đã hỏng từ trước vì ảnh không còn.
Hash `ffi/raw.jpg`, `inspection_pipeline/config_raw.json`, `truth.json`,
`config.json`, `rois.json` không đổi. Unittest Windows sau dọn: 70 test, 67 đạt,
2 skip, 1 lỗi cũ (thiếu `ffi/board.jpg`) — trùng mốc 21.4.

**Gộp UI PC.** `pi_tcp_test_ui.py` ở gốc là bản gộp với `Raspberry Pi/pi_test_ui.py`:
thêm `MockPi` (Pi giả lập), hàng đợi luồng nền → Tk, trạng thái inspect; giữ giao
diện tối và timeout capture 25 s (bản bạn cung cấp dùng 10 s, quá ngắn với
fswebcam). Bản trước gộp: `outputs/pi_tcp_test_ui_backup_20261118.py`.
`Raspberry Pi/` giữ nguyên. Đã thử: MockPi, `tcp_server.py` local với
`ffi/raw.jpg` (PASS), GUI tự bấm, và Pi thật (connect/ping OK). Chưa chọn UI
chính thức.

**Kết nối Pi.** Pi `bao` (Debian 12, Python 3.11.2, OpenCV 4.13.0, NumPy 2.4.6,
fswebcam có sẵn) nối cáp thẳng với laptop, IP link-local `169.254.49.36`
(có thể đổi sau khởi động). SSH bằng khóa `~/.ssh/id_ed25519` của laptop, user
`pi`. Đồng hồ Pi chậm ~5,8 ngày do không có Internet; tên `tcp_runs` mang ngày sai.
Lúc kiểm tra **chưa cắm webcam** (`lsusb` không có thiết bị, không có `/dev/video0`).

**Triển khai P0/P1 lên Pi.** Trên Pi chỉ có bộ runtime tối thiểu, không có file
riêng của Pi. Ba file khác laptop đã được chép lên: `align.py`,
`check_orientation.py`, `inspection_pipeline/run.py` (hash khớp laptop). Bản cũ:
`~/PCB_backup_20261118/` (có `SHA256SUMS`). `tcp_server.py` đã khởi động lại bằng
code mới (log `/tmp/tcp_server.log`).

- Replay 76 `~/PCB/ffi/tcp_runs/*/capture.jpg` trên Pi, cũ → mới: 61 ảnh không đổi;
  15 ảnh đổi **chỉ ở U2** sang `unsure` (5 PASS→UNKNOWN, 9 FAIL→UNKNOWN, 1 FAIL
  giữ FAIL do U1 reversed). Presence, U1, DS1 không đổi ở mọi ảnh. Đây là hành vi
  P0 dự kiến. 5 ảnh PASS→UNKNOWN chạy trên laptop cũng ra U2 `unsure`, nên Pi và
  laptop nhất quán. Thời gian trung vị 4,4 s → 4,8 s/ảnh.
- Unittest trên Pi (bản sao `~/pcb_verify_20261118`): 70 test, 1 lỗi cũ
  (`ffi/board.jpg`), 2 skip, **1 failure**: U1 `my_photo-10.jpg` ra `unsure` thay vì
  `ok`. Code cũ trên Pi (`~/pcb_verify_old_20261118`) cũng fail đúng test này ⇒ khác
  biệt OpenCV 4.13 (Pi) / 5.0 (Windows) có từ trước, không do P0/P1. [GT] nguyên
  nhân cụ thể chưa phân tích.
- Chưa kiểm chứng: capture/inspect với camera VOVOVA (`5258:4a55`) sau cập nhật.
- Đã thử với **camera tạm** USB `32e6:9251` (người dùng xác nhận chỉ dùng tạm, sẽ
  đổi lại VOVOVA): capture OK ~1,8 s; inspect 6,9 s trả `UNKNOWN` /
  `ALIGNMENT_UNCERTAIN` (score 0,152 < 0,4), ảnh mờ (Laplacian 15,6). Thư mục
  `~/PCB/ffi/tcp_runs/20261112_180657_273003` trên Pi là dữ liệu camera tạm —
  **không dùng** để đánh giá hay chỉnh thuật toán.
- Lỗi nhỏ đã thấy: message lỗi fswebcam chứa mã màu ANSI (`\x1b[31m`), UI hiện ký tự lạ.

### 21.9. P2 hướng B — profile USB khay đen, đèn LED trắng (23/11/2026, Claude Code) [XM, GT]

**Bối cảnh.** Setup cố định: camera VOVOVA trên băng tải, khay sơn đen, thêm đèn LED
trắng. Ảnh gốc mới `ffi/profiles/usb/111.jpg` (người dùng xác nhận đúng 100%), ảnh
chụp xoay **180°**. Dưới đèn trắng phíp rất nhạt (bão hòa ~22/255) nên: `find_board`
(lọc hue) mất góc bo; presence theo màu Lab báo thiếu giả; U1 có khe bán nguyệt ở một
đầu **và chấm tròn đặc ở đầu kia** nên `notch_gradient` báo U1 lắp ngược là `ok`.

**Sao lưu.** `outputs/p2_backup_20261123/` (+ `SHA256SUMS.txt`), tag git
`backup-before-p2-20261123` (commit 0304447).

**Thay đổi (chỉ bật khi config yêu cầu; profile cũ không đổi hành vi):**
- `locate_components.find_board_dark_tray`: tách bo theo độ sáng so với khay đen
  (ngưỡng 0,75×Otsu kẹp 80–130, vùng sáng lớn nhất không chạm mép ảnh, bao lồi,
  từ chối nếu fill < 0,90). `align.board_segmentation(mode)` chọn `color`/`dark_tray`;
  config `"board_segmentation": "dark_tray"`.
- `check_presence.check_presence_edges`: tỉ lệ mật độ cạnh (p90 gradient trong ROI /
  median gradient mặt bo, ảnh mới chia ảnh gốc). Thiếu < 0,25; chưa chắc 0,25–0,40.
  Chỉ điện trở được kết luận THIẾU; loại khác dưới ngưỡng → UNKNOWN. Config
  `"presence_mode": "edge_density"`.
- `check_orientation.check_ic_end_marks`: định vị thân IC trên ảnh gốc (theo chân),
  tinh chỉnh vị trí trên ảnh kiểm tra bằng NCC, đo mật độ đường tối mảnh (black-hat
  9×9) ở hai đầu thân IC; đầu có khe phải mạnh gấp ≥ 2 lần đầu kia. Component
  `"orientation_marker": "end_marks"`.
- `inspection_pipeline/run.py`: bọc presence trong `board_segmentation`, chọn
  `edge_density`; tách `_presence_verdict` (logic cũ giữ nguyên).
- Config nháp: `ffi/profiles/usb/config_111_180_P2_DRAFT.json` (chưa phải config
  chính thức). Test mới: `tests/test_p2_usb_profile.py`.

**Kiểm chứng [XM].** Tập phát triển (dùng để chọn ngưỡng, không độc lập):
- 8 ảnh USB đúng chiều: 7 PASS, `check_align_1` UNKNOWN (U2 unsure); không ảnh nào FAIL.
  Trước P2 các ảnh này đều FAIL do báo thiếu giả.
- `led_oke` (U1/U2/DS1 ngược): FAIL `REVERSED_COMPONENT:DS1`, U1/U2 `unsure`.
  `2.jpg`: UNKNOWN (R1 0,38 chưa chắc → bỏ qua orientation). Không còn U1 `ok` giả.
- Ảnh thật tháo hết điện trở (setup cũ, `edge_density`): 3/3 báo đúng R1–R9, 5/5 bo
  đủ PASS. Tỉ lệ cạnh: thiếu 0,05–0,19; có mặt cùng ánh sáng 0,73–1,09; có mặt khác
  ánh sáng 0,38–1,74.
- Unittest laptop: 70 test cũ như baseline (1 lỗi cũ `ffi/board.jpg`, 2 skip) + 6 test P2 OK.

**Chưa kiểm chứng [GT].** Chưa có ảnh **cùng ánh sáng** với ảnh gốc cho: bo thiếu
linh kiện ở setup USB, IC lắp ngược (end_marks hiện chỉ chứng minh "không báo ok giả",
chưa chứng minh báo `reversed`), linh kiện không phải điện trở bị tháo. Chưa thêm
`capture_rotation` (tcp_server/run/live vẫn xoay 90° CW cứng). Chưa triển khai lên Pi.

### 21.10. Thông số camera cố định + script chụp bộ dữ liệu mới (27/11/2026) [XM, GT]

Quyết định với người dùng: **giữ project**, làm **profile mới + bộ dữ liệu mới hoàn toàn**
(`ffi/dataset_fixed/`) chụp cùng đèn/camera/phơi sáng; ngưỡng chỉ lấy từ ảnh mới, chia
tập phát triển / tập kiểm tra cuối. Profile cũ giữ nguyên.

- Thử phơi sáng trên Pi (`ffi/profiles/usb/exposure_test/`): `auto_exposure=1` dùng được,
  thang `exposure_time_absolute` rất lớn (≤ 2000 ảnh đen; 70000 ≈ sáng như auto, chói
  1,7 % so với 3,8 %, nhiễu giảm ~40 %; 100000 chói 15 %). `gain` không đổi ảnh khi chỉnh
  tay. `gamma` chỉ nhận bước 10. Thông số mất khi rút camera/khởi động lại.
- `inspection_pipeline/camera.py` (mới): `apply_camera_controls` (đặt auto_exposure trước,
  đọc lại và báo lỗi nếu camera không giữ), `capture_jpeg` (lệnh fswebcam cũ, bỏ mã ANSI
  khỏi thông báo lỗi), `rotate_capture`, `FIXED_SETUP_CONTROLS` (phơi sáng 70000, 50 Hz).
- `tcp_server.py`: đọc `capture_rotation` (mặc định `cw`) và `camera_controls` (mặc định
  không đặt) từ config. Config cũ chạy như trước.
- `inspection_pipeline/capture_dataset.py` (mới, chạy trên Pi): nhập nhãn, tự đánh số,
  không ghi đè, ghi `manifest.csv` (thời gian, thông số camera đọc lại, sha256, ghi chú).
- Test: `tests/test_camera_controls.py` (8 test, subprocess giả lập). Unittest laptop 84
  test: 1 lỗi cũ `ffi/board.jpg`, 2 skip, còn lại OK.
- Trên Pi (bản thử `~/pcb_verify_p2_20261123`): đã thấy kiểm tra đọc lại hoạt động (bắt
  được gamma 18→20) và lỗi "camera bận" hiển thị sạch. **Chưa chụp thành công** bằng
  script mới vì `camera_guide.py` đang mở camera [GT: cần chạy lại khi camera rảnh].
  Chưa triển khai vào `~/PCB`, server đang chạy vẫn là code cũ.

### 21.11. Profile cố định `ffi/dataset_fixed` — kết quả trên ảnh thật (27/11/2026) [XM, GT]

Bộ dữ liệu (chụp bằng `capture_dataset.py`, phơi sáng tay 70000, xoay 180°, có
`manifest.csv`): `ref_01`, `ok_01–09`, `u1_nguoc_01–03`, `u2_nguoc_01–03`,
`ds1_nguoc_01–03`, `thieu_r1_r2_r3_r4_r5_r6_r7_r8_r9_01`. Bo đặt lệch nhẹ giữa các ảnh
`ok` (khung bo lệch ≤ ~10 px). Tập phát triển: ref, ok_01–05, *_nguoc_01–02, thieu_01;
tập kiểm tra cuối: ok_06–09, *_nguoc_03 (ảnh thiếu chỉ có 1 nên dùng cả hai tập).

- Config nháp `ffi/dataset_fixed/config_fixed_DRAFT.json`: ROI chuyển từ 111 + tinh chỉnh
  từng linh kiện, `capture_rotation: "180"`, `camera_controls` cố định,
  `board_segmentation: dark_tray`, `presence_mode: edge_density`, ngưỡng
  `edge_missing_thr 0.55 / edge_present_thr 0.70`, U1/U2 `orientation_marker: notch_template`.
- Code: `check_ic` thêm `notch_template` (gọi thẳng `check_notch` chế độ xám, không qua
  nhánh chấm đen); `run.py` đọc ngưỡng mật độ cạnh từ config nếu có.
- Dưới đèn mới chấm tròn U1 chỉ phản sáng khi ở đầu phải ⇒ không dùng làm dấu hiệu;
  `end_marks` (21.9) ra unsure trên ảnh gốc mới ⇒ thay bằng `notch_template` cho profile này.
- Kết quả 20 ảnh: ok+ref 10/10 PASS; u1_nguoc 3/3 FAIL `REVERSED_COMPONENT:U1`
  (khe đầu đối diện 0,88–0,89, đầu chuẩn 0,44–0,46); ds1_nguoc 3/3 FAIL DS1; u2_nguoc
  3/3 UNKNOWN; thiếu 9 trở → FAIL đúng R1–R9. Tập kiểm tra cuối khớp tập phát triển.
  Điểm có mặt điện trở ≥ 0,86; điện trở bị tháo 0,17–0,32.
- Test `tests/test_fixed_profile.py`; unittest laptop 89: 1 lỗi cũ (`ffi/board.jpg`), 2 skip.

**Hạn chế [GT].** U2 phụ thuộc vị trí IC trong socket: sau khi cắm lại, U2 ngồi cao
~10 px (ảnh ds1_nguoc) ⇒ U2 đúng chiều cũng ra unsure; U2 ngược chưa ra `reversed`.
Chỉ có 1 ảnh thiếu linh kiện và chỉ thiếu điện trở. Chưa triển khai lên Pi.

### 21.12. U2 đánh dấu chấm trắng + sửa ảnh tối sau khi đổi thông số camera (27/11/2026) [XM, GT]

- U2 không đọc được chiều ở 1920×1080 (khe ~10×7 px, camera tối đa 1920×1080; thử khung khe
  sát thân IC và chế độ đạo hàm đều không ra `reversed`). Người dùng **chấm sơn trắng lên đầu
  KHÔNG có khe của U2** (chấm tay, không đều tuyệt đối).
- Bộ ảnh `ffi/dataset_fixed_dot/` (nhãn `6` = bo đúng; `u_nguoc_01` = U2 ngược, ghi chú "q";
  `thieu_r_01` = thiếu cả 9 trở). `ref_01` bị tối (sáng TB 43,8) ⇒ ảnh gốc là `6_01`.
- Camera bị treo firmware một lần (không ra khung với cả fswebcam/OpenCV); khởi động lại cổng
  USB bằng `authorized` 0/1 thì chạy lại. Nguyên nhân chưa rõ [GT].
- `check_orientation.check_ic_white_mark` (`orientation_marker: "white_mark"`): tìm vệt sáng lớn
  nhất ở dải giữa thân IC, so vị trí với ảnh gốc: lệch ≤ 0,15 ⇒ ok, ≥ 0,25 ⇒ reversed. Thực tế:
  bo đúng lệch 0,00–0,04, U2 ngược lệch 0,40.
- Ngưỡng có/thiếu profile cố định: 0,42 / 0,70 (trở bị tháo ≤ 0,32; trở có mặt ≥ 0,86; trở bị
  bóng che 0,53–0,68 ⇒ UNKNOWN thay vì FAIL giả).
- `camera.capture_jpeg`: nếu thông số camera vừa bị đổi thì chụp bỏ 1 ảnh làm nóng. Thử trên Pi
  (auto → tay): ảnh đầu 108,8 so với ổn định 108,6; mất 3,4 s thay vì 1,7 s.
- Kết quả `dataset_fixed_dot` (config `ffi/dataset_fixed_dot/config_dot_DRAFT.json`): bo đúng 5/6
  PASS, `6_02` UNKNOWN (bóng che R4/R5); U2 ngược 4/4 FAIL U2; U1 ngược 3/3 FAIL U1; DS1 ngược
  2/3 FAIL DS1, `ds1_nguoc_02` UNKNOWN (bóng che R4); thiếu 9 trở FAIL đúng R1–R9; `ref_01` tối
  ⇒ UNKNOWN. Không có PASS sai, không có FAIL sai.
- Test `tests/test_fixed_dot_profile.py`; unittest laptop 95: 1 lỗi cũ `ffi/board.jpg`, 2 skip.

**Hạn chế [GT].** Chấm trắng mới thử trên một bo (một con U2). Bóng người/tay che bo gây UNKNOWN
⇒ cần hộp che chắn. Chỉ có ảnh thiếu cả 9 trở. Chưa triển khai lên Pi.

### 21.13. Sắp xếp thư mục laptop + Pi (27/11/2026) [XM]

Sơ đồ mới trong `README.md` ở gốc. Laptop (commit 87ab8e9): `ffi/datasets/2026-11-27_fixed(_dot)`,
`ffi/legacy/` (ảnh/kết quả setup cũ, `usb_trials_2026-11`, `test`, `verification`, …), `ffi/raw.jpg`
giữ nguyên (config_raw), `tools/` (camera_guide, pi_tcp_test_ui, annotate_and_compare,
undistort_board), `archive/probe_scripts_2026-11` (15 script nằm lạc trong `.venv/`),
`archive/raspberry_pi_ui`, `docs/PI_TCP_PROTOCOL.md`, `outputs/backups/`. Các đường dẫn lịch sử ở
các mục 21.x trước đó là đường dẫn cũ. Unittest sau khi dời: 95, chỉ còn lỗi cũ thiếu ảnh legacy.
Pi: `~/PCB/tools/camera_guide.py`, `~/PCB/ffi/{datasets,legacy,raw.jpg,tcp_runs}`,
`~/pcb_backups/{PCB_backup_20261118,scratch_2026-11}`; đã xóa `pcb_verify_20261118`,
`pcb_verify_old_20261118`, hai thư mục rỗng `New Folder*`, file trùng `123.jpgfswebcam`.
Profile cũ trên Pi nạp lại OK. Bản thử `~/pcb_verify_p2_20261123` giữ tới khi triển khai.

### 21.14. Dọn thư mục gốc: `core/`, JSON cũ, handoff vào `docs/` (28/11/2026) [XM, GT]

- Code lõi → `core/` (`align`, `check_presence`, `check_orientation`, `locate_components`,
  `make_config`); import mới `from core.align import ...`. Ba file có đoạn bảo vệ để vẫn chạy trực
  tiếp `python core/<file>.py`. Không còn import trần (quan trọng: `board_segmentation` dùng biến
  toàn cục trong `core.align`, mọi nơi phải import cùng một tên module).
- `config.json`, `rois.json`, `truth.json` → `ffi/legacy/configs/` (không sửa nội dung); mặc định
  CLI cũ (`check_presence`, `check_orientation`, `make_config`, `annotate_and_compare`) trỏ tới đó.
- `CODEX_HANDOFF.md` → `docs/CODEX_HANDOFF.md`; AGENTS.md mục 2, 3, 9.1 cập nhật đường dẫn.
- Kiểm chứng laptop: unittest 95 (chỉ lỗi cũ thiếu ảnh legacy); `--help` các CLI chạy được
  (`locate_components.py` không có `--help` từ trước); `core/check_presence.py` cho JSON giống hệt
  bản trước khi dời trên `new_background_20261110/normal_1.jpg`.
- `.venv` của dự án chạy ở chế độ safe_path (chỉ có thư mục gốc PCB trong `sys.path`).
- [GT] Chưa chạy cấu trúc mới trên Pi (Pi đang tắt). Bản đang chạy trên Pi vẫn là cấu trúc phẳng cũ;
  khi triển khai phải chép cả `core/` và chạy thử `tcp_server` + một ảnh trước khi khởi động lại.

### 21.15. Chạy thử cấu trúc mới trên Pi + tách bo thử lại khi dính mép (29/11/2026) [XM, GT]

- Bản thử `~/pcb_verify_core_20261129` (git archive HEAD + `ffi` symlink, chưa đụng `~/PCB`).
  18 ảnh `2026-11-27_fixed_dot` chạy trên Pi cho kết quả giống hệt laptop (0,5–1,7 s/ảnh).
- TCP cổng 5001 (profile chấm trắng, `camera_controls`): ping OK, capture OK 3,3 s (có ảnh làm nóng),
  inspect ~2,3 s. Lần chụp đầu camera **tự ngắt USB** (`USB disconnect` rồi nhận lại sau ~1 s,
  `throttled=0x0`); lần sau không lặp [GT: nguyên nhân chưa rõ].
- Ảnh thật (`ffi/datasets/2026-11-29_tcp_live/tcp_capture_01.jpg`): người dùng đã set up lại
  camera/đèn ⇒ bo dịch ~90 px, to hơn ~6 %; vùng bo dính dải sáng ở mép ảnh ⇒ `find_board_dark_tray`
  thất bại ⇒ căn dự phòng features_only 0,48. Sửa: thử lại với nhân mở lớn dần
  (k0, 3k0+4, 5k0+6, 9k0+4, 13k0+4) chỉ khi lần đầu thất bại. Sau sửa: căn board_quad+features+ecc
  0,61, nhưng R5–R7 vẫn 0,58–0,69 ⇒ UNKNOWN; không thấy chấm trắng U2 trên bo này.
- Ảnh hưởng: chỉ `legacy/usb_trials_2026-11/done.jpg` (profile 111 cũ) đổi PASS → UNKNOWN (U2
  end_marks sát ngưỡng) ⇒ test cũ hạ từ ≥7 xuống ≥6 PASS, có ghi chú. Unittest 95: chỉ lỗi cũ.

### 21.16. Thử hộp che chắn (29/11/2026) [XM, GT]

- `ffi/datasets/2026-11-29_hop_che/`: `khong_hop_01` sáng TB 201, cháy 18,8 % (phơi sáng tay cố
  định + ánh sáng phòng) ⇒ tách bo thất bại; `co_hop_01` sáng TB 155, cháy 2,4 % (vùng giữa).
- `check_ic_white_mark`: bỏ vệt sáng chạm hai đầu dải dò (mặt bo ngoài socket bị chói ở ảnh có hộp)
  ⇒ `co_hop_01` từ UNKNOWN (U2) thành PASS, U2 lệch 0,00. Unittest 95: chỉ lỗi cũ.
- Căn chỉnh với ảnh gốc 6_01: cùng setup (6_04) ROI lệch TB 0,4 px; `co_hop_01` (camera đã đổi,
  bo to hơn ~8 %) lệch TB 11,4 px, tối đa 23 px (C1, R9, R1/R2) [XM]. ⇒ cần ảnh gốc mới ở setup
  có hộp che; homography không bù hết khác biệt phối cảnh/ống kính khi camera dời [GT].

### 21.17. Bộ ảnh có hộp che `2026-11-29_co_hop` + config nháp mới (29/11/2026) [XM, GT]

- Setup chốt: camera đặt lại + hộp che chắn, phơi sáng tay 70000, xoay 180°. 13 ảnh: `ref_01`,
  `ok_01–05` (bo lệch nhẹ), `u1/u2/ds1_nguoc_01–02`, `thieu_r1…r9_01`; sáng TB 154–160, cháy ~2 %;
  sha256 khớp `manifest.csv`.
- Config nháp `ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json` (ảnh gốc `ref_01`): ROI chuyển từ
  `6_01` bằng homography rồi khớp mẫu gradient từng ROI (±40 px); R9 khớp mẫu chạm biên (+40) ⇒ giữ vị trí
  homography. Các khóa khác giữ như `config_dot_DRAFT.json` (U1 notch_template, U2 white_mark, 0.42/0.70).
- Kết quả 13 ảnh + `hop_che/co_hop_01`: bo đúng 7/7 PASS (căn chỉnh 0,99–1,00); mỗi ảnh ngược chỉ báo đúng
  một linh kiện (U1 2/2, U2 2/2, DS1 2/2); thiếu 9 trở FAIL đúng R1–R9. Khoảng an toàn: trở có mặt ≥ 0,89,
  bị tháo ≤ 0,29 (ngưỡng 0,42/0,70); U1 đúng 0,99 so với xoay 0,62, ngược 0,55 so với 0,90; U2 lệch chấm
  0,00 (đúng) và 0,47 (ngược).
- Test `tests/test_co_hop_profile.py`; unittest laptop 98: chỉ lỗi cũ thiếu ảnh legacy, 2 skip.

**Hạn chế [GT].** Chỉ là tập phát triển (không có tập kiểm chứng riêng); chỉ có ảnh thiếu cả 9 trở; chưa
thử bóng tay/ánh sáng phòng lọt vào hộp; chưa triển khai lên `~/PCB` trên Pi (bản thử
`~/pcb_verify_core_20261129` chưa có các sửa a7cf335/f7b76a9).

### 21.18. Triển khai lên Pi `~/PCB` (29/11/2026) [XM]

- Code cũ (cấu trúc phẳng: `align.py`, `check_*.py`, `locate_components.py`, `inspection_pipeline/`, `tools/`)
  chuyển sang `~/pcb_backups/PCB_code_before_deploy_20261129/`; `~/PCB/ffi/` không đụng tới.
- Giải nén `git archive` commit 28153b6 (core, inspection_pipeline, led_counter, tools, tests, docs, README,
  AGENTS, requirements) vào `~/PCB`; chép `config_co_hop_DRAFT.json` vào `ffi/datasets/2026-11-29_co_hop/`.
- Trên Pi: `tests.test_co_hop_profile` 3/3 OK, `test_camera_controls` OK (bộ chấm trắng skip vì Pi không có config nháp).
- Server chạy với config mới (mặc định trong code vẫn là `config_raw.json`):
  `cd ~/PCB && setsid nohup python3 -B inspection_pipeline/tcp_server.py --camera /dev/video0 --port 5000 --config ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json > /tmp/tcp_server.log 2>&1 < /dev/null &`
  Không tự chạy khi Pi khởi động lại.
- TCP từ laptop: ping OK; inspect ~3 s, 2 lần FAIL R1–R9 — đúng vì bo trên khay lúc đó đang không có điện trở
  (ảnh capture xác nhận). Chưa thử inspect qua TCP với bo đủ linh kiện.
- Quay lại bản cũ: dừng server, xóa code mới trong `~/PCB` (giữ `ffi/`), chép lại từ thư mục sao lưu.

### 21.19. Bo mạch đúng thứ hai qua TCP: R9 báo thiếu giả, sửa ROI RV1/R9 (29/11/2026) [XM, GT]

- Người dùng đặt một bo đúng KHÁC lên khay; inspect TCP 2 lần ra FAIL `MISSING_COMPONENT:R9` (R9 0,26–0,30),
  ảnh xác nhận R9 có mặt. Ảnh lưu `ffi/datasets/2026-11-29_tcp_live/co_hop/ok_<run>.jpg`.
- Nguyên nhân [XM]: ROI R9 chồng ROI RV1 (và C1); `valid_masks` bỏ phần chồng khỏi cả hai ROI. Trên bo này R9
  nghiêng sang trái nên thân R9 rơi vào vùng bị bỏ ⇒ chỉ còn mặt bo (edge 2,0 so với 7,4). Độ nét không đổi.
- Sửa config nháp: RV1 `[1262,702,80,145]`, R9 `[1342,697,90,170]` (không chồng nhau). Kết quả: bộ `co_hop`
  không đổi; 2 ảnh TCP bo thứ hai PASS (R9 0,79–0,81, U1/U2/DS1 ok). Test thêm 2 ảnh này (tập phát triển).
- Bo thứ hai lệch vị trí linh kiện so với bo gốc 10–20 px (R1/R2, R6/R7, R9); điểm có mặt vẫn ≥ 0,79 [GT: bo
  khác có chân trở uốn khác nhiều hơn có thể về UNKNOWN].

### 21.20. Kiểm chứng 5 bo thật `2026-11-29_5_bo` (29/11/2026) [XM, GT]

- 16 ảnh, mỗi bo giữ cố định lỗi: b1/b4 đúng, b2 ngược U1+U2, b3 ngược DS1, b5 thiếu cả 9 trở (ảnh xác nhận).
  `b5_thieu_r_04` = `b_thieu_r_01` trong manifest (đổi tên, sha256 khớp).
- Chạy config `config_co_hop_DRAFT.json` **không chỉnh gì** (chụp sau khi chốt config ⇒ tập kiểm chứng):
  16/16 đúng nhãn — b1, b4 PASS 6/6; b2 FAIL đúng U1+U2 3/3; b3 FAIL đúng DS1 3/3; b5 FAIL R1–R9 4/4.
- Căn chỉnh 0,54–0,81 (bo khác bo gốc). Sát ngưỡng nhất: trở có mặt thấp nhất 0,74 (R9 bo 2; ngưỡng có 0,70),
  trở bị tháo cao nhất 0,36 (R1 bo 5; ngưỡng thiếu 0,42). Nếu vượt ngưỡng sẽ về UNKNOWN, không ra FAIL/PASS sai [GT].
- Test `FiveBoardTests` trong `tests/test_co_hop_profile.py`.

### 21.21. Server TCP tự chạy khi bật Pi (systemd) (29/11/2026) [XM]

- Dịch vụ `/etc/systemd/system/pcb-tcp.service` (User=pi, Group=video, WorkingDirectory=/home/pi/PCB,
  `Restart=always`, `RestartSec=5`), chạy `tcp_server.py --port 5000 --config ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json`.
- Đã thử khởi động lại Pi: dịch vụ tự chạy, server nghe cổng 5000 sau ~30 s; ping OK; inspect đầu tiên 8,4 s
  (đặt lại thông số camera + ảnh làm nóng), các lần sau ~2,5 s.
- Lệnh: `sudo systemctl status|restart|stop pcb-tcp`, log `journalctl -u pcb-tcp -f`. Chụp bộ dữ liệu hoặc mở
  `camera_guide.py` phải `sudo systemctl stop pcb-tcp` trước (server giữ camera), xong thì `start` lại.
  Tắt tự chạy: `sudo systemctl disable --now pcb-tcp`. Đổi config: sửa dòng ExecStart rồi `daemon-reload` + `restart`.

### 21.22. Phản hồi `inspect` theo giao thức app master nhóm (29/11/2026) [XM]

- Đọc repo nhóm `Graduate_project` (commit a378ccc): thư mục `Raspberry Pi/` (README giao thức + tool thử, bản chép
  ở `docs/graduate_project_raspberry_pi/`), app master `UI/comm/pi_link.py`, `PLC/README.md`. Thiết kế: PC là master,
  PLC dừng băng tải khi CB2 (+0,5 s), PC gửi `inspect`; Pi không tự kích hoạt. PLC/AUTO trong app master còn là dữ liệu mẫu.
- `tcp_server.py`: `inspect` trả `cmd`, gửi kèm JPEG ảnh kết quả (đã căn, có khung ROI), trường `defect` dễ đọc
  (`describe_errors`), `run_id` thay đường dẫn; bỏ `stages` khỏi phản hồi (vẫn trong `result.json`). UNKNOWN vẫn là
  `status:error` (thêm lý do trong `message`, kèm ảnh). Logic kiểm tra không đổi.
- `tools/pi_tcp_test_ui.py`: hiện ảnh kết quả inspect và `defect`.
- Test `tests/test_tcp_response.py` (server giả). Unittest laptop 105: chỉ lỗi cũ `test_orientation`. Trên Pi: 15 test OK;
  TCP thật: inspect 2,5 s, JSON 440 B (trước ~9 KB), ảnh 236 KB. File cũ: `~/pcb_backups/tcp_server_before_reply_change_20261129.py`.
- Chưa làm: IP tĩnh 192.168.1.100 (app master mặc định), `stage: visual/function`, FAIL2 (LED đếm khi cấp nguồn).
- 29/11 (bổ sung): bỏ `errors` khỏi phản hồi `inspect` (trùng `defect`; vẫn có trong `result.json`). Đã thử bằng chính
  `PiLink` của app master nhóm (người dùng cho phép chạy): ping/capture/inspect OK, kết quả được chấp nhận.

### 21.23. IP tĩnh cho Pi theo app master (29/11/2026) [XM]

- Pi `Wired connection 1` (NetworkManager, manual): giữ `169.254.49.36/16` và thêm `192.168.1.100/24` (mặc định app master).
  Bản sao cấu hình cũ: `~/pcb_backups/nm_wired_before_static_20261129.nmconnection`.
- Laptop (máy chạy app master): Ethernet vẫn DHCP + **Alternate Configuration** `192.168.1.10/24` (không gateway). Cắm
  router thì nhận IP tự động; cắm thẳng Pi thì sau ~30–60 s dùng 192.168.1.10.
- Đã thử: ping ~1 ms, SSH `pi@192.168.1.100`, TCP inspect OK; khởi động lại Pi: vẫn đủ 2 địa chỉ, dịch vụ tự chạy,
  inspect đầu 7,8 s.

### 21.24. Kiểm tra chức năng LED (`stage: function`, FAIL2) — phần khung, CHƯA hiệu chuẩn (29/11/2026) [XM, GT]

- `inspection_pipeline/function_test.py`: dùng lại `led_counter` (đọc 7 thanh, `SequenceTracker`). Khung đầu căn với ảnh
  gốc (mốc ROI chỉ IC, bỏ DS1 vì lúc cấp nguồn LED sáng), các khung sau dùng lại phép căn; ô chữ số khai báo trong hệ
  tọa độ `ref_01`: `led_function.roi = [1037,112,147,217]` trong `config_co_hop_DRAFT.json`. Chưa có
  `off_levels/on_levels` ⇒ từ chối chạy.
- `camera.open_stream/iter_frames` (OpenCV V4L2 MJPEG 1920×1080). Đo trên Pi: ~12 khung/s, khe lớn nhất 0,085–0,088 s,
  3/3 lần ghi 6 s không treo (ghi chú cũ: camera từng treo khi đọc bằng OpenCV ⇒ vẫn là rủi ro).
- `tcp_server`: `{"cmd":"inspect","stage":"function"}` ⇒ PASS / `FAIL2` (+`defect` "LED …") / error (chưa hiệu chuẩn,
  UNKNOWN, camera). Không có `stage` hoặc `"visual"` ⇒ như cũ (đã thử qua TCP thật). `stage` lạ ⇒ error.
- `inspection_pipeline/record_led.py`: ghi chuỗi khung + `timestamps.csv` để hiệu chuẩn/thử lại trên laptop.
- Hình học trên ảnh thật: ô chữ số lệch 0,3–2,1 px so với `ref_01` (ok, u2_nguoc, b1–b4, khung quay liên tục).
- Test `tests/test_function_test.py`; unittest laptop 117 (chỉ lỗi cũ), Pi 31 test liên quan OK. Sao lưu Pi:
  `~/pcb_backups/before_led_stage_20261129/`.

**Rủi ro [GT].** Thanh LED lúc TẮT đã sáng 192–247/255 (thanh trắng + đèn hộp) ⇒ có thể không đủ chênh khi sáng; có thể
cần đọc theo màu hoặc giảm phơi sáng riêng cho bước này. Chu kỳ đếm phụ thuộc RV1 (chưa đo). Thời gian bước function
≤ ~14 s + căn ~2 s, sát giới hạn inspect 20 s của app master. Chưa có LED sáng thật (bo cấp nguồn 5 V).

### 21.25. Hiệu chuẩn LED từ video thật + dùng lại phép căn của bước linh kiện (30/11/2026) [XM, GT]

- Video `ffi/datasets/2026-11-30_led/` (chưa đưa vào git, ~92 MB; có trên Pi và laptop): `dung_01` (phơi sáng 70000,
  20 s), `som_01/exp_{20000,8000,3000,1000,300}` (4 s/mức, cấp nguồn trước, ~26 khung/s ở mức thấp).
- Ở 70000 LED đỏ loang trắng, không đọc được. Ở 3000/1000/300 đọc được 102–103/103 khung. Chọn **1000** + `slant 0.15`
  (chữ số in nghiêng; ô mặc định đặt thanh d trúng đầu thanh c): thanh tắt ≤ 0,12, thanh sáng ≥ 0,89 (ngưỡng 0,35/0,65).
  Hiệu chuẩn sai ban đầu do lấy mức "tắt" theo từng thanh trong cửa sổ 4 s (thanh c gần như luôn sáng) ⇒ dùng nền tối chung.
- Chu kỳ đếm đo được ~0,66–0,70 s/số ⇒ `period 0.68`, `tolerance 0.5`.
- `led_counter.segment_levels(..., slant)`; `SequenceTracker(any_start=True)`: bắt đầu từ số bất kỳ, PASS khi đủ 1 vòng
  10 số, không kiểm tra thời gian số đầu (thấy giữa chừng). CLI cũ không đổi.
- Server: căn chỉnh ở phơi sáng profile rồi mới hạ về 1000 (ở mức thấp ảnh tối, không căn được). Lúc cấp nguồn, kẹp/đầu
  kim che mép dưới bo ⇒ tách bo thất bại, phép căn dự phòng khác nhau giữa OpenCV 5.0 (laptop) và 4.13 (Pi) ⇒ stage
  function **dùng lại phép căn của lần kiểm tra linh kiện gần nhất** (≤ 300 s, `run.py` lưu `align_H`, chỉ lưu không đổi
  quyết định); không có thì căn khung đầu như cũ. Phát lại video thật (tập phát triển, phép căn đã kiểm bằng mắt lưu ở
  `som_01/alignment_H.json`): đọc 6 → 7 → 8 → 9 → 0 → 1 → 2 đúng, giống nhau trên laptop và Pi.
- TCP thật trên Pi (bo chưa cấp nguồn): visual → function (dùng phép căn visual 7 s trước, 155 khung "blank" ⇒ UNKNOWN
  "không đọc được số nào", 7,0 s) → visual (phơi sáng tự về 70000).

**Chưa kiểm chứng [GT].** Chưa có video đủ 1 vòng ở mức 1000; chưa PASS/FAIL2 thật qua TCP với bo đang đếm; mới 1 bo;
độ sáng LED các bo khác có thể khác; bo có dịch khi xi lanh 2 hạ không.

### 21.26. Bước LED: dò lại vị trí ô chữ số + PASS thật qua TCP (30/11/2026) [XM, GT]

- Thử TCP với bo đang cấp nguồn (bước linh kiện chạy lúc LED sáng + kẹp nguồn che ⇒ căn dự phòng, DS1 "chưa chắc"): ô chữ
  số lệch ~15 px, thanh a luôn ~0,64 (vùng mờ) ⇒ UNKNOWN.
- `function_test.refine_offset`: ở phơi sáng LED (số đỏ trên nền đen), gom 8 khung đầu, thử dịch ô ±20 px (thô bước 4,
  mịn bước 1), chọn chỗ 7 thanh rõ nhất (`roi_refine` trong result.json). Các khung gom chỉ để dò; bộ đếm bắt đầu từ khung
  mới (lần đầu đưa vào bộ đếm ⇒ `capture_gap_too_long` do dò mất ~1 s trên Pi). Phát lại video với phép căn lệch (−5,+15)
  và (+12,−10) px: bù đúng, đọc cùng dãy số (test).
- TCP thật trên Pi (bo đang đếm): 3/3 PASS `observed_full_cycle_from_{1,8,5}`, ~8,7 s/lần, 175–177 khung đọc được ≥ 175,
  giữ mỗi số 0,62–0,70 s.

**Chưa kiểm chứng [GT].** Chưa có FAIL2 thật (LED đếm sai/đứng); mới 1 bo; app master chưa gửi `stage: function`.
- 30/11 (bổ sung): lần thử 5 lần liên tiếp được 3/5 PASS; 2 lần UNKNOWN do bước dò chọn sai vị trí ((−3,16) và (8,3),
  độ rõ 0,5 = không có số hợp lệ ở đâu). Giả thuyết [GT]: khung gom rơi vào lúc camera đang chuyển phơi sáng. Sửa: chỉ
  nhận kết quả dò khi độ rõ ≥ 1,2 (đa số khung ra số hợp lệ), không thì gom khung mới dò lại; hết `start_timeout` ⇒
  UNKNOWN (`roi_refine_attempts` trong result.json). Sau sửa: 8/8 PASS liên tiếp (bắt đầu 4,7,0,3,6,9,2,5; dò đạt ngay
  lần 1, vị trí ổn định (−7…−10, −4…−6)); đối chiếu bằng mắt số đọc trên 20 khung (5→0): khớp hết.

### 21.27. FAIL2 cho LED hiển thị sai + 5 bo demo (30/11/2026) [XM, GT]

- 5 bo demo (người dùng chốt 30/11): 1 đúng + LED đếm đúng ⇒ PASS; 2 ngược U1+U2 ⇒ FAIL1; 3 ngược DS1 ⇒ FAIL1;
  4 thiếu trở ⇒ FAIL1; 5 đủ linh kiện, LED đứt chân (đứng yên hình "8 thiếu thanh f", nhòe chập chờn) ⇒ FAIL2.
- Bo 5 lúc đầu ra UNKNOWN: (a) LED bo 5 sáng hơn bo hiệu chuẩn (thanh c 2,0×) ⇒ `decode_levels` loại "ngoài hiệu chuẩn"
  ⇒ `function_test.decode` cắt mức sáng về mức "sáng" (sáng hơn vẫn là sáng); (b) hình không phải số ⇒ UNKNOWN.
- Luật FAIL2 (người dùng duyệt): hình KHÔNG phải số, mọi thanh rõ ràng, đứng yên ≥ 0,2 s và ≥ 4 khung ⇒ FAIL
  `invalid_pattern_<abcdefg>`; mô tả "giống số X nhưng thiếu/thừa thanh …" (hòa ưu tiên "thiếu"). Khung mờ không cắt chuỗi.
  0,2 s (< `unknown_limit` 0,25 s của tracker) để bắt cả LED vẫn đếm nhưng chết 1 thanh. Chuyển số chỉ lẫn 1 khung.
- Dò vị trí ô chữ số đổi sang "nhiều thanh sáng nhất" (cách cũ ưu tiên số hợp lệ chọn sai chỗ với LED hỏng); chấp nhận
  khi các thanh rõ (độ rõ ≥ 0,25), không thì dò lại. Bo đúng: lệch ngang ±10 px vẫn đọc đúng số.
- Video `ffi/datasets/2026-11-30_led/hong_01` (+ `visual_capture.jpg`, `alignment_H.json`). Phát lại: bo đúng vẫn
  6→…→2; bo lỗi FAIL "giống số 8 nhưng thiếu thanh f" (cả khi phép căn lệch 15 px). TCP thật: bo 5 FAIL2 3/3, 2,9–4,1 s.

**Chưa kiểm chứng [GT].** Chạy lại bo đúng với bản mới qua TCP; chạy lần lượt cả 5 bo; luật FAIL2 với LED vẫn đếm nhưng
chết 1 thanh (chưa có mẫu); khả năng FAIL2 oan khi có vật che 1 thanh.

### 21.28. Demo 5 bo: bo 1 ra UNKNOWN, ha nguong "co" dien tro 0,70 -> 0,50 (30/11/2026 toi) [XM, GT]

- Bo 1 (dung) qua TCP: UNKNOWN "chua chac co/thieu R4,R9" (R4 0,61-0,71, R9 0,58-0,67; anh mau 0,81-0,99).
  Camera dung cau hinh (v4l2-ctl), do net vung R9 khong giam; anh ngả hong, vach dien tro nhat hon. Nguoi dung vua doi cu sac.
- Tro thieu that cao nhat 0,36 (14 anh thieu_*, b5_thieu_r) ⇒ ha `edge_present_thr` 0,70 -> 0,50 (nguoi dung dong y),
  `edge_missing_thr` giu 0,42. Ban cu: `outputs/backups/config_co_hop_DRAFT_before_thr050_20261130.json`,
  Pi `~/pcb_backups/config_co_hop_DRAFT_before_thr050_20261130.json`. Da dua len Pi, restart pcb-tcp.
- Anh live: `ffi/datasets/2026-11-30_live_visual/` (TAP PHAT TRIEN), test `LiveVisualTests` (hien FAIL - xem duoi).
- Sau khi ha nguong, bo 1 van UNKNOWN: `ORIENTATION_UNCERTAIN:U1` - khe dung 0,82 / xoay 0,64 (chenh 0,18 < 0,20).
  Moi anh mau khac: dung 0,94-1,00, chenh >= 0,29; nguoc chenh <= -0,32. Trong khe U1 co bong toi la ⇒ GT: anh sang
  (huong/do sang den hop) da doi. KHONG ha `notch_min_gap`; can khoi phuc anh sang nhu luc chup mau.
- Test loi co tu truoc (van loi voi config goc): test_p2_usb_profile missing=3, test_raw_orientation my_photo-10,
  test_orientation (thieu board_ok.jpg).

### 21.29. Demo 5 bo qua TCP that (30/11/2026 toi) + sua do vi tri o chu so LED [XM, GT]

- Ket qua (kiem tra mu cho bo 3 va bo 1): bo 1 PASS + LED PASS; bo 2 FAIL1 U1,U2; bo 3 FAIL1 DS1; bo 4 FAIL1 thieu R1-R9
  (diem tro 0,12-0,26); bo 5 PASS + LED FAIL2 "giong so 8 nhung thieu thanh f". Anh: `ffi/datasets/2026-11-30_live_visual/`.
- U1 `notch_min_gap` 0,20 -> 0,10 (nguoi dung yeu cau): U1 dung live chenh 0,17-0,22 (khe ban/anh sang); U1 nguoc s0 <= 0,57
  (< notch_min_score 0,8). Kiem chung sau sua: bo 2 that -> U1 reversed (0,41/0,82).
- LED bo 5 lan dau UNKNOWN: o chu so lech dy ~24 px > `refine_margin` 20; "light" bao hoa dung o cho thanh d mo (0,6).
  Sua: `refine_margin` 32 + `refine_crisp` (do tinh +-6 px theo do ro). Test `test_faulty_led_shifted_24px_is_fail2`
  (`ffi/datasets/2026-11-30_led/hong_02`). TCP that sau sua: FAIL2 4,5 s. Pi backup `function_test_before_crisp_refine_20261130.py`.
- Gap tren duong: camera_guide mo tren Pi chiem camera ("Device or resource busy"); Wi-Fi laptop cung dai 192.168.1.x lam
  192.168.1.100 di nham duong -> dung 169.254.49.36; nguon thanh kep chap chon -> LED dung so 8 -> FAIL2 dung hien tuong.
- Chua kiem chung [GT]: bo dung voi code LED moi qua TCP (chi replay som_01); "LED LED" lap chu trong defect held_too_long.

### 21.30. Noi nguong cho bang tai lech + chot an toan can anh (30/11/2026 toi) [XM, GT]

- Nguoi dung cho phep noi nguong (bang tai se lech). Doi chieu toan bo anh that (co_hop, 5_bo, tcp_live, live_visual):
  U1 `notch_min_score` 0,80 -> 0,70 (U1 dung thap nhat 0,81; U1 nguoc cao nhat 0,57). U2 `white_mark_ok_shift` 0,25 /
  `white_mark_reversed_shift` 0,33 (cu 0,15/0,25 viet cung; U2 dung lech 0,00-0,15, U2 nguoc 0,43-0,47) - them doc tu config.
- LOI THAT: anh bo 4 TCP (thieu R) chay tren laptop bo sot R4: tach bo `dark_tray` that bai (vien khay tren sang > nguong),
  SIFT du phong cho ti le 1,40 ma van "ok". Sua: (a) `find_board_dark_tray` thu nguong 0,9*Otsu roi Otsu CHI khi nguong
  dau that bai; (b) `align_scale_range` [0,8, 1,2] trong profile: ti le ngoai khoang -> ALIGNMENT_UNCERTAIN.
  Ti le phep can dung tren anh that: 0,90-1,11.
- Thu bien doi (dich +-30 px, xoay +-3 do tren anh that 5 bo; chan doan, khong thay anh that): chot ti le chan 2 phep can
  sai (1,36-1,46). Con 1 ca DS1 nguoc doc thanh dung (b3, -30,-30, 3 do): `find_dp` lay vong tron manh nhat; thu so do sang
  / tuong phan hai goc deu lam hong anh that (u1_nguoc_02, ds1_nguoc_02) -> HOAN LAI, ghi nhan rui ro [GT].
- Pi backup `~/pcb_backups/before_robust_20261130/`. Bo 1 TCP sau doi: PASS (ti le 1,058).

### 21.31. App master gui stage "function" (03/12/2026) [XM logic, GT giao dien]

- Sua trong repo nhom `C:/Users/Admin/Graduate_project` (CHUA commit/push): `UI/comm/pi_link.py` (tham so `stage`,
  TIMEOUT["function"] 25 s), `UI/ui/master_app.py` (`_inspect(stage=)`, `_func_test` chi chay khi linh kien DAT, ha xi lanh 2
  -> cho FUNC_SETTLE_MS 1000 -> inspect stage function -> thu xi lanh 2; xi lanh 2 mac dinh thu). Ghi chu chi tiet:
  `Graduate_project/UI/THAY_DOI_KET_NOI_PI_20261203.md`. Ban goc: `outputs/backups/app_master_before_stage_20261203/`.
- Thu PiClient khong giao dien voi Pi that: TX co "stage", Pi tra lai stage function. Chua bam thu tren giao dien voi mach that.

### 21.32. Giao thuc nhom chot: stage visual, led_last_digit, LED khong sang = FAIL2 (03/12/2026) [XM]

- Phan hoi visual co `"stage":"visual"` KHI request co truong stage; request khong stage giu y nhu cu (app cu khong doi).
- Phan hoi function co `led_last_digit` = so cuoi LED hien ro (null neu chua doc duoc so nao).
- Nguoi dung chon "tach 2 loai": LED TAT HAN suot thoi gian cho (PLC da cap nguon) -> FAIL2 `led_off`, defect
  "LED khong sang (da cap nguon nhung khong thanh nao sang)". Camera khong nhin ro (can loi, mo, chap chon, khay trong,
  het video) van la `status:error`. Luat `_led_is_off` trong `function_test.py` (chi doi UNKNOWN
  `no_stable_digit_in_start_window`): co phep can + do duoc vi tri o chu so, >= 20 khung, moi khung "blank", light refine
  < 0,5, va vung rong +-100 px quanh o chu so co < 0,2 % diem sang (gray > off + 0,5*(on-off)).
  Do tren anh that: LED tat (bo 1 blind11, `ffi/datasets/2026-11-30_led/tat_01`) 0,04 %; LED sang (hong_01, som_01,
  hong_02) thap nhat 3,6 %. Phat lai tat_01 qua `run_function_test` -> FAIL led_off.
- Het lap "LED LED" trong defect "dung o so X qua lau" (describe_led bo chu LED, server them).
- Test moi trong `tests/test_function_test.py` (LedOffRealFrameTests + 4 test phan hoi). Toan bo: 133 test, chi con 3 loi
  cu (test_orientation thieu board_ok.jpg, p2 missing=3, raw_orientation my_photo-10).
- Pi backup `~/pcb_backups/before_led_off_20261203/`; da trien khai, TCP that: stage visual tra lai dung, request cu khong
  doi (khay trong -> error). CHUA thu FAIL2 led_off truc tiep voi bo that (can dat bo, khong cap nguon, gui stage function).
