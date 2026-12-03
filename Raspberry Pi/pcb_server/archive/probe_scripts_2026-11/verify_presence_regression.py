import json
from pathlib import Path
import cv2
from align import align_to_reference
from check_presence import check_presence, load_components

base = json.loads(Path('ffi/verification/baseline.json').read_text())
ref = cv2.imread('ffi/board.jpg')
comps = load_components('config.json')
rows = []
for name in base:
    aligned, _, info = align_to_reference(ref, cv2.imread('ffi/' + name))
    results = check_presence(ref, aligned, comps)
    assert results == base[name]['presence'], name
    rows.append({'image': name, 'exact_presence_match': True, 'align': info, 'results': results})
    print(name, 'presence exact match: 16/16', flush=True)
Path('ffi/verification/presence_regression.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
