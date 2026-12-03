import json
from pathlib import Path
import cv2
import check_orientation as o
from align import align_to_reference
from check_presence import check_presence, load_components

out = Path('ffi/verification')
out.mkdir(exist_ok=True)
ref = cv2.imread('ffi/board.jpg')
comps = o.load_components('config.json')
baseline = {}
for name in ('board.jpg', 'test.jpg', 'thieu_tro.png'):
    img = cv2.imread('ffi/' + name)
    aligned, _, info = align_to_reference(ref, img)
    print(name, info, flush=True)
    results = []
    for c in comps:
        r = o.check_ic(ref, ref, aligned, c, True, True) if c['type'] == 'ic' else o.check_led(ref, aligned, c)
        r['name'] = c['name']
        print(r, flush=True)
        results.append(r)
        x, y, w, h = c['roi']
        px, py = int(.2*w), int(.2*h)
        crop = aligned[y-py:y+h+py, x-px:x+w+px].copy()
        if 'notch_roi' in c:
            nx, ny, nw, nh = c['notch_roi']
            cv2.rectangle(crop, (nx-x+px, ny-y+py), (nx+nw-x+px, ny+nh-y+py), (0,255,0), 1)
        cv2.imwrite(str(out / (Path(name).stem + '_' + c['name'] + '.png')), crop)
    presence = check_presence(ref, aligned, load_components('config.json'))
    print('missing', [r['name'] for r in presence if not r['present']], flush=True)
    baseline[name] = {'align': info, 'orientation': results, 'presence': presence}
(out / 'baseline.json').write_text(json.dumps(baseline, indent=2), encoding='utf-8')
