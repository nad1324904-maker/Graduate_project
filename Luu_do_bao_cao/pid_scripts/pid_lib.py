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
            out.append(dict(ax=ax,kp=float(kp),ki=float(ki),kd=float(kd),db=int(db),R=R,a=a,b=b,nxt=nxt,dist=abs(R[b][1]-R[a][2]),file=f))
    return out
def metrics(m):
    R,a,b,nxt=m['R'],m['a'],m['b'],m['nxt']; tgt=R[b][1]; d=1 if tgt>R[a][2] else -1
    vmax=max(abs(R[k][5]) for k in range(a,b+1))
    cr=[k for k in range(a,b) if abs(abs(R[k][5])-vmax)<1e-3]
    cr=cr[len(cr)//4:]  # skip transient
    lag=sum(abs(R[k][4]) for k in cr)/len(cr) if cr else None
    return dict(fe=max(abs(R[k][4]) for k in range(a,b+1)),os=max([0]+[d*(R[j][3]-tgt) for j in range(b+1,nxt)]),
        ef=abs(R[min(nxt-1,b+50)][4]) if nxt-1>=b else None,lag=lag,vmax=vmax,rest=R[nxt-1][0]-R[b][0])

# ================= ham ve dung chung cho moi truc =================
import statistics as st
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family']='Times New Roman'; plt.rcParams['font.size']=11
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')+os.sep
COLORS=['#2878dc','#f07535','#1ab68d','#9b59b6','#c0392b']
vc=lambda x:('%g'%x).replace('.',',')
def groups(ax,mindist=80,keep=None,tol=0.25,verbose=True):
    """Gom cac lan chay theo bo PID. Lan chay nao co do tre khi chay deu lech > tol (25%) so voi trung vi cua bo
    thi bi loai: do la lan chay xay ra SAU lan Luu CSV truoc nhung TRUOC khi bam Apply bo moi (bi gan nham bo PID)."""
    G=defaultdict(list)
    for m in load():
        if m['ax']==ax and m['dist']>mindist and (keep is None or keep(m)): G[(m['kp'],m['ki'],m['kd'])].append(m)
    for k,L in G.items():
        lags=[metrics(m)['lag'] for m in L]
        if len(L)>=3:
            med=st.median(lags); ok=[m for m,l in zip(L,lags) if abs(l-med)<=tol*med]
            if verbose and len(ok)<len(L): print('  [loai %d lan chay gan nham] %s %s'%(len(L)-len(ok),ax,k))
            G[k]=ok
    return G
def table(G):
    s=lambda v:('%.3f'%st.mean(v)+(' ± %.3f'%st.stdev(v) if len(v)>1 else '')) if v else '-'
    print('Kp; Ki; Kd | n | FE max | vot lo | sai so cuoi')
    for k in sorted(G):
        X=[metrics(m) for m in G[k]]; f=lambda q:[x[q] for x in X if x[q] is not None]
        print('%s | %d | %s | %s | %s'%('; '.join(map(vc,k)),len(X),s(f('fe')),s(f('os')),s(f('ef'))))
def err_overlay(G,sets,fn,unit='°',dur=3.2,loc='lower right',anchor=None):
    fig,ax=plt.subplots(figsize=(6.9,3.1),dpi=200)
    for i,k in enumerate(sets):
        for j,m in enumerate(G[k]):
            R,a=m['R'],m['a']; s=1 if R[m['b']][1]<R[a][2] else -1
            I=[q for q in range(m['nxt']) if R[a][0]-0.3<=R[q][0]<=R[a][0]+dur]
            ax.plot([R[q][0]-R[a][0] for q in I],[s*R[q][4] for q in I],color=COLORS[i],lw=1,alpha=.85,
                    label=('Kp %s; Ki %s; Kd %s'%tuple(map(vc,k)))+(' (%d lần)'%len(G[k])) if j==0 else None)
    ax.axhline(0,color='#999',lw=.6); ax.set_xlabel('Thời gian t (s)'); ax.set_ylabel('Sai số bám (%s)'%unit)
    ax.legend(frameon=False,fontsize=9.5,loc=loc,bbox_to_anchor=anchor); ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]
    fig.tight_layout(); fig.savefig(OUT+fn); plt.close(fig)
def model_check(GS,fn,unit='°'):
    """GS: list (ten, G). Tra ve he so tuong quan."""
    import numpy as np
    fig,ax=plt.subplots(figsize=(4.6,3.6),dpi=200); X=[];Y=[]
    for i,(name,G) in enumerate(GS):
        xs=[];ys=[]
        for k,L in G.items():
            for m in L:
                x=metrics(m)
                if x['lag'] is None: continue
                xs.append(k[2]*x['vmax']/k[0]); ys.append(x['lag'])
        ax.scatter(xs,ys,s=18,color=COLORS[i],zorder=3,label=name,marker='os^D'[i]); X+=xs; Y+=ys
    mx=max(X+Y)*1.05; ax.plot([0,mx],[0,mx],'--',color='#999',lw=1,label='y = x')
    ax.set_xlabel('Kd·v/Kp (%s)'%unit); ax.set_ylabel('Sai số bám khi chạy đều, đo (%s)'%unit); ax.legend(frameon=False)
    ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]; fig.tight_layout(); fig.savefig(OUT+fn); plt.close(fig)
    return np.corrcoef(X,Y)[0,1]
def chosen3(L,fn,unit='°',vunit='°/s',dur=3.5,leg=(0.45,0.6),legloc='center'):
    fig,ax=plt.subplots(3,1,figsize=(6.9,6.0),dpi=200,sharex=True)
    for j,m in enumerate(L):
        R,a=m['R'],m['a']; I=[q for q in range(m['nxt']) if R[a][0]-0.3<=R[q][0]<=R[a][0]+dur]; T=[R[q][0]-R[a][0] for q in I]
        s=1 if R[m['b']][1]<R[a][2] else -1
        if j==0:
            ax[0].plot(T,[R[q][2] for q in I],'--',color='#2878dc',lw=1.4,label='Đặt'); ax[0].plot(T,[R[q][3] for q in I],color='#f07535',lw=1.1,label='Thực tế')
            ax[2].plot(T,[R[q][5] for q in I],'--',color='#2878dc',lw=1.4,label='Đặt'); ax[2].plot(T,[R[q][6] for q in I],color='#f07535',lw=1.1,label='Thực tế')
        ax[1].plot(T,[s*R[q][4] for q in I],lw=1,alpha=.85,label='Lần %d'%(j+1))
    ax[0].set_ylabel('Vị trí (%s)'%unit); ax[1].set_ylabel('Sai số bám (%s)'%unit); ax[2].set_ylabel('Vận tốc (%s)'%vunit); ax[2].set_xlabel('Thời gian t (s)')
    ax[0].legend(frameon=False,loc='best'); ax[1].legend(frameon=False,ncol=2,fontsize=9,loc=legloc,bbox_to_anchor=leg); ax[2].legend(frameon=False,loc='best')
    for x in ax: x.grid(alpha=.3); [x.spines[q].set_visible(False) for q in('top','right')]
    fig.tight_layout(); fig.savefig(OUT+fn); plt.close(fig)
