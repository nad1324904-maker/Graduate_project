"""paths.py — Thư mục dữ liệu chung (points.json, programs.json, robot_config.json) nằm ở gốc dự án."""
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT_DIR, "data")
PID_DIR = os.path.join(os.path.dirname(ROOT_DIR), "Du_lieu_PID")   # CSV đồ thị PID (tab Giám sát → Lưu CSV)
