import cv2, json
import numpy as np
from align import align_to_reference
from check_orientation import _prep

ref = cv2.imread('ffi/board.jpg')
c = next(c for c in json.load(open('config.json'))['components'] if c['name']=='U2')
x,y,w,h = c['roi']
nx,ny,nw,nh = c['notch_roi']
T = _prep(ref)[ny:ny+nh,nx:nx+nw]
for name in ('board.jpg','test.jpg','thieu_tro.png'):
    img=cv2.imread('ffi/'+name)
    a,_,info=align_to_reference(ref,img) if name!='board.jpg' else (ref,None,{})
    g=_prep(a)
    print(name)
    for side,ya,yb,t in [('top',y-int(.1*h),y+int(.45*h),T),('bottom',y+int(.55*h),y+h+int(.15*h),cv2.rotate(T,cv2.ROTATE_180))]:
        xa,xb=nx-int(.15*w),nx+nw+int(.15*w)
        win=g[ya:yb,xa:xb]
        response=cv2.matchTemplate(win,t,cv2.TM_CCOEFF_NORMED)
        _,score,_,loc=cv2.minMaxLoc(response)
        print(side,score,(xa+loc[0],ya+loc[1]))
        tile=cv2.cvtColor(win.astype(np.uint8),cv2.COLOR_GRAY2BGR)
        cv2.rectangle(tile,loc,(loc[0]+nw,loc[1]+nh),(0,255,0),1)
        cv2.imwrite('ffi/verification/probe_'+name.split('.')[0]+'_'+side+'.png',tile)
