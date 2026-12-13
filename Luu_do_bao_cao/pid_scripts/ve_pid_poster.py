"""Ve 1 anh 2x2 (poster): vi tri dat / thuc te cua 4 truc voi bo PID da chon (chuong 6).
Chay: py -3.11 ve_pid_poster.py  -> Luu_do_bao_cao/Poster_PID_4_truc.png"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *

G1=groups('J1',tol=9,verbose=False)
G2=groups('J2',keep=lambda m: m['R'][m['b']][1]<0 and m['R'][m['a']][2]<0,verbose=False)
G3=groups('J3',keep=lambda m: not ((m['kp'],m['ki'],m['kd'])==(10.5,1.5,0.05) and m['db']!=10),verbose=False)
GZ=groups('Z',mindist=40,verbose=False)
# (tieu de, nhom lan chay cua bo PID, lan chay dem ve, don vi, thoi gian ve)
P=[('Khớp J1',G1[(8.5,0.1,0.03)],0,'°',3.5),
   ('Khớp J2',G2[(6.5,0.05,0.08)],0,'°',4.5),
   ('Khớp J3',G3[(10.5,1.5,0.05)],0,'°',6),
   ('Trục Z',GZ[(8.2,0.05,0.05)],-4,'mm',11)]

plt.rcParams['font.size']=15
fig,axs=plt.subplots(2,2,figsize=(16,10),dpi=300)
for ax,(name,L,k,unit,dur) in zip(axs.flat,P):
    m=L[k]; R,a=m['R'],m['a']
    I=[q for q in range(m['nxt']) if R[a][0]-0.3<=R[q][0]<=R[a][0]+dur]; T=[R[q][0]-R[a][0] for q in I]
    ax.plot(T,[R[q][2] for q in I],'--',color='#2878dc',lw=2.6,label='Vị trí đặt')
    ax.plot(T,[R[q][3] for q in I],color='#f07535',lw=2.0,label='Vị trí thực tế')
    fe=st.mean(metrics(x)['fe'] for x in L)  # trung binh cac lan chay, khop bang chuong 6
    up=R[m['b']][1]>R[a][2]  # di len -> goc duoi phai trong; di xuong -> goc duoi trai trong
    ax.set_title('%s  (Kp %s; Ki %s; Kd %s)'%(name,vc(m['kp']),vc(m['ki']),vc(m['kd'])),fontsize=18,fontweight='bold',loc='left')
    ax.text(0.97 if up else 0.03,0.05,('Sai số bám lớn nhất: %.2f %s\n(trung bình %d lần chạy)'%(fe,unit,len(L))).replace('.',','),transform=ax.transAxes,ha='right' if up else 'left',va='bottom',fontsize=14,color='#444')
    ax.set_xlabel('Thời gian (s)'); ax.set_ylabel('Vị trí (%s)'%unit)
    from matplotlib.ticker import FuncFormatter
    for a_ in (ax.xaxis,ax.yaxis): a_.set_major_formatter(FuncFormatter(lambda v,_:('%g'%v).replace('.',',').replace('-','−')))
    ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]
    ax.legend(frameon=False,loc='upper left' if up else 'upper right')
fig.tight_layout(h_pad=2.5,w_pad=3)
fig.savefig(OUT+'Poster_PID_4_truc.png'); plt.close(fig)
print('saved',OUT+'Poster_PID_4_truc.png')
