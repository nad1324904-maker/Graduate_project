# Du_lieu_PID — dữ liệu đồ thị bám quỹ đạo (PID) để viết báo cáo

File CSV xuất từ tab **Robot → Giám sát → 💾 Lưu CSV** (tên mặc định kèm bộ PID đang dùng: `trace_<trục>_Kp.._Ki.._Kd.._DB.._<ngày>_<giờ>.csv`).

Cột: `t (s)`, `dich`, `dat`, `thuc`, `sai so`, `v dat`, `v thuc` — đơn vị ° (J1/J2/J3) hoặc mm (Z). Khoảng 60 s gần nhất của trục đang chọn.

Nên đặt tên gợi nhớ khi lưu, vd `trace_J1_Kp2.5_Ki0_Kd0.1.csv`, để biết file ứng với bộ PID nào.
