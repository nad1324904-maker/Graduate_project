"""Read-only diagnosis of local ROI offsets after production alignment (P1 step 2).

For every image the production path is replayed (rotate 90 deg clockwise, then
AssemblyInspector.presence(), i.e. the same alignment and decision as run.py and
tcp_server.py).  Then for every ROI of the config the reference patch is matched
against the aligned image with the same preprocessing as check_presence:

  ncc_at_roi   - NCC with the ROI exactly where the config puts it (offset 0, 0)
  prod         - best NCC inside the production search window (roi_score default)
  wide         - best NCC inside a wider window (--pad, default 60 px), offset dx/dy

Nothing here feeds back into any decision; thresholds, ROI and windows of
Presence are untouched.  Outputs go to a NEW directory (refuses an existing one).

  python -B inspection_pipeline/diagnose_alignment.py --images DIR_OR_FILES... --out outputs/P1_x/set
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.check_presence import prep, roi_score  # noqa: E402
from inspection_pipeline.run import AssemblyInspector  # noqa: E402

PROD_PAD_FRAC, PROD_MIN_PAD = 0.10, 8      # roi_score defaults used by check_presence


def production_pad(roi):
    x, y, w, h = roi
    return int(max(PROD_MIN_PAD, PROD_PAD_FRAC * max(w, h)))


def ncc_at(ref_gray, new_gray, roi, dx=0, dy=0):
    """NCC of the reference ROI against the aligned image shifted by (dx, dy)."""
    H, W = ref_gray.shape
    x, y, w, h = roi
    if x < 0 or y < 0 or x + w > W or y + h > H:
        return None
    if x + dx < 0 or y + dy < 0 or x + dx + w > W or y + dy + h > H:
        return None
    tmpl = ref_gray[y:y + h, x:x + w]
    patch = new_gray[y + dy:y + dy + h, x + dx:x + dx + w]
    res = cv2.matchTemplate(patch, tmpl, cv2.TM_CCOEFF_NORMED)
    value = float(res[0, 0])
    return value if np.isfinite(value) else None


def overlap_fraction(box, other):
    x, y, w, h = box
    ox, oy, ow, oh = other
    ix = max(0, min(x + w, ox + ow) - max(x, ox))
    iy = max(0, min(y + h, oy + oh) - max(y, oy))
    return ix * iy / float(w * h)


def roi_offsets(ref_gray, new_gray, roi, wide_pad=60, others=()):
    """Offset diagnosis of one ROI; pure function of the two grey images."""
    pad = production_pad(roi)
    prod_ncc, (pdx, pdy) = roi_score(ref_gray, new_gray, roi)
    wide_ncc, (dx, dy) = roi_score(ref_gray, new_gray, roi, pad_frac=0, min_pad=wide_pad)
    x, y, w, h = roi
    best_box = [x + dx, y + dy, w, h]
    neighbour = max(((name, overlap_fraction(best_box, r)) for name, r in others),
                    key=lambda t: t[1], default=(None, 0.0))
    at_roi = ncc_at(ref_gray, new_gray, roi)
    return dict(
        ncc_at_roi=None if at_roi is None else round(at_roi, 3),
        prod_pad=pad, prod_ncc=round(prod_ncc, 3), prod_offset=[int(pdx), int(pdy)],
        prod_at_window_edge=bool(max(abs(pdx), abs(pdy)) >= pad),
        wide_pad=wide_pad, wide_ncc=round(wide_ncc, 3), offset=[int(dx), int(dy)],
        offset_max_axis=int(max(abs(dx), abs(dy))),
        best_xy=[int(x + dx), int(y + dy)],
        outside_prod_window=bool(max(abs(dx), abs(dy)) > pad),
        best_overlaps=neighbour[0] if neighbour[1] >= 0.25 else None,
        best_overlap_fraction=round(neighbour[1], 3))


def fit_affine_residual(points, offsets, exclude):
    """Least-squares affine offset field from the other ROIs; residual of the excluded ones.

    points/offsets: {name: (x, y)}; returns {name: [pred_dx, pred_dy, res_dx, res_dy]}.
    Needs >= 4 fitting points, otherwise returns {}.
    """
    fit = [n for n in points if n not in exclude]
    if len(fit) < 4:
        return {}
    A = np.array([[points[n][0], points[n][1], 1.0] for n in fit])
    B = np.array([offsets[n] for n in fit], dtype=float)
    coef, *_ = np.linalg.lstsq(A, B, rcond=None)
    out = {}
    for n in points:
        pred = np.array([points[n][0], points[n][1], 1.0]) @ coef
        res = np.array(offsets[n], dtype=float) - pred
        out[n] = [round(float(v), 1) for v in (*pred, *res)]
    return out


def draw(aligned, comps, rows, title, scale=3):
    vis = aligned.copy()
    for c in comps:
        r = rows[c['name']]
        x, y, w, h = c['roi']
        cx, cy = x + w // 2, y + h // 2
        dx, dy = r['offset']
        if r['wide_ncc'] < 0.5:
            col = (0, 0, 255)          # no convincing match anywhere in the wide window
        elif r['outside_prod_window']:
            col = (0, 140, 255)        # match exists but outside the production window
        else:
            col = (0, 200, 0)
        cv2.rectangle(vis, (x, y), (x + w, y + h), (200, 200, 200), 1)
        bx, by = r['best_xy']
        cv2.rectangle(vis, (bx, by), (bx + w, by + h), col, 2)
        cv2.arrowedLine(vis, (cx, cy), (cx + scale * dx, cy + scale * dy), col, 2, tipLength=.25)
        cv2.putText(vis, f"{c['name']} {dx:+d},{dy:+d} p{r['prod_ncc']:.2f} w{r['wide_ncc']:.2f}",
                    (x, max(20, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, .5, col, 2)
    cv2.rectangle(vis, (0, 0), (vis.shape[1], 40), (0, 0, 0), -1)
    cv2.putText(vis, title, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, .7, (0, 220, 255), 2)
    return vis


def collect_images(items):
    paths = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            found = sorted(p.rglob('capture.jpg')) or sorted(p.glob('*.jpg'))
            paths.extend(found)
        else:
            paths.append(p)
    return paths


def image_id(path):
    return path.parent.name if path.name == 'capture.jpg' else path.stem


def diagnose(ref, cfg, image, wide_pad=60):
    """Production presence + per-ROI offsets for one already-rotated image."""
    inspector = AssemblyInspector(ref, cfg)
    stage = inspector.presence(image)
    out = dict(presence_state=stage.state, presence_errors=stage.errors,
               alignment=stage.details.get('alignment'), rois={}, residual={})
    if inspector.aligned is None:
        return out, None
    rg, ng = prep(ref), prep(inspector.aligned)
    comps = cfg['components']
    decision = {r['name']: r for r in stage.details.get('results', [])}
    for c in comps:
        others = [(o['name'], o['roi']) for o in comps if o is not c]
        row = roi_offsets(rg, ng, c['roi'], wide_pad, others)
        if c['name'] in decision:
            d = decision[c['name']]
            row['presence'] = dict(present=d['present'], uncertain=d.get('uncertain'),
                                   method=d.get('presence_method'), score=d.get('score'))
        out['rois'][c['name']] = row
    # Affine field from well-matched ROIs other than R4/R5 -> are R4/R5 explained by it?
    good = {n: r for n, r in out['rois'].items() if r['wide_ncc'] >= 0.6}
    centres = {c['name']: (c['roi'][0] + c['roi'][2] / 2, c['roi'][1] + c['roi'][3] / 2)
               for c in comps if c['name'] in good}
    out['residual'] = fit_affine_residual(centres, {n: good[n]['offset'] for n in centres},
                                          exclude=('R4', 'R5'))
    out['residual_fit_on'] = sorted(n for n in centres if n not in ('R4', 'R5'))
    return out, inspector.aligned


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--images', nargs='+', required=True, help='Files or folders (capture.jpg or *.jpg)')
    ap.add_argument('--config', type=Path, default=ROOT / 'inspection_pipeline/config_raw.json')
    ap.add_argument('--out', type=Path, required=True, help='NEW directory for this diagnosis')
    ap.add_argument('--pad', type=int, default=60, help='Wide search half-window in px (diagnosis only)')
    ap.add_argument('--no-images', action='store_true', help='Skip debug overlays')
    a = ap.parse_args(argv)
    cfg = json.loads(a.config.read_text(encoding='utf-8'))
    raw = cv2.imread(str(ROOT / cfg['reference']))
    if raw is None:
        ap.error('Cannot read reference')
    ref = cv2.rotate(raw, cv2.ROTATE_90_CLOCKWISE)
    paths = collect_images(a.images)
    if not paths:
        ap.error('No input images')
    inputs = {p.resolve() for p in paths}
    if any(a.out.resolve() == p.parent for p in inputs):
        ap.error('Output directory must differ from input folders')
    a.out.mkdir(parents=True, exist_ok=False)
    report = dict(config=str(a.config), reference=cfg['reference'], wide_pad=a.pad,
                  transform='rotate_90_clockwise + AssemblyInspector.presence alignment', images={})
    for path in paths:
        img = cv2.imread(str(path))
        if img is None:
            report['images'][image_id(path)] = dict(path=str(path), error='cannot read')
            continue
        res, aligned = diagnose(ref, cfg, cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE), a.pad)
        res['path'] = str(path)
        report['images'][image_id(path)] = res
        r4, r5 = res['rois'].get('R4', {}), res['rois'].get('R5', {})
        print(image_id(path), res['presence_state'], res['presence_errors'][:3],
              'R4', r4.get('offset'), r4.get('prod_ncc'), r4.get('wide_ncc'),
              'R5', r5.get('offset'), r5.get('prod_ncc'), r5.get('wide_ncc'), flush=True)
        if aligned is not None and not a.no_images:
            title = f"{image_id(path)} {res['presence_state']} align={res['alignment']['score']} (mui ten x3)"
            vis = draw(aligned, cfg['components'], res['rois'], title)
            cv2.imwrite(str(a.out / f'{image_id(path)}.jpg'), vis, [cv2.IMWRITE_JPEG_QUALITY, 85])
    (a.out / 'roi_offsets.json').write_text(json.dumps(report, indent=1, ensure_ascii=False),
                                            encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
