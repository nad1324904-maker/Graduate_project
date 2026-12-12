import sys,os,statistics as st; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *
AX=sys.argv[1]; MIN=float(sys.argv[2]) if len(sys.argv)>2 else 80
M=[m for m in load() if m['ax']==AX and m['dist']>MIN]
G=defaultdict(list)
for m in M: G[(m['kp'],m['ki'],m['kd'])].append(m)
s=lambda v:('%.3f'%st.mean(v)+('±%.3f'%st.stdev(v) if len(v)>1 else '')) if v else '-'
for k in sorted(G):
    X=[metrics(m) for m in G[k]]; f=lambda q:[x[q] for x in X if x[q] is not None]
    # ripple during cruise
    rp=[]
    for m in G[k]:
        R,a,b=m['R'],m['a'],m['b']; vmax=max(abs(R[q][5]) for q in range(a,b+1))
        cr=[q for q in range(a,b) if abs(abs(R[q][5])-vmax)<1e-3]; cr=cr[len(cr)//4:]
        d=[R[q+1][4]-R[q][4] for q in cr[:-1]]
        if len(d)>2: rp.append(st.pstdev(d))
    print('%-16s n=%d FE %s OS %s ef %s lag %s ripple %s dirs %s'%(k,len(X),s(f('fe')),s(f('os')),s(f('ef')),s(f('lag')),s(rp),[1 if m['R'][m['b']][1]>m['R'][m['a']][2] else -1 for m in G[k]]))
