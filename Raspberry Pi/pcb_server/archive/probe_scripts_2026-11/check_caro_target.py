"""Kiem tra muc tieu trong anh that; khong uoc luong he so camera tu mot anh."""
from pathlib import Path
import hashlib
import json
import time
import cv2
import numpy as np

source = Path('ffi/caro-test.jpg')
digest = hashlib.sha256(source.read_bytes()).hexdigest()
im = cv2.imread(str(source))
if im is None:
    raise RuntimeError('Khong doc duoc anh')
h, w = im.shape[:2]
scale = min(1., 1000 / w)
small = cv2.resize(im, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
attempts = []
visual = small.copy()
for preprocessing, g in [('gray', gray), ('blur_sigma_2', cv2.GaussianBlur(gray, (0, 0), 2))]:
    for pattern in ((7, 6), (9, 6), (8, 5), (5, 4)):
        start = time.perf_counter()
        found, corners = cv2.findChessboardCornersSB(g, pattern, flags=cv2.CALIB_CB_NORMALIZE_IMAGE)
        attempts.append({'pattern_internal_corners': list(pattern), 'preprocessing': preprocessing,
                         'found': bool(found), 'seconds': round(time.perf_counter() - start, 3)})
        print(attempts[-1], flush=True)
        if found:
            cv2.drawChessboardCorners(visual, pattern, corners, found)

found_any = any(a['found'] for a in attempts)
visual = cv2.copyMakeBorder(visual, 65, 0, 0, 0, cv2.BORDER_CONSTANT)
cv2.putText(visual, 'CARO HOA VAN - PCB CHE PHAN LON VUNG GIUA', (12, 24),
            cv2.FONT_HERSHEY_SIMPLEX, .65, (0, 220, 255), 2, cv2.LINE_AA)
cv2.putText(visual, 'DETECTED' if found_any else 'KHONG TIM THAY CAC MAU CHESSBOARD DA THU',
            (12, 51), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 220, 255), 2, cv2.LINE_AA)
preview = Path('ffi/caro_test_kiem_tra.jpg')
if not cv2.imwrite(str(preview), visual):
    raise RuntimeError('Khong ghi duoc anh kiem tra')
report = {'input': str(source), 'input_sha256': digest, 'image_size': [w, h],
          'opencv_version': cv2.__version__, 'detector': 'findChessboardCornersSB',
          'detection_width': small.shape[1], 'attempts': attempts,
          'calibration_performed': False,
          'limitations': ['only the listed pattern dimensions and preprocessing were tested',
                          'decorative cloth is not a verified flat calibration target',
                          'PCB occludes the central pattern; only one camera view is available'],
          'preview': str(preview)}
Path('ffi/caro_test_kiem_tra.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
assert hashlib.sha256(source.read_bytes()).hexdigest() == digest
print('Source preserved; no calibration file created.', flush=True)
