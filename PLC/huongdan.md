# Hướng dẫn: MANUAL chạy băng tải tự dừng khi PCB tới CB2

**Mục tiêu:** ở chế độ MANUAL, khi giữ nút chạy băng tải (M22), PCB tới CB2 thì **băng tự dừng ngay**, giống AUTO,
kể cả khi người vận hành vẫn đang giữ nút. Cần như vậy để PCB dừng đúng vị trí gắp, dùng để **teach điểm Pick** cho
robot.

Áp dụng trên chương trình **v13** (`M1M2M3_FX0N_v13.csv`). Sửa xong lưu thành **v14**.

---

## 1. Hiện trạng

| Chế độ | CB2 thấy PCB thì |
|---|---|
| AUTO (M18) | Băng **dừng ngay**: M213 bị xóa khi M209 = 1 |
| MANUAL (M22) | Băng **vẫn chạy** tới khi thả nút: nhánh M22 không xét CB2 |

Rung điều khiển **Y2 (chạy băng tải)** trong v13, từ step 466:

```
466 LD  M34      ; đang Dừng
467 AND M22      ; PC giữ nút chạy băng (thử tay)
468 ANI M24      ; không hạ nguồn thử tay
469 AND M208     ; tiếp điểm (XL2) đang nâng
470 OR  M220     ; ── nhánh AUTO: M3 băng tải chạy
471 LD  M222     ; ── nhánh băng chạy sớm khi Start
472 ANI M206
473 ORB
474 AND X000     ; không dừng khẩn
475 ANI M30      ; không lỗi
476 OUT Y002     ; chạy băng tải
```

## 2. Cần sửa: thêm 1 tiếp điểm

Thêm **tiếp điểm thường đóng M209** nối tiếp ngay sau `AND M208`, **chỉ trên nhánh MANUAL** (nhánh M34 / M22):

```
466 LD  M34
467 AND M22
468 ANI M24
469 AND M208
470 ANI M209     ; ← THÊM: CB2 đã thấy PCB thì cắt nhánh thử tay
471 OR  M220     ; (các step sau tăng thêm 1, nội dung giữ nguyên)
472 LD  M222
473 ANI M206
474 ORB
475 AND X000
476 ANI M30
477 OUT Y002
```

- **M209** = "B2 đã chuẩn hóa mức", tức tín hiệu X11 đã xét đảo mức theo M401. Đây cũng là bit nhánh AUTO đang dùng để
  dừng ở CB2, nên MANUAL và AUTO sẽ dừng cùng một vị trí.
- **Không** đặt M209 vào nhánh M220 / M222: AUTO giữ nguyên như cũ.
- Khi CB2 đang có PCB thì giữ nút cũng không chạy băng được. Phải lấy PCB ra trước. Đây là hành vi mong muốn.

Trong GX Works2 (dạng ladder): ở rung **"Y2: chay bang tai"**, chèn một tiếp điểm **thường đóng (–|/|–) M209** ngay sau
tiếp điểm **M208**, trước điểm nối song song với **M220**.

## 3. Phía PC

App master (`UI/ui/master_plc.py`) **đã có lớp phụ**:
- giữ nút mà CB2 sáng thì app tự nhả M22;
- CB2 đang có PCB thì app không gửi M22.

Lớp phụ này dừng trễ khoảng 0,3–0,4 s vì PC đọc PLC mỗi 0,25 s. Vì vậy **vẫn cần sửa ladder** để PLC dừng ngay. Bên PC
**không phải sửa gì thêm**, địa chỉ bit giữ nguyên.

## 4. Cách thử sau khi nạp

| # | Thử | Đạt khi |
|---|---|---|
| 1 | MANUAL, đặt PCB đầu băng, giữ nút chạy băng **không thả** | Băng dừng ngay khi CB2 sáng; PCB dừng tại CB2 |
| 2 | PCB đang ở CB2, giữ nút lần nữa | Băng **không chạy** |
| 3 | Lấy PCB ra, giữ nút | Băng chạy lại bình thường |
| 4 | Giữ nút khi chưa có PCB, thả nút giữa chừng | Băng dừng khi thả, như trước |
| 5 | Chạy AUTO 1 chu kỳ (khi có khí nén) | Giống v13: dừng ở CB1, rồi tới CB2 dừng; không báo lỗi |
| 6 | So vị trí PCB dừng ở thử 1 với vị trí dừng ở AUTO (thử 5) | Gần như trùng nhau |

## 5. Bàn giao

1. Xuất chương trình đã sửa thành `PLC/M1M2M3_FX0N_v14.csv` và `PLC/M1M2M3_FX0N_v14_COMMENT.csv`. Giữ nguyên các file
   v13.
2. Nếu có đổi bảng địa chỉ thì thêm `PLC/dia_chi_v14.py`. Thay đổi này **không** thêm bit mới, nên có thể chép từ v13 và
   chỉ đổi tên phiên bản trong chú thích.
3. Cập nhật `PLC/README.md`: ghi v14 là bản hiện hành, nói rõ "MANUAL chạy băng (M22) tự dừng khi CB2 thấy PCB (M209)".
4. Báo lại kết quả 6 mục thử ở trên. Sau đó bên app mới teach lại điểm **Pick** (điểm "Pick" / "Upper pick" trong
   `UI/data/points.json`).
