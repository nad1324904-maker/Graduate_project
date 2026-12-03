import json
from pathlib import Path
import cv2
import numpy as np
import align
from locate_components import find_board
from check_orientation import inspect_orientation
ref=cv2.imread('ffi/board.jpg')
gold=cv2.imread('ffi/board_ok.jpg')
cs=json.load(open('config.json'))['components']
oc=[c for c in cs if c['type'] in ('ic','led7')]
out=Path('ffi/verification/new_cases');out.mkdir(parents=True,exist_ok=True)
ga,gh,gi=align.align_to_reference(ref,gold,components=cs)
def quad(img):
    sc=1000/img.shape[1];small=cv2.resize(img,None,fx=sc,fy=sc)
    _,cnt=find_board(small)
    for eps in (.01,.015,.02,.025,.03,.04,.05):
        p=cv2.approxPolyDP(cnt,eps*cv2.arcLength(cnt,True),True).reshape(-1,2)
        if len(p)==4:break
    if len(p)!=4:return align.board_quad(img)
    p=p.astype(np.float32);c=p.mean(0)
    p=p[np.argsort(np.arctan2(p[:,1]-c[1],p[:,0]-c[0]))]
    return np.roll(p,-int(np.argmin(p.sum(1))),axis=0)/sc
for name in ('IC1','IC2'):
    im=cv2.imread('ffi/'+name+'.jpg')
    a,h,i=align.align_to_reference(ref,im,components=cs)
    print(name,'direct',i,flush=True)
    candidates=[('old',h),('quad',cv2.getPerspectiveTransform(quad(im),quad(ref)))]
    ba,bh,bi=align.align_to_reference(gold,im)
    print(name,'to_gold',bi,flush=True)
    if bh is not None:candidates.append(('bridge',gh@bh))
    for ww in (1000,1400):
        a,h,i=align._align_features_only(gold,im,work_w=ww)
        print(name,'gold_sift',ww,i,flush=True)
        if a is not None:candidates.append(('gold_sift'+str(ww),gh@h))
    for method,h in candidates:
        for step in ('base','rois'):
            if step=='rois':
                rr=align.refine_with_rois(ref,im,h,cs)
                if rr is None:continue
                h=rr[0];print('anchors',rr[1],flush=True)
            a=cv2.warpPerspective(im,h,(ref.shape[1],ref.shape[0]))
            score=align.alignment_score(ref,a)
            rs=inspect_orientation(ref,a,oc,{'ok':score>.4},ga,gi)
            print(name,method,step,score,rs,flush=True)
            cv2.imwrite(str(out/(name+'_'+method+'_'+step+'.jpg')),align.draw_check(ref,a,cs))
