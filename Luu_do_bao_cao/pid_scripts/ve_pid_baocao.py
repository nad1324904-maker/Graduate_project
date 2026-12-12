"""Ve 9 hinh (Hinh 6.19-6.27) va in so lieu Bang 6.3-6.7 cho muc 6.2.3 cua thuyet minh.
Chay: py -3.11 ve_pid_baocao.py  (doc Du_lieu_PID, ghi hinh vao Luu_do_bao_cao/Hinh_6_xx_*.png)"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *

def ef5(m):
    """|sai so| sau 5 s ke tu khi quy dao ket thuc (hoac cuoi doan nghi neu nghi < 5 s)."""
    R,b,n=m['R'],m['b'],m['nxt']
    j=next((q for q in range(b,n) if R[q][0]-R[b][0]>=5),n-1)
    return abs(R[j][4])
def rows(G,sets,dec=3):
    out=[]
    for k in sets:
        L=G[k]; X=[metrics(m) for m in L]
        fmt=lambda v:(('%.'+str(dec)+'f')%st.mean(v)+(' ± '+('%.'+str(dec)+'f')%st.stdev(v) if len(v)>1 else '')).replace('.',',')
        typ='P'+('I' if k[1] else '')+('D' if k[2] else '')
        out.append([typ]+[vc(x) for x in k]+[str(len(L)),fmt([x['fe'] for x in X]),fmt([x['os'] for x in X]),fmt([ef5(m) for m in L])])
    for r in out: print(' | '.join(r))
    return out

# ---------------- J3 ----------------
G3=groups('J3',keep=lambda m: not ((m['kp'],m['ki'],m['kd'])==(10.5,1.5,0.05) and m['db']!=10))
S3=[(10.2,0,0),(10.2,0,0.05),(15.2,0,0.12),(10.5,0.1,0.05),(10.5,1.5,0.05),(10.5,3,0.05)]
print('== Bang 6.3 J3'); T3=rows(G3,S3)
err_overlay(G3,[(10.2,0,0.05),(10.5,0.1,0.05),(10.5,1.5,0.05),(10.5,3,0.05)],'Hinh_6_19_J3_anh_huong_Ki.png',dur=8,loc='lower right')
chosen3(G3[(10.5,1.5,0.05)],'Hinh_6_20_J3_bo_chon.png',dur=6,leg=None,legloc='lower right')
# ---------------- J1 ----------------
G1=groups('J1',tol=9,verbose=False)
S1=[(6.2,2.4,0.02),(8.2,0.4,0.02),(8.5,0.1,0.01),(8.5,0.1,0.03),(8.5,0.1,0.05),(8.5,1.2,0.05),(10.5,0.2,0.08),(10.5,0.2,0.15)]
print('== Bang 6.4 J1'); T1=rows(G1,S1)
err_overlay(G1,[(8.5,0.1,0.01),(8.5,0.1,0.03),(8.5,0.1,0.05),(10.5,0.2,0.15)],'Hinh_6_21_J1_anh_huong_Kd.png',dur=3.5)
chosen3(G1[(8.5,0.1,0.03)],'Hinh_6_22_J1_bo_chon.png')
# ---------------- J2 ----------------
G2=groups('J2',keep=lambda m: m['R'][m['b']][1]<0 and m['R'][m['a']][2]<0)
S2=[(8.5,0,0),(8.5,0,0.02),(8.5,0,0.06),(8.5,0.05,0.05),(8.5,0.05,0.08),(6.5,0.05,0.08)]
print('== Bang 6.5 J2'); T2=rows(G2,S2)
err_overlay(G2,[(8.5,0,0),(8.5,0,0.02),(8.5,0,0.06),(6.5,0.05,0.08)],'Hinh_6_23_J2_anh_huong_Kd.png',dur=4.5)
chosen3(G2[(6.5,0.05,0.08)],'Hinh_6_24_J2_bo_chon.png',dur=4.5,leg=None,legloc='lower right')
# ---------------- Z (d1) ----------------
GZ=groups('Z',mindist=40,verbose=False)
SZ=[(8.2,0,0),(8.2,0.05,0.05)]
print('== Bang 6.6 Z'); TZ=rows(GZ,SZ,dec=4)
err_overlay(GZ,SZ,'Hinh_6_25_Z_P_va_PID.png',unit='mm',dur=11,loc='center',anchor=(0.45,0.6))
chosen3(GZ[(8.2,0.05,0.05)][-4:],'Hinh_6_26_Z_bo_chon.png',unit='mm',vunit='mm/s',dur=11,leg=(0.45,0.6),legloc='center')
# ---------------- kiem chung Kd*v/Kp ----------------
r=model_check([('J1',G1),('J2',G2),('J3',G3)],'Hinh_6_27_kiem_chung_Kd_v_Kp.png'); print('corr J1+J2+J3 = %.3f'%r)
import json; json.dump(dict(J3=T3,J1=T1,J2=T2,Z=TZ,corr=r),open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'bang_pid.json'),'w',encoding='utf8'),ensure_ascii=False,indent=1)
