import json
from pathlib import Path
import cv2
import numpy as np
import align
from check_presence import load_components,check_presence,prep,roi_score
from check_orientation import _dot_side

ref=cv2.imread('ffi/board.jpg')
comps=load_components('config.json')
out=Path('ffi/verification/alignment_fix')
for name in ('board_ok.jpg','test.jpg','thieu_tro.png'):
    img=cv2.imread('ffi/'+name)
    a,H,info=align.align_to_reference(ref,img)
    rg,ag=prep(ref),prep(a)
    src,dst=[],[]
    print('\n',name,'before',info,flush=True)
    for c in comps:
        if c['type'] in ('ic','led7'):continue
        x,y,w,h=c['roi']
        score,shift=roi_score(rg,ag,c['roi'],pad_frac=.35,min_pad=12)
        print(c['name'],round(score,3),shift,flush=True)
        if score < .35:continue
        dst.append([x+w/2,y+h/2])
        src.append([x+w/2+shift[0],y+h/2+shift[1]])
    src,dst=np.float32(src),np.float32(dst)
    for kind in ('affine','homography'):
        if kind=='affine':
            m,mask=cv2.estimateAffine2D(src,dst,method=cv2.RANSAC,ransacReprojThreshold=18)
            if m is not None:m=np.vstack((m,[0,0,1]))
        else:m,mask=cv2.findHomography(src,dst,cv2.RANSAC,18)
        if m is None:continue
        b=cv2.warpPerspective(img,m@H,(ref.shape[1],ref.shape[0]))
        score=align.alignment_score(ref,b)
        rs=check_presence(ref,b,comps)
        print(kind,'inliers',mask.ravel().tolist(),'score',score,'missing',[r['name'] for r in rs if not r['present']],flush=True)
        print('U1 dot',_dot_side(b,next(c['roi'] for c in comps if c['name']=='U1')),flush=True)
        cv2.imwrite(str(out/(Path(name).stem+'_roi_'+kind+'.png')),align.draw_check(ref,b,comps))
