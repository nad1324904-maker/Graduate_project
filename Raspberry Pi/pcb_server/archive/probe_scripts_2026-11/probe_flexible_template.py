import cv2
import numpy as np
import check_orientation as o
from align import align_to_reference

ref=cv2.imread('ffi/board.jpg')
comps=o.load_components('config.json',False)
c=next(c for c in comps if c['name']=='U2')
gold=align_to_reference(ref,cv2.imread('ffi/board_ok.jpg'),components=comps)[0]
bt=o.locate_body(gold,c['roi'])
T=o._body_patch(gold,bt,(160,280))
for name in ('board_ok.jpg','test.jpg','thieu_tro.png'):
    img=align_to_reference(ref,cv2.imread('ffi/'+name),components=comps)[0]
    bn=o.locate_body(img,c['roi'])
    N=o._body_patch(img,bn,(160,280))
    for my in (.2,.25,.3):
        tmpl=T[int(my*280):int((1-my)*280),16:144]
        win=N[28:252,:]
        for method in ('gray','highpass'):
            def feature(g):
                return g if method=='gray' else g-cv2.GaussianBlur(g,(0,0),8)
            t,n=feature(tmpl),feature(win)
            scores=[]
            for flip in (False,True):
                tt=cv2.rotate(t,cv2.ROTATE_180) if flip else t
                scs=[]
                for scale in (.8,.9,1.,1.1,1.2):
                    ts=cv2.resize(tt,None,fx=scale,fy=scale)
                    scs.append((o._best_ncc(n,ts),scale))
                scores.append(max(scs))
            print(name,my,method,scores,flush=True)
