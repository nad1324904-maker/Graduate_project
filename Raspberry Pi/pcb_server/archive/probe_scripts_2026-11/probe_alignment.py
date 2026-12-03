import json
from pathlib import Path
import cv2
import numpy as np
import align
from locate_components import find_board
from check_presence import check_presence, load_components
from check_orientation import locate_body, _dot_side

ref=cv2.imread('ffi/board.jpg')
cs=load_components('config.json')
out=Path('ffi/verification/alignment_fix')
out.mkdir(exist_ok=True)

def quad(img):
    sc=1000/img.shape[1]
    small=cv2.resize(img,None,fx=sc,fy=sc,interpolation=cv2.INTER_AREA)
    _,cnt=find_board(small)
    for eps in (.01,.015,.02,.025,.03,.04,.05):
        p=cv2.approxPolyDP(cnt,eps*cv2.arcLength(cnt,True),True).reshape(-1,2)
        if len(p)==4:
            b=p.astype(np.float32)
            c=b.mean(0)
            b=b[np.argsort(np.arctan2(b[:,1]-c[1],b[:,0]-c[0]))]
            return np.roll(b,-int(np.argmin(b.sum(1))),axis=0)/sc
    return align.board_quad(img)

rows=[]
for name in ('board.jpg','board_ok.jpg','test.jpg','thieu_tro.png'):
    img=cv2.imread('ffi/'+name)
    old,H,info=align.align_to_reference(ref,img)
    print('\n',name,'OLD',info,flush=True)
    qr,qn=quad(ref),quad(img)
    candidates=[('old',H)]
    Hq=cv2.getPerspectiveTransform(qn,qr)
    candidates.append(('quad',Hq))
    r=align.refine_with_features(ref,img,Hq)
    if r: candidates.append(('quad_features',r[0]))
    r=align.refine_ecc(ref,img,Hq)
    if r: candidates.append(('quad_ecc',r[0]))
    for ww in (1000,1400,1800):
        direct,hd,di=align._align_features_only(ref,img,work_w=ww)
        print('direct',ww,di,flush=True)
        if direct is not None: candidates.append(('direct_'+str(ww),hd))
    for method,hm in candidates:
        a=cv2.warpPerspective(img,hm,(ref.shape[1],ref.shape[0]))
        score=align.alignment_score(ref,a)
        rs=check_presence(ref,a,cs)
        missing=[r['name'] for r in rs if not r['present']]
        dots=[(c['name'],_dot_side(a,c['roi'])) for c in cs if c['type']=='ic']
        print(method,'score',score,'missing',missing,'dots',dots,flush=True)
        rows.append({'image':name,'method':method,'score':score,'missing':missing,'presence':rs})
        cv2.imwrite(str(out/(Path(name).stem+'_'+method+'.png')),align.draw_check(ref,a,cs))
(out/'probe.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
