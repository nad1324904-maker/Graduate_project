# PCB Inspection — sơ đồ thư mục và lệnh hay dùng

Kiểm tra lắp ráp PCB bằng Python + OpenCV trên Raspberry Pi 5 (camera USB cố định,
khay đen, đèn LED trắng). Quy tắc làm việc: [AGENTS.md](AGENTS.md). Lịch sử và trạng
thái chi tiết: [docs/CODEX_HANDOFF.md](docs/CODEX_HANDOFF.md) (mục 21.x là mới nhất).

## Thư mục

```
PCB/
├─ core/                  code lõi: align, check_presence, check_orientation,
│                          locate_components, make_config (import: from core.align import ...)
├─ inspection_pipeline/   pipeline + server Pi
│   ├─ tcp_server.py          server TCP cổng 5000 (ping / capture / inspect)
│   ├─ camera.py              đặt thông số camera, chụp fswebcam, xoay ảnh
│   ├─ capture_dataset.py     chụp bộ dữ liệu có đánh số + manifest.csv
│   ├─ engine.py, run.py      luồng căn chỉnh → có/thiếu → chiều
│   ├─ live.py, stability.py  preview + đo ổn định
│   └─ config_raw.json        profile CŨ (ảnh gốc ffi/raw.jpg, xoay 90° CW)
├─ led_counter/           module đếm LED 7 đoạn (chưa nối vào pipeline)
├─ tools/                 công cụ chạy tay
│   ├─ camera_guide.py        khung canh vị trí bo (GUI, chạy trên Pi)
│   ├─ pi_tcp_test_ui.py      giao diện PC thử server Pi (có Pi giả lập)
│   ├─ annotate_and_compare.py, undistort_board.py
├─ tests/                 unittest (tự bỏ qua khi thiếu ảnh)
├─ ffi/                   DỮ LIỆU
│   ├─ raw.jpg                ảnh gốc profile cũ (config_raw.json trỏ vào — giữ nguyên chỗ)
│   ├─ datasets/              bộ ảnh của setup cố định (mỗi bộ có manifest.csv + config nháp)
│   │   ├─ 2026-11-27_fixed/      chưa chấm U2
│   │   ├─ 2026-11-27_fixed_dot/  U2 có chấm trắng (camera cũ, không hộp)
│   │   └─ 2026-11-29_co_hop/     có hộp che — PROFILE HIỆN HÀNH (config_co_hop_DRAFT.json)
│   ├─ legacy/                ảnh/kết quả của setup cũ và các đợt thử (dùng cho test hồi quy)
│   │   └─ configs/           config.json, rois.json, truth.json cũ (AGENTS.md: không tự ý sửa)
│   └─ tcp_runs/              (chỉ trên Pi) kết quả mỗi lần inspect qua TCP
├─ docs/                  CODEX_HANDOFF (nhật ký bàn giao), PROJECT_MAP, KIEM_THU, PI_TCP_PROTOCOL, ...
├─ outputs/               báo cáo/chẩn đoán theo ngày; outputs/backups/ = bản sao lưu code
├─ archive/               script thử nghiệm cũ, UI cũ — không dùng nữa
└─ AGENTS.md, README.md, requirements.txt
```

Quy ước: ảnh mới luôn vào `ffi/datasets/<ngày>_<tên>/`; không ghi đè ảnh gốc; bản sao
lưu code vào `outputs/backups/<tên>_<ngày>/`; script thử tạm để ngoài project hoặc
`archive/`, không để trong `.venv/`.

## Lệnh hay dùng

Trên laptop (thư mục gốc):

```bash
.venv/Scripts/python -B -m unittest discover -s tests          # toàn bộ test
python core/check_presence.py <anh_goc> <anh_moi>               # công cụ cũ vẫn chạy trực tiếp
python tools/pi_tcp_test_ui.py                                  # UI thử server Pi
```

Kết nối Pi (dây LAN thẳng): Pi `192.168.1.100` (còn `169.254.49.36`), laptop dùng IP dự phòng `192.168.1.10`;
`ssh -i ~/.ssh/id_ed25519 pi@192.168.1.100`, app master/TCP: `192.168.1.100:5000`.

Trên Pi (`~/PCB`):

```bash
# khung canh vị trí bo (thoát bằng q trước khi chụp)
python3 tools/camera_guide.py --camera /dev/video0 --width 1920 --height 1080 --guide 325 43 1031 998
# chụp bộ dữ liệu (phơi sáng tay cố định)
python3 -B inspection_pipeline/capture_dataset.py --out ffi/datasets/<ngay>_<ten>
```

Server TCP tự chạy khi bật Pi (dịch vụ systemd `pcb-tcp`, profile có hộp che):

```bash
sudo systemctl status pcb-tcp        # trạng thái; journalctl -u pcb-tcp -f để xem log
sudo systemctl stop pcb-tcp          # BẮT BUỘC trước khi chụp dataset / mở camera_guide
sudo systemctl start pcb-tcp         # chạy lại sau khi chụp xong
```

Camera treo (không ra khung hình): rút cắm lại USB, hoặc

```bash
d=$(grep -l 4a55 /sys/bus/usb/devices/*/idProduct | head -1 | xargs dirname); sudo sh -c "echo 0 > $d/authorized; sleep 2; echo 1 > $d/authorized"; sleep 5
```
