"""Ve Hinh 4.21: khong gian lam viec robot SCARA (ti le 1:1). Chay: py -3.11 ve_khong_gian_lam_viec.py"""
import numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 11, 'mathtext.fontset': 'stix'})
L0, L1, L2 = 180.0, 180.0, 85.0
Q1, Q2 = np.radians(92), np.radians(95)
def fk(q1, q2):
    return L0 + L1*np.cos(q1) + L2*np.cos(q1+q2), L1*np.sin(q1) + L2*np.sin(q1+q2)
n = 400
# bien vung lam viec: cung ngoai (q2=0), cung dau tren (q1=+92, q2 quet), cung trong (q2 = +-95), cung dau duoi
t = np.linspace(-Q1, Q1, n)
outer = fk(t, 0*t)
capU = fk(Q1+0*t, np.linspace(0, Q2, n))
rmin = np.hypot(*[a - b for a, b in zip(fk(0, Q2), (L0, 0))])
off = np.arctan2(L2*np.sin(Q2), L1 + L2*np.cos(Q2))
a = np.linspace(Q1 + off, -(Q1 + off), n)
inner = (L0 + rmin*np.cos(a), rmin*np.sin(a))
capD = fk(-Q1+0*t, np.linspace(-Q2, 0, n))
X = np.concatenate([outer[0], capU[0], inner[0], capD[0]]); Y = np.concatenate([outer[1], capU[1], inner[1], capD[1]])
fig, ax = plt.subplots(figsize=(6.6, 6.2))
ax.fill(X, Y, color='#2878dc', alpha=0.18, lw=0); ax.plot(np.append(X, X[0]), np.append(Y, Y[0]), color='#1f5fa8', lw=1.4)
c = np.linspace(0, 2*np.pi, 400)
for r in (rmin, L1+L2):
    ax.plot(L0 + r*np.cos(c), r*np.sin(c), '--', color='0.55', lw=0.8)
ax.plot([0, L0], [0, 0], 'ko', ms=4)
ax.annotate('O$_0$ (trục Z)', (0, 0), xytext=(-8, -16), textcoords='offset points', ha='center')
ax.annotate('J1', (L0, 0), xytext=(0, -16), textcoords='offset points', ha='center')
ang = np.radians(35)
ax.annotate('', xy=(L0 + 265*np.cos(ang), 265*np.sin(ang)), xytext=(L0, 0), arrowprops=dict(arrowstyle='->', color='#1f5fa8'))
ax.text(L0 + 150*np.cos(ang) - 16*np.sin(ang), 150*np.sin(ang) + 16*np.cos(ang), '$r_{max}$ = 265 mm', rotation=35, color='#1f5fa8', ha='center', va='center')
ang = np.radians(205)
ax.annotate('', xy=(L0 + rmin*np.cos(ang), rmin*np.sin(ang)), xytext=(L0, 0), arrowprops=dict(arrowstyle='->', color='0.25'))
ax.text(L0 + 120*np.cos(ang) - 16*np.sin(ang), 120*np.sin(ang) + 16*np.cos(ang), '$r_{min}$ ≈ 192 mm', rotation=25, color='0.25', ha='center', va='center')
pts = [('Gắp', 156.3, -261.9), ('Đạt', 351.8, -103.2), ('Lỗi 1', 369.1, 45.9), ('Lỗi 2', 361.1, 190.9)]
for i, (nm, x, y) in enumerate(pts):
    ax.plot(x, y, 's' if i == 0 else 'o', color='#f07535', ms=6, zorder=5)
    ax.annotate(nm, (x, y), xytext=(8, 4) if i else (-30, -16), textcoords='offset points', color='#c0392b')
ax.annotate('', xy=(445, -325), xytext=(0, -325), arrowprops=dict(arrowstyle='<->', color='k', lw=0.9))
ax.text(222, -318, 'Tầm với lớn nhất từ trục Z: 445 mm', ha='center', va='bottom')
ax.text(-95, 300, 'Vùng tô màu: không gian làm việc (J1: ±92°, J2: ±95°)\nĐiểm cam: vị trí gắp và ba khay đặt', va='top', fontsize=10)
ax.set_aspect('equal'); ax.set_xlim(-110, 470); ax.set_ylim(-345, 310)
ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig('Hinh_4_21_khong_gian_lam_viec.png', dpi=200)
print('saved, rmin=%.1f, off=%.1f deg' % (rmin, np.degrees(off)))
