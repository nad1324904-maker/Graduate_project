# Raspberry Pi — kiểm tra PCB bằng xử lý ảnh

Raspberry Pi kiểm tra PCB theo lệnh của PC (app master trong `UI/`) và trả kết quả:

| Kết quả | Ý nghĩa |
|---|---|
| `PASS` | PCB đạt |
| `FAIL1` | **Lỗi 1 — linh kiện / ngoại quan** (thiếu, lệch linh kiện… thấy qua ảnh chụp) |
| `FAIL2` | **Lỗi 2 — chức năng**: khi PLC hạ xi lanh 2 cấp nguồn cho PCB, LED 7 đoạn trên PCB phải đếm 0 → 9 |

PC là master: Pi **không tự chạy**, chỉ làm khi nhận lệnh và luôn trả lời.

**Hướng dẫn nối dây mạng, đặt IP và kết nối từ app master:** xem [HUONG_DAN_KET_NOI.md](../HUONG_DAN_KET_NOI.md).

---

## 1. Công cụ thử: `pi_tcp_test_ui.py`

Do người phụ trách xử lý ảnh viết và đã thử với Pi thật. Chạy trên PC, đóng vai PC master để thử riêng server trên Pi.

```bash
pip install customtkinter pillow
cd "Raspberry Pi"
python pi_tcp_test_ui.py
```

| Khung | Chức năng |
|---|---|
| **Connection Settings** | IP (mặc định `192.168.1.100`), Port `5000`, Connect. **Test Connection**: chưa Connect thì chỉ kiểm tra cổng TCP có mở; đã Connect thì gửi `ping`, đo thời gian khứ hồi |
| **Camera Test** | **Capture Image**: Pi chụp, gửi ảnh JPEG về |
| **Inspection Result** | **Start Inspection**: PASS / FAIL1 / FAIL2, thời gian xử lý ảnh trên Pi, tổng thời gian PC đo, JSON phản hồi |
| **Statistics** | Tổng số, PASS / FAIL1 / FAIL2, tỉ lệ đạt |
| **Communication Monitor** | Mọi gói gửi (TX) / nhận (RX) |

---

## 2. Giao thức PC ↔ Pi

- **TCP/IP**, **Pi là server** (cổng **5000**), PC là client và giữ một kết nối suốt phiên làm việc.
- **Khung gói** (cả hai chiều): `[4 byte big-endian: độ dài JSON][JSON UTF-8]`.
  Nếu JSON có `"image_size": N` thì **N byte JPEG thô** nối ngay sau JSON.
- Mỗi lệnh có `"id"` tăng dần. Pi **gửi lại đúng `"id"`** đó; PC bỏ qua phản hồi có `id` cũ (đến muộn sau khi đã quá
  thời gian chờ).
- **Hỏi – đáp tuần tự:** PC chỉ gửi lệnh mới sau khi đã nhận phản hồi (hoặc quá thời gian chờ) của lệnh trước.

| PC gửi | Pi trả lời | Chờ tối đa |
|---|---|---|
| `{"id":1,"cmd":"ping"}` | `{"id":1,"cmd":"ping","status":"ok"}` | 3 s |
| `{"id":2,"cmd":"capture"}` | `{"id":2,"cmd":"capture","status":"ok","image_size":N}` + N byte JPEG | 10 s |
| `{"id":3,"cmd":"inspect"}` | `{"id":3,"cmd":"inspect","status":"ok","result":"PASS"\|"FAIL1"\|"FAIL2","process_time_ms":123.4, …}` | 20 s |
| lỗi bất kỳ | `{"id":N,"status":"error","message":"…"}` | — |

- Phản hồi `inspect` được thêm **trường tùy ý** (vd `"defect": "thieu linh kien R12"`, `"led_last_digit": 4`). App
  master in các trường này ra Log và thẻ "Camera" (dòng nguyên nhân dưới Kết luận).
- **Nên** cho `inspect` gửi kèm ảnh đã dùng để kết luận (`"image_size": N` + JPEG). App master sẽ hiện ảnh đó cạnh kết
  quả. Không gửi kèm cũng được, khi đó master chỉ hiện ảnh của lần `capture` gần nhất.
- Giới hạn: JSON ≤ 1 MB, ảnh ≤ 20 MB. Sai khung (độ dài vô lý, không phải JSON) thì PC coi là mất kết nối.
- Khi rảnh, app master tự gửi `ping` khoảng 5 s một lần để phát hiện Pi treo / rớt mạng. Server trên Pi phải luôn trả
  lời `ping`.

---

## 3. Kiểm tra 2 lần: `stage` (Pi đã hỗ trợ từ 03/12/2026)

| PC gửi | Khi nào | Pi trả lời |
|---|---|---|
| `{"id":3,"cmd":"inspect"}` | app cũ (không có `stage`) | như cũ: chạy kiểm tra ngoại quan, phản hồi **không** có trường `stage` |
| `{"id":3,"cmd":"inspect","stage":"visual"}` | PCB **chưa** cấp nguồn | `"stage":"visual"`, `result` `PASS` \| `FAIL1` (+ `defect`, ảnh JPEG) |
| `{"id":4,"cmd":"inspect","stage":"function"}` | đã hạ xi lanh 2 cấp nguồn | `"stage":"function"`, `result` `PASS` \| `FAIL2` (+ `defect`, `led_last_digit`, ảnh) |

- Bước `visual` không bao giờ trả `FAIL2`, bước `function` không bao giờ trả `FAIL1`.
- `led_last_digit`: số cuối cùng LED hiển thị rõ (0–9), `null` nếu chưa đọc được số nào.
- **PASS** (bước function): thấy LED đếm đủ **1 vòng 10 số**, bắt đầu từ số bất kỳ (không cần từ 0).
- **FAIL2**:
  - LED đếm sai thứ tự, hoặc đứng ở một số quá lâu.
  - LED hiển thị hình không phải số, ví dụ "giống số 8 nhưng thiếu thanh f".
  - LED **tắt hẳn** suốt thời gian chờ: `defect` "LED không sáng (đã cấp nguồn nhưng không thanh nào sáng)".
- **Không chắc chắn** (Pi không nhìn rõ): trả `{"status":"error","message":...}` và **không** phân loại PCB. Các trường hợp:
  - khay trống, hoặc căn ảnh thất bại;
  - ảnh mờ hoặc chập chờn;
  - camera lỗi.
- Bước `function` dùng lại phép căn ảnh của lần `visual` gần nhất, trong vòng 5 phút. Lúc cấp nguồn, đầu kim che mép bo
  nên Pi không tự căn lại. Vì vậy **phải chạy `visual` trước `function` trên cùng PCB**, và giữa hai bước PCB không
  được xê dịch.

Thời gian đo trên Pi thật (30/11–03/12/2026):

| Bước | Thời gian |
|---|---|
| `visual` | 2,5–5,6 s |
| `function` PASS | 8,4–10,6 s (mỗi số khoảng 0,68 s) |
| `function` FAIL2 (hình sai) | 3,7–4,5 s |
| `function` FAIL2 (đứng yên / LED tắt) | khoảng 4–6 s |
| `function` lâu nhất | khoảng 15 s (giới hạn quan sát 14 s), dưới mức chờ 20 s của app |

---

## 4. Code xử lý ảnh trên Pi: `pcb_server/`

Bản sao repo riêng của người phụ trách xử lý ảnh (repo `PCB`, commit `2bb48a9`, 03/12/2026). Gồm code, test, công cụ,
tài liệu và bộ ảnh hiện hành. Code chạy trên Pi (`/home/pi/PCB`) cùng nội dung với bản này (trong repo nhóm, mọi file văn bản lưu xuống dòng LF).

| Đường dẫn | Nội dung |
|---|---|
| `inspection_pipeline/tcp_server.py` | server TCP cổng 5000 (giao thức ở mục 2–3) |
| `inspection_pipeline/run.py`, `engine.py`, `camera.py` | quy trình kiểm tra ngoại quan, điều khiển camera USB |
| `inspection_pipeline/function_test.py`, `led_counter/` | bước `function`: đọc LED 7 đoạn, quyết định PASS / FAIL2 |
| `core/` | căn ảnh, kiểm tra có/thiếu linh kiện, kiểm tra chiều IC |
| `ffi/datasets/2026-11-29_co_hop/` | **profile hiện hành** (`config_co_hop_DRAFT.json`, ảnh gốc `ref_01.jpg`) cho hộp che có đèn |
| `ffi/datasets/` (các thư mục khác) | ảnh thật đã dùng để chỉnh và kiểm chứng ngưỡng (mạch đúng, ngược IC, thiếu điện trở, ảnh live) |
| `tools/` | công cụ trên PC: khoanh vùng linh kiện, căn khung camera (`camera_guide.py`), thử TCP |
| `tests/` | kiểm thử tự động (`python -m unittest discover -s tests`) |
| `docs/CODEX_HANDOFF.md` | nhật ký kỹ thuật: mọi lần đổi ngưỡng / thuật toán, lý do, kết quả đo |
| `AGENTS.md`, `README.md` | quy tắc làm việc và sơ đồ thư mục của repo PCB |
| `pcb-tcp.service` | dịch vụ systemd tự chạy server khi Pi khởi động |

**Không đưa lên** vì quá nặng (khoảng 900 MB): `ffi/legacy/` (dữ liệu setup cũ), `outputs/` (kết quả thử cũ), video LED
`ffi/datasets/2026-11-30_led/`. Do đó, chạy test trong bản này:
- `test_co_hop_profile`, `test_tcp_response` đạt hết. `test_function_test` đạt; 6 test cần video LED được bỏ qua.
- Khoảng 18 test của các setup cũ (`test_orientation`, `test_raw_orientation`, `test_u2_orientation_safety`,
  `test_presence_new_background`, `test_live_stability`...) báo lỗi **vì thiếu ảnh cũ**, không phải lỗi code. Muốn chạy
  đủ thì lấy dữ liệu từ máy người phụ trách xử lý ảnh.

Cài và chạy trên Pi (Raspberry Pi OS, camera USB `/dev/video0`):

```bash
sudo apt install python3-opencv python3-numpy v4l-utils     # hoặc: pip install -r requirements.txt
cp -r pcb_server /home/pi/PCB
cd /home/pi/PCB
python3 -B inspection_pipeline/tcp_server.py --camera /dev/video0 --port 5000         --config ffi/datasets/2026-11-29_co_hop/config_co_hop_DRAFT.json
```

Chạy như dịch vụ:

```bash
sudo cp pcb-tcp.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now pcb-tcp
sudo systemctl restart pcb-tcp          # sau mỗi lần sửa code / config
```

- Mỗi lần kiểm tra, Pi lưu `result.json` và ảnh vào thư mục `run_id` (trường `run_id` trong phản hồi) để tra lại.
- Khi server đang chạy thì camera bị giữ. Muốn chạy công cụ khác dùng camera, phải dừng dịch vụ trước:
  `sudo systemctl stop pcb-tcp`.
- Không sửa ngưỡng trong `config_co_hop_DRAFT.json` khi chưa thử lại bằng ảnh thật. Mỗi ngưỡng đã được chỉnh theo ảnh
  thật, ghi trong các trường `*_note`.
