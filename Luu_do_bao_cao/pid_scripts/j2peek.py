import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams['font.family']='Times New Roman'; plt.rcParams['font.size']=11
M=[m for m in load() if m['ax']=='J2' and m['dist']>80]
G=defaultdict(list)
for m in M: G[(m['kp'],m['ki'],m['kd'])].append(m)
for k in [(8.5,0.05,0.05),(8.5,0,0.02),(8.5,0,0)]:
    for m in G[k]: x=metrics(m); print(k,'FE %.3f OS %.3f ef %.4f lag %.3f rest %.1f'%(x['fe'],x['os'],x['ef'],x['lag'],x['rest']),os.path.basename(m['file'])[-19:])
fig,ax=plt.subplots(figsize=(6.9,3.2),dpi=200); C=['#2878dc','#f07535','#1ab68d','#9b59b6','#c0392b']
for i,k in enumerate([(8.5,0,0),(8.5,0,0.02),(8.5,0.05,0.05),(8.5,0.05,0.08)]):
    for j,m in enumerate(G[k]):
        R,a=m['R'],m['a']; s=1 if R[m['b']][1]<R[a][2] else -1
        I=[q for q in range(len(R)) if R[a][0]-0.3<=R[q][0]<=R[a][0]+5]
        ax.plot([R[q][0]-R[a][0] for q in I],[s*R[q][4] for q in I],color=C[i],lw=1,alpha=.85,label=str(k) if j==0 else None)
ax.legend(frameon=False,fontsize=9); ax.grid(alpha=.3); fig.tight_layout(); fig.savefig(r'C:/Users/NGUYEN ANH DUNG/AppData/Local/Temp/claude/3416dbf241133dfa/0097368f-db36-4540-a98a-c84c23000b41/scratchpad/fig/j2peek.png')
