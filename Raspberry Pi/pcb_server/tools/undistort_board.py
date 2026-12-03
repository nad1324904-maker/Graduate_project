"""Thu giam meo radial tu hai canh PCB; KHONG thay the hieu chuan camera.

python undistort_board.py ffi/test.jpg --rotate 90 --out ffi/test_khu_meo.png
Khong sua anh goc, config hoac pipeline kiem tra. He so chi dung cho anh nay.
"""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def board_boundary(img):
    """Tach bo mau am, ke ca mau hong do anh sang; chi dung de do duong bien."""
    h, w = img.shape[:2]
    scale = min(1.0, 900 / w)
    small = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    mask = (cv2.inRange(hsv, (0, 30, 100), (35, 255, 255)) |
            cv2.inRange(hsv, (160, 30, 100), (180, 255, 255)))
    # Bo vung sat mep anh: den vong/khung camera co the cung mau voi bo.
    sh, sw = mask.shape
    mask[:int(.05 * sh)] = 0
    mask[int(.95 * sh):] = 0
    mask[:, :int(.1 * sw)] = 0
    mask[:, int(.9 * sw):] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        raise ValueError('Khong tim thay duong bien bo mau am.')
    contour = max(contours, key=cv2.contourArea)
    if not .15 < cv2.contourArea(contour) / (sw * sh) < .85:
        raise ValueError('Vung bo khong du lon/ro de uoc luong meo.')
    hull = cv2.convexHull(contour)
    corners = None
    for epsilon in (.01, .015, .02, .025, .03, .04, .05):
        polygon = cv2.approxPolyDP(hull, epsilon * cv2.arcLength(hull, True), True)
        if len(polygon) == 4:
            corners = polygon.reshape(-1, 2).astype(np.float64) / scale
            break
    if corners is None:
        raise ValueError('Khong tim duoc bon goc bo.')
    center = corners.mean(axis=0)
    corners = corners[np.argsort(np.arctan2(corners[:, 1] - center[1], corners[:, 0] - center[0]))]
    corners = np.roll(corners, -int(np.argmin(corners.sum(axis=1))), axis=0)
    return contour.reshape(-1, 2).astype(np.float64) / scale, corners


def straighten_points(points, coefficient, center, scale):
    """Mo hinh division: p_u = c + (p_d-c)/(1 + coefficient*r_d^2)."""
    offset = (points - center) / scale
    radius2 = np.sum(offset * offset, axis=1)
    return center + offset * scale / (1 + coefficient * radius2[:, None])


def estimate_distortion(points, corners, shape):
    h, w = shape[:2]
    center = np.array([w / 2, h / 2], dtype=np.float64)
    scale = max(w, h)
    lengths = [np.linalg.norm(corners[(i + 1) % 4] - corners[i]) for i in range(4)]
    sides = (0, 2) if lengths[0] + lengths[2] >= lengths[1] + lengths[3] else (1, 3)
    groups = []
    for i in sides:
        a, b = corners[i], corners[(i + 1) % 4]
        vector = b - a
        length = np.linalg.norm(vector)
        delta = points - a
        t = delta @ vector / (length * length)
        distance = np.abs(vector[0] * delta[:, 1] - vector[1] * delta[:, 0]) / length
        group = points[(t > .12) & (t < .88) & (distance < .06 * length)]
        if len(group) < 80 or np.ptp(t[(t > .12) & (t < .88) & (distance < .06 * length)]) < .5:
            raise ValueError('Canh bi che/khong du dai de uoc luong meo.')
        groups.append(group)

    def rms(coefficient):
        errors = []
        for group in groups:
            fixed = straighten_points(group, coefficient, center, scale)
            fixed -= fixed.mean(axis=0)
            _, _, axes = np.linalg.svd(fixed, full_matrices=False)
            errors.append(float(np.sqrt(np.mean((fixed @ axes[-1]) ** 2))))
        return errors

    coefficients = np.linspace(-2, 0, 401)
    coefficient = float(min(coefficients, key=lambda k: np.mean(rms(k))))
    before, after = rms(0), rms(coefficient)
    improvement = 1 - np.mean(after) / max(np.mean(before), 1e-8)
    if coefficient == -2:
        raise ValueError('He so cham gioi han tim kiem; chua co uoc luong dang tin.')
    applied = bool(improvement > .1 and np.mean(before) > 1)
    if not applied:
        coefficient, after, improvement = 0.0, before, 0.0
    return coefficient, center, scale, {
        'method': 'experimental_single_image_division_model',
        'camera_calibrated': False,
        'center_assumption': 'image_center',
        'center_px': center.tolist(), 'normalization_px': scale,
        'division_coefficient': coefficient, 'radial_correction_applied': applied,
        'edge_indices_used': list(sides), 'edge_sample_counts': [len(g) for g in groups],
        'edge_rms_before_px': before, 'edge_rms_after_px': after,
        'edge_rms_reduction_fraction': float(improvement),
        'limitations': ['fit and evaluation use the same two edges; no independent calibration',
                        'physical board aspect ratio is unknown',
                        'component height/parallax and blur are not corrected',
                        'not integrated into component inspection'],
    }


def correct_image(img, coefficient, center, scale):
    h, w = img.shape[:2]
    yy, xx = np.indices((h, w), dtype=np.float32)
    dx, dy = (xx - center[0]) / scale, (yy - center[1]) / scale
    # Nghich dao mo hinh division; he so <= 0 nen biet thuc can luon duong.
    factor = 2 / (1 + np.sqrt(1 - 4 * coefficient * (dx * dx + dy * dy)))
    mx = (center[0] + dx * scale * factor).astype(np.float32)
    my = (center[1] + dy * scale * factor).astype(np.float32)
    return cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def flatten_board(img, corners):
    width = int((np.linalg.norm(corners[1] - corners[0]) + np.linalg.norm(corners[2] - corners[3])) / 2)
    height = int((np.linalg.norm(corners[3] - corners[0]) + np.linalg.norm(corners[2] - corners[1])) / 2)
    # Giu le cho LED/terminal nho ra ngoai mep bo.
    px, py = int(.15 * width), int(.15 * height)
    target = np.float32([[px, py], [px + width, py],
                         [px + width, py + height], [px, py + height]])
    transform = cv2.getPerspectiveTransform(corners.astype(np.float32), target)
    return cv2.warpPerspective(img, transform, (width + 2 * px, height + 2 * py))


def rotate(img, degrees):
    return np.ascontiguousarray(np.rot90(img, -(degrees // 90)))


def comparison(before, after):
    tiles = []
    for img, label in ((before, 'TRUOC KHU MEO (DA CAN 4 GOC)'),
                       (after, 'SAU KHU MEO + CAN 4 GOC')):
        tile = cv2.resize(img, (int(img.shape[1] * 850 / img.shape[0]), 850), interpolation=cv2.INTER_AREA)
        tile = cv2.copyMakeBorder(tile, 55, 0, 0, 0, cv2.BORDER_CONSTANT)
        cv2.putText(tile, label, (12, 34), cv2.FONT_HERSHEY_SIMPLEX, .6, (0, 230, 230), 2, cv2.LINE_AA)
        tiles.append(tile)
    return np.hstack(tiles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image')
    parser.add_argument('--rotate', type=int, choices=(0, 90, 180, 270), default=0,
                        help='xoay ket qua theo chieu kim dong ho')
    parser.add_argument('--out', default='ffi/test_khu_meo.png')
    args = parser.parse_args()
    source, out = Path(args.image), Path(args.out)
    full_path = out.with_name(out.stem + '_toan_anh.png')
    compare_path = out.with_name(out.stem + '_so_sanh.jpg')
    report_path = out.with_suffix('.json')
    if any(p.resolve() == source.resolve() for p in (out, full_path, compare_path, report_path)):
        parser.error('Ket qua khong duoc ghi de anh goc.')
    img = cv2.imread(str(source))
    if img is None:
        parser.error('Khong doc duoc anh: ' + str(source))
    original_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    try:
        points, corners = board_boundary(img)
        coefficient, center, scale, report = estimate_distortion(points, corners, img.shape)
        fixed = correct_image(img, coefficient, center, scale)
        fixed_corners = straighten_points(corners, coefficient, center, scale)
        before = rotate(flatten_board(img, corners), args.rotate)
        after = rotate(flatten_board(fixed, fixed_corners), args.rotate)
    except ValueError as exc:
        parser.error(str(exc))
    out.parent.mkdir(parents=True, exist_ok=True)
    for path, image in ((out, after), (full_path, rotate(fixed, args.rotate)),
                        (compare_path, comparison(before, after))):
        if not cv2.imwrite(str(path), image):
            raise RuntimeError('Khong ghi duoc anh: ' + str(path))
    report.update({'input': str(source), 'input_sha256': original_hash,
                   'input_size': [img.shape[1], img.shape[0]], 'rotate_cw_deg': args.rotate,
                   'board_corners_input': corners.tolist(),
                   'board_corners_corrected': fixed_corners.tolist()})
    report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    if hashlib.sha256(source.read_bytes()).hexdigest() != original_hash:
        raise RuntimeError('Anh goc da thay doi trong khi xu ly.')
    print('THU NGHIEM - chua hieu chuan camera; khong ket luan linh kien.')
    print(f"RMS hai canh: {np.mean(report['edge_rms_before_px']):.2f} -> "
          f"{np.mean(report['edge_rms_after_px']):.2f} px")
    print(f'-> {out}, {full_path}, {compare_path}, {report_path}')


if __name__ == '__main__':
    main()
