import cv2
import numpy as np
from pathlib import Path
im=cv2.imread('ffi/test.jpg');h,w=im.shape[:2];sc=900/w
s=cv2.resize(im,None,fx=sc,fy=sc,interpolation=cv2.INTER_AREA)
hsv=cv2.cvtColor(s,cv2.COLOR_BGR2HSV)
out=Path('ffi/verification/distortion');out.mkdir(parents=True,exist_ok=True)
for sat,val in ((20,100),(30,100),(20,120),(30,120),(40,110)):
    m=cv2.inRange(hsv,(0,sat,val),(35,255,255)) | cv2.inRange(hsv,(160,sat,val),(180,255,255))
    m[:int(.07*m.shape[0])]=0;m[int(.94*m.shape[0]):]=0
    m[:,:int(.16*m.shape[1])]=0;m[:,int(.88*m.shape[1]):]=0
    m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    cnt=max(cs,key=cv2.contourArea);hull=cv2.convexHull(cnt)
    for eps in (.01,.02,.03,.04,.05):
        q=cv2.approxPolyDP(hull,eps*cv2.arcLength(hull,True),True)
        if len(q)==4:break
    v=s.copy();cv2.drawContours(v,[cnt],-1,(0,255,0),2);cv2.drawContours(v,[q],-1,(0,0,255),2)
    cv2.imwrite(str(out/f'mask_{sat}_{val}.jpg'),v)
    print(sat,val,'area',cv2.contourArea(cnt),'corners',q.reshape(-1,2).tolist(),flush=True)
    if sat!=30 or val!=100:continue
    points=cnt.reshape(-1,2).astype(float)/sc
    corners=q.reshape(-1,2).astype(float)/sc
    c=corners.mean(0);corners=corners[np.argsort(np.arctan2(corners[:,1]-c[1],corners[:,0]-c[0]))]
    corners=np.roll(corners,-np.argmin(corners.sum(1)),axis=0)
    center=np.array([w/2,h/2]);f=max(w,h)
    groups=[]
    for j in (0,2):
        p0,p1=corners[j],corners[(j+1)%4];v=p1-p0;le=np.linalg.norm(v)
        t=(points-p0)@v/(le*le);d=np.abs(np.cross(v,points-p0)/le)
        groups.append(points[(t>.12)&(t<.88)&(d<.06*le)])
    def correct(p,k):
        v=(p-center)/f;r2=(v*v).sum(axis=1)
        return center+v*f/(1+k*r2[:,None])
    def errors(k):
        rs=[]
        for g in groups:
            p=correct(g,k);p-=p.mean(0);_,_,vt=np.linalg.svd(p,full_matrices=False)
            d=p@vt[-1];rs.append(float(np.sqrt(np.mean(d*d))))
        return rs
    ks=np.linspace(-2,.3,461);best=min(ks,key=lambda k:np.mean(errors(k)))
    print('division',best,'errors',errors(0),errors(best),flush=True)
    yy,xx=np.indices((h,w),dtype=np.float32);dx=(xx-center[0])/f;dy=(yy-center[1])/f
    rr=dx*dx+dy*dy;factor=2/(1+np.sqrt(1-4*best*rr))
    fixed=cv2.remap(im,(center[0]+dx*f*factor).astype(np.float32),(center[1]+dy*f*factor).astype(np.float32),cv2.INTER_LINEAR)
    cv2.imwrite(str(out/'probe_fixed.jpg'),cv2.rotate(fixed,cv2.ROTATE_90_CLOCKWISE))
    qu=correct(corners,best).astype(np.float32);print('corrected corners',qu.tolist())
    bw=int((np.linalg.norm(qu[1]-qu[0])+np.linalg.norm(qu[2]-qu[3]))/2)
    bh=int((np.linalg.norm(qu[3]-qu[0])+np.linalg.norm(qu[2]-qu[1]))/2)
    px,py=int(.15*bw),int(.15*bh)
    dest=np.float32([[px,py],[px+bw,py],[px+bw,py+bh],[px,py+bh]])
    hm=cv2.getPerspectiveTransform(qu,dest)
    flat=cv2.warpPerspective(fixed,hm,(bw+2*px,bh+2*py))
    cv2.imwrite(str(out/'probe_rectified.jpg'),cv2.rotate(flat,cv2.ROTATE_90_CLOCKWISE))
