from pathlib import Path
import cv2
import numpy as np
import check_orientation as o
from align import align_to_reference

ref=cv2.imread('ffi/board.jpg')
comps=o.load_components('config.json',False)
c=next(c for c in comps if c['name']=='U2')
gold=align_to_reference(ref,cv2.imread('ffi/board_ok.jpg'),components=comps)[0]
images={name:align_to_reference(ref,cv2.imread('ffi/'+name),components=comps)[0]
        for name in ('test.jpg','thieu_tro.png')}
for name,img in images.items():
    bt,bn=o.locate_body(gold,c['roi']),o.locate_body(img,c['roi'])
    print(name,'body',bt,bn,flush=True)
    for mx in (.06,.1,.15,.24):
        for my in (.12,.18,.22):
            def interior(b):
                x,y,x1,y1=b;w,h=x1-x,y1-y
                return [int(x+mx*w),int(y+my*h),int(x1-mx*w),int(y1-my*h)]
            t,n=interior(bt),interior(bn)
            T=o._body_patch(gold,t,(120,200))
            N=o._body_patch(img,n,(120,200))
            # Mat do gradient va highpass de bo lech sang / be mat than IC.
            for method in ('gray','highpass','gradient'):
                def feature(g):
                    if method=='highpass':return g-cv2.GaussianBlur(g,(0,0),8)
                    if method=='gradient':return np.hypot(cv2.Sobel(g,cv2.CV_32F,1,0),cv2.Sobel(g,cv2.CV_32F,0,1))
                    return g
                a,b=feature(T),feature(N)
                s0=o._best_ncc(b,a);s180=o._best_ncc(b,cv2.rotate(a,cv2.ROTATE_180))
                print(mx,my,method,round(s0,3),round(s180,3),flush=True)
            if my==.12:
                cv2.imwrite('ffi/verification/alignment_fix/template_'+Path(name).stem+'_'+str(mx)+'.png',np.hstack([T,cv2.rotate(T,cv2.ROTATE_180),N]).astype(np.uint8))
