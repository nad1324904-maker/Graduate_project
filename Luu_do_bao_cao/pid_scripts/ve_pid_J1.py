import sys,os,statistics as st; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family']='Times New Roman'; plt.rcParams['font.size']=11
O=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')+os.sep
M=[m for m in load() if m['ax']=='J1' and m['dist']>80]
G=defaultdict(list)
for m in M: G[(m['kp'],m['ki'],m['kd'])].append(m)
vc=lambda x:('%g'%x).replace('.',',')
print('Kp Ki Kd n  FE  OS  ef  lag vmax')
for k in sorted(G):
    X=[metrics(m) for m in G[k]]
    f=lambda q:[x[q] for x in X if x[q] is not None]
    s=lambda v:'%.3f'%st.mean(v)+('±%.3f'%st.stdev(v) if len(v)>1 else '')
    print(k,len(X),s(f('fe')),s(f('os')),s(f('ef')),s(f('lag')),set(round(x['vmax']) for x in X))
def err_overlay(sets,fn,title=None,dur=3.2):
    fig,ax=plt.subplots(figsize=(6.9,3.1),dpi=200)
    C=['#2878dc','#f07535','#1ab68d','#9b59b6','#c0392b']
    for i,k in enumerate(sets):
        for j,m in enumerate(G[k]):
            R,a=m['R'],m['a']; s=1 if R[m['b']][1]<R[a][2] else -1
            I=[q for q in range(len(R)) if R[a][0]-0.3<=R[q][0]<=R[a][0]+dur]
            ax.plot([R[q][0]-R[a][0] for q in I],[s*R[q][4] for q in I],color=C[i],lw=1,alpha=.85,
                    label=('Kp %s; Ki %s; Kd %s'%tuple(map(vc,k)))+(' (%d lần)'%len(G[k])) if j==0 else None)
    ax.axhline(0,color='#999',lw=.6); ax.set_xlabel('Thời gian t (s)'); ax.set_ylabel('Sai số bám (°)')
    ax.legend(frameon=False,fontsize=9.5,loc='lower right'); ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]
    fig.tight_layout(); fig.savefig(O+fn)
err_overlay([(8.5,0.1,0.01),(8.5,0.1,0.03),(8.5,0.1,0.05)],'Hinh_PID_J1_anh_huong_Kd.png')
err_overlay([(8.5,0.1,0.05),(8.5,1.2,0.05),(6.2,2.4,0.02)],'Hinh_PID_J1_anh_huong_Ki.png',dur=6)
err_overlay([(10.5,0.2,0.08),(10.5,0.2,0.1),(10.5,0.2,0.15)],'Hinh_PID_J1_Kd_lon_dao_dong.png',dur=5)
# model check: lag vs Kd*v/Kp
fig,ax=plt.subplots(figsize=(4.6,3.6),dpi=200)
xs=[];ys=[]
for k,L in G.items():
    for m in L:
        x=metrics(m); pred=k[2]*x['vmax']/k[0]; xs.append(pred); ys.append(x['lag'])
ax.scatter(xs,ys,s=18,color='#2878dc',zorder=3); mx=max(xs+ys)*1.05; ax.plot([0,mx],[0,mx],'--',color='#999',lw=1,label='y = x')
ax.set_xlabel('Kd·v/Kp (°)'); ax.set_ylabel('Sai số bám khi chạy đều, đo (°)'); ax.legend(frameon=False)
ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]; fig.tight_layout(); fig.savefig(O+'Hinh_PID_J1_kiem_chung_Kd_v_Kp.png')
for a,b in zip(xs,ys): pass
import numpy as np; print('corr',np.corrcoef(xs,ys)[0,1], 'offset mean',np.mean(np.array(ys)-np.array(xs)))
# chosen 3-panel
L=G[(8.5,0.1,0.03)]
fig,ax=plt.subplots(3,1,figsize=(6.9,6.0),dpi=200,sharex=True)
for j,m in enumerate(L):
    R,a=m['R'],m['a']; I=[q for q in range(len(R)) if R[a][0]-0.3<=R[q][0]<=R[a][0]+3.5]; T=[R[q][0]-R[a][0] for q in I]
    s=1 if R[m['b']][1]<R[a][2] else -1
    if j==0:
        ax[0].plot(T,[R[q][2] for q in I],'--',color='#2878dc',lw=1.4,label='Đặt'); ax[0].plot(T,[R[q][3] for q in I],color='#f07535',lw=1.1,label='Thực tế')
        ax[2].plot(T,[R[q][5] for q in I],'--',color='#2878dc',lw=1.4,label='Đặt'); ax[2].plot(T,[R[q][6] for q in I],color='#f07535',lw=1.1,label='Thực tế')
    ax[1].plot(T,[s*R[q][4] for q in I],lw=1,alpha=.85,label='Lần %d'%(j+1))
ax[0].set_ylabel('Vị trí (°)'); ax[1].set_ylabel('Sai số bám (°)'); ax[2].set_ylabel('Vận tốc (°/s)'); ax[2].set_xlabel('Thời gian t (s)')
ax[0].legend(frameon=False,loc='upper right'); ax[1].legend(frameon=False,ncol=2,fontsize=9,loc='center',bbox_to_anchor=(0.45,0.6)); ax[2].legend(frameon=False,loc='upper right')
for x in ax: x.grid(alpha=.3); [x.spines[q].set_visible(False) for q in('top','right')]
fig.tight_layout(); fig.savefig(O+'Hinh_PID_J1_bo_chon_8.5_0.1_0.03.png')
