import csv,glob,os,re,datetime as dt
from collections import defaultdict
import os
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','Du_lieu_PID')+os.sep
def load():
    files=sorted(glob.glob(D+'trace_*_Kp*.csv'),key=lambda f:f[-19:])
    out=[];seen=[]
    for f in files:
        m=re.match(r'trace_(\w+?)_Kp([\d.]+)_Ki([\d.]+)_Kd([\d.]+)_DB(\d+)_(\d{8}_\d{6})\.csv',os.path.basename(f))
        ax,kp,ki,kd,db,ts=m.groups(); tsave=dt.datetime.strptime(ts,'%Y%m%d_%H%M%S').timestamp()
        R=[[float(x) for x in r] for r in list(csv.reader(open(f,encoding='utf-8-sig')))[1:]]
        mv=[i for i in range(len(R)) if abs(R[i][5])>1e-9]
        if not mv: continue
        S=[];s=mv[0]
        for a,b in zip(mv,mv[1:]):
            if b-a>1: S.append((s,a)); s=b
        S.append((s,mv[-1]))
        for k,(a,b) in enumerate(S):
            if a==0: continue  # cut at window start
            absT=tsave-(R[-1][0]-R[a][0])
            if any(x[0]==ax and abs(x[1]-absT)<1.5 for x in seen): continue
            seen.append((ax,absT))
            nxt=S[k+1][0] if k+1<len(S) else len(R)
            out.append(dict(ax=ax,kp=float(kp),ki=float(ki),kd=float(kd),R=R,a=a,b=b,nxt=nxt,dist=abs(R[b][1]-R[a][2]),file=f))
    return out
def metrics(m):
    R,a,b,nxt=m['R'],m['a'],m['b'],m['nxt']; tgt=R[b][1]; d=1 if tgt>R[a][2] else -1
    vmax=max(abs(R[k][5]) for k in range(a,b+1))
    cr=[k for k in range(a,b) if abs(abs(R[k][5])-vmax)<1e-3]
    cr=cr[len(cr)//4:]  # skip transient
    lag=sum(abs(R[k][4]) for k in cr)/len(cr) if cr else None
    return dict(fe=max(abs(R[k][4]) for k in range(a,b+1)),os=max([0]+[d*(R[j][3]-tgt) for j in range(b+1,nxt)]),
        ef=abs(R[min(nxt-1,b+50)][4]) if nxt-1>=b else None,lag=lag,vmax=vmax,rest=R[nxt-1][0]-R[b][0])
