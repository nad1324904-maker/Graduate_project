import json
import cv2
import numpy as np
from align import align_to_reference,_align_features_only
from check_orientation import _locate_body_h,locate_body
ref=cv2.imread('ffi/board.jpg');gold=cv2.imread('ffi/board_ok.jpg');im=cv2.imread('ffi/IC2.jpg')
cs=json.load(open('config.json'))['components'];roi=next(c['roi'] for c in cs if c['name']=='U1')
_,gh,_=align_to_reference(ref,gold,components=cs);_,bh,_=_align_features_only(gold,im)
a=cv2.warpPerspective(im,gh@bh,(ref.shape[1],ref.shape[0]))
X,Y,W,H=roi;px,py=int(.35*W),int(.35*H);x0,y0=X-px,Y-py;x1,y1=X+W+px,Y+H+py
crop=a[y0:y1,x0:x1];cv2.imwrite('ffi/verification/new_cases/U1_pins.jpg',crop)
for pv in (140,120):
    hsv=cv2.cvtColor(crop,cv2.COLOR_BGR2HSV)
    p=cv2.inRange(hsv,(0,0,pv),(180,90,255));p=cv2.morphologyEx(p,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    n,_,st,cen=cv2.connectedComponentsWithStats(p)
    co=[(*map(int,st[i,:]),*map(lambda x:round(float(x),1),cen[i])) for i in range(1,n) if max(60,.0005*W*H)<st[i,4]<4000 and .8<st[i,2]/max(1,st[i,3])<3.5]
    print(pv,'body',_locate_body_h(a,roi,.35,5,pv),'pins',sorted(co,key=lambda x:x[-1]),flush=True)
    cc=sorted(co,key=lambda cp:cp[-1]);hm=np.median([cp[3] for cp in cc]);groups=[];cur=[cc[0]]
    for cp in cc[1:]:
        if cp[-1]-np.mean([q[-1] for q in cur])<.8*hm:cur.append(cp)
        else:groups.append(cur);cur=[cp]
    groups.append(cur)
    print('hmed',hm,'groups', [[(cp[0],cp[4]) for cp in g] for g in groups])
print('locate',locate_body(a,roi))
