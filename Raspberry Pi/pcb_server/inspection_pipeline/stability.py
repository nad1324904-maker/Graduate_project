"""Headless position/motion gate, using successive and anchored real frames."""
import math
import cv2
import numpy as np


def live_board_box(frame):
    """Light, low/moderate-saturation PCB on the current dark blue conveyor background.

    Use a small kernel at preview scale; the legacy 41px kernel changes the
    detected board footprint substantially when applied at different resolutions.
    """
    scale=min(1.,640/frame.shape[1])
    small=cv2.resize(frame,None,fx=scale,fy=scale)
    hsv=cv2.cvtColor(small,cv2.COLOR_BGR2HSV)
    mask=cv2.inRange(hsv,(0,0,80),(50,200,255))
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None,0.
    hull=cv2.convexHull(max(contours,key=cv2.contourArea))
    if cv2.contourArea(hull)<.15*small.shape[0]*small.shape[1]:
        return None,0.
    box=cv2.boundingRect(hull)
    rectangularity=cv2.contourArea(hull)/max(1,box[2]*box[3])
    return tuple(int(round(v/scale)) for v in box),rectangularity


class StabilityGate:
    def __init__(self, seconds=4, max_gap=.25, mean_limit=2., changed_limit=.01):
        if not 3 <= seconds <= 5:
            raise ValueError('Stable interval must be 3 to 5 seconds')
        self.seconds=seconds
        self.max_gap=max_gap
        self.mean_limit=mean_limit
        self.changed_limit=changed_limit
        self.reset()

    def reset(self):
        self.previous=None
        self.anchor=None
        self.started=None
        self.last_time=None

    @staticmethod
    def difference(a,b):
        d=cv2.absdiff(a,b)
        return float(d.mean()),float((d>10).mean())

    def update(self, frame, now, position_ok, quality_ok=True):
        if not math.isfinite(now) or (self.last_time is not None and now<=self.last_time):
            self.reset()
            return dict(ready=False,elapsed=0.,reason='TIMESTAMP_ERROR')
        if not position_ok or not quality_ok:
            self.reset()
            return dict(ready=False,elapsed=0.,reason='PLACE_BOARD' if not position_ok else 'IMAGE_QUALITY')
        g=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        g=cv2.resize(g,(320,max(1,round(g.shape[0]*320/g.shape[1]))))
        g=cv2.GaussianBlur(g,(5,5),1.2)
        gap=self.last_time is not None and now-self.last_time>self.max_gap
        first=self.previous is None or self.previous.shape!=g.shape or gap
        if first:
            self.anchor=g.copy()
            self.previous=g
            self.started=now
            self.last_time=now
            return dict(ready=False,elapsed=0.,reason='FRAME_GAP' if gap else 'STABILIZING')
        mean,changed=self.difference(self.previous,g)
        drift,drift_changed=self.difference(self.anchor,g)
        moving=(mean>self.mean_limit or changed>self.changed_limit or
                drift>1.5*self.mean_limit or drift_changed>2*self.changed_limit)
        if moving:
            self.started=now
            self.anchor=g.copy()
        self.previous=g
        self.last_time=now
        elapsed=now-self.started
        return dict(ready=not moving and elapsed>=self.seconds,elapsed=elapsed,
                    reason='MOVING' if moving else 'STABILIZING',
                    frame_mean=mean,changed_fraction=changed,anchor_mean=drift)


def board_in_guide(frame, guide):
    """Visual placement proxy, not a replacement for the unwired physical sensor."""
    x,y,w,h=guide
    box,rectangularity=live_board_box(frame)
    if box is None:
        return False,None
    bx,by,bw,bh=box
    cx,cy=bx+bw/2,by+bh/2
    inter=max(0,min(x+w,bx+bw)-max(x,bx))*max(0,min(y+h,by+bh)-max(y,by))
    ok=(.90<=bw/w<=1.06 and .90<=bh/h<=1.06 and
        abs(cx-(x+w/2))<=.03*w and abs(cy-(y+h/2))<=.03*h and
        inter/max(1,bw*bh)>=.97 and rectangularity>=.75)
    return bool(ok),(int(bx),int(by),int(bw),int(bh))


def frame_quality(crop, min_sharpness=20):
    gray=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    if gray.shape[1]>480:
        gray=cv2.resize(gray,(480,max(1,round(gray.shape[0]*480/gray.shape[1]))))
    sharpness=float(cv2.Laplacian(gray,cv2.CV_64F).var())
    saturation=float((gray>=250).mean())
    contrast=float(np.percentile(gray,95)-np.percentile(gray,5))
    return sharpness>=min_sharpness and saturation<=.20 and contrast>=20,dict(
        sharpness=sharpness,saturated_fraction=saturation,contrast=contrast)
