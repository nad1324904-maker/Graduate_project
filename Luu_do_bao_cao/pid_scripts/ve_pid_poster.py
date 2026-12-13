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
    ax.text(0.03,0.95 if up else 0.05,('Sai số bám lớn nhất: %.2f %s\n(trung bình %d lần chạy)'%(fe,unit,len(L))).replace('.',','),transform=ax.transAxes,ha='left',va='top' if up else 'bottom',fontsize=14,color='#444')
    ax.set_xlabel('Thời gian (s)'); ax.set_ylabel('Vị trí (%s)'%unit)
    from matplotlib.ticker import FuncFormatter
    for a_ in (ax.xaxis,ax.yaxis): a_.set_major_formatter(FuncFormatter(lambda v,_:('%g'%v).replace('.',',').replace('-','−')))
    ax.grid(alpha=.3); [ax.spines[x].set_visible(False) for x in('top','right')]
    # khung phong to quanh thoi diem sai so bam lon nhat (lan chay dang ve)
    from mpl_toolkits.axes_grid1.inset_locator import mark_inset
    J=[q for q in I if R[a][0]<=R[q][0]<=R[m['b']][0]]
    qm=max(J,key=lambda q:abs(R[q][4])); e=abs(R[qm][4])
    sl=abs(R[qm+20][2]-R[qm-20][2])/(R[qm+20][0]-R[qm-20][0])  # toc do doan do (don vi/s)
    w=12*e/sl; t0=R[qm][0]-R[a][0]
    K=[q for q in I if t0-w/2<=R[q][0]-R[a][0]<=t0+w/2]
    ins=ax.inset_axes([0.56,0.1,0.4,0.43] if up else [0.56,0.47,0.4,0.43])
    ins.plot([R[q][0]-R[a][0] for q in K],[R[q][2] for q in K],'--',color='#2878dc',lw=2.6)
    ins.plot([R[q][0]-R[a][0] for q in K],[R[q][3] for q in K],color='#f07535',lw=2.0)
    ys=[R[q][c] for q in K for c in (2,3)]; pad=(max(ys)-min(ys))*0.08
    ins.set_xlim(t0-w/2,t0+w/2); ins.set_ylim(min(ys)-pad,max(ys)+pad)
    ins.tick_params(labelsize=11); ins.grid(alpha=.3)
    for a_ in (ins.xaxis,ins.yaxis): a_.set_major_formatter(FuncFormatter(lambda v,_:('%g'%round(v,3)).replace('.',',').replace('-','−')))
    ins.set_title('Phóng to',fontsize=13,color='#444')
    mark_inset(ax,ins,loc1=2,loc2=4,fc='none',ec='#888',lw=1)
H,Lb=axs[0,0].get_legend_handles_labels()
fig.legend(H,Lb,loc='upper center',ncol=2,frameon=False,fontsize=17)
CAP='Đáp ứng bám quỹ đạo vị trí của bốn trục robot SCARA với bộ thông số PID đã chỉnh định'
SO_HINH=''  # vd 'Hình 5. ' neu poster danh so hinh
fig.text(0.5,0.012,SO_HINH+CAP,ha='center',va='bottom',fontsize=19,style='italic')
fig.tight_layout(h_pad=2.5,w_pad=3,rect=(0,0.045,1,0.95))
fig.savefig(OUT+'Poster_PID_4_truc.png'); plt.close(fig)
print('saved',OUT+'Poster_PID_4_truc.png')
