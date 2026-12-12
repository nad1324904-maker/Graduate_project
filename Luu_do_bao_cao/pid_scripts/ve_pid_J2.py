"""Ve bo hinh khao sat PID truc J2 tu Du_lieu_PID. Chay: py -3.11 ve_pid_J2.py"""
import sys,os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from pid_lib import *
# chi lay cac lan chay 90 do trong khoang -5 <-> -95 (bo cac lan chay sang phia +85)
G=groups('J2',keep=lambda m: m['R'][m['b']][1]<0 and m['R'][m['a']][2]<0)
table(G)
err_overlay(G,[(8.5,0,0),(8.5,0,0.02),(8.5,0,0.06),(8.5,0,0.08)],'Hinh_PID_J2_anh_huong_Kd.png',dur=4.5)
err_overlay(G,[(8.5,0.05,0.08),(6.5,0.05,0.08)],'Hinh_PID_J2_anh_huong_Kp.png',dur=4.5)
r=model_check([('J1',groups('J1',tol=9,verbose=False)),('J2',G)],'Hinh_PID_kiem_chung_Kd_v_Kp_J1_J2.png'); print('corr J1+J2 = %.3f'%r)
L=[m for m in G[(6.5,0.05,0.08)] if '160937' in m['file']]
chosen3(L,'Hinh_PID_J2_bo_chon_6.5_0.05_0.08.png',dur=4.5,leg=None,legloc='lower right')
