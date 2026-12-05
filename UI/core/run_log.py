"""
run_log.py — GHI LOG RA FILE để xem lại / phân tích lỗi sau buổi chạy (kể cả chạy trên máy khác rồi push lên git).
-------------------------------------------------------------------------------
    data/logs/2026-12-05.log     mỗi ngày 1 file văn bản UTF-8, ghi nối tiếp (mở app nhiều lần vẫn chung 1 file)

Nội dung:
  - mọi dòng Log của app master (tab Vận hành + tab Robot, đúng như trên màn hình);
  - [PLC]   bit PLC thay đổi (cảm biến, cờ, trạng thái, mã lỗi) — chỉ ghi file, không hiện trên Log;
  - [AUTO]  chuỗi AUTO chuyển bước;
  - [DUMP]  khi robot / AUTO dừng vì lỗi: các dòng UART PC ↔ STM32 trong ~10 s trước đó + toàn bộ trạng thái PLC.

Lỗi ghi file (ổ đầy, file bị khóa...) không bao giờ làm app dừng: chỉ bỏ qua.
"""

import os
import threading
from datetime import datetime

from core.paths import DATA_DIR

DEFAULT_LOG_DIR = os.path.join(DATA_DIR, "logs")


class RunLog:
    def __init__(self, folder=DEFAULT_LOG_DIR):
        self.folder = folder
        self._lock = threading.Lock()
        self.error = None                         # lỗi ghi gần nhất (để GUI báo 1 lần)

    def path(self, day=None):
        return os.path.join(self.folder, f"{day or datetime.now():%Y-%m-%d}.log")

    def write(self, level, message, source=""):
        """1 dòng: 'HH:MM:SS.mmm [LEVEL] [nguồn] nội dung'. Nội dung nhiều dòng được thụt vào."""
        now = datetime.now()
        head = f"{now:%H:%M:%S}.{now.microsecond // 1000:03d} [{level:<5}]" + (f" [{source}]" if source else "")
        text = str(message).replace("\r", "").replace("\n", "\n" + " " * 21)
        self._append(now, f"{head} {text}\n")

    def block(self, title, lines):
        """Khối nhiều dòng (vd UART trước lúc lỗi): tiêu đề + từng dòng thụt vào."""
        now = datetime.now()
        body = "".join(f"    {ln}\n" for ln in lines) or "    (trống)\n"
        self._append(now, f"{now:%H:%M:%S}.{now.microsecond // 1000:03d} [DUMP ] ===== {title} =====\n{body}")

    def _append(self, now, text):
        try:
            with self._lock:
                os.makedirs(self.folder, exist_ok=True)
                with open(self.path(now), "a", encoding="utf-8", newline="\n") as f:
                    f.write(text)
            self.error = None
        except OSError as e:
            self.error = str(e)
