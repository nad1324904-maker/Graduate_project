"""Ve Hinh 6.32: thoi gian chu trinh cac luot AUTO hoan toan tu dong.

Lay tu UI/data/history/*.csv cac luot: che do AUTO, robot dat PCB vao khay,
ket qua do Raspberry Pi tu ket luan (bo cac luot "ket qua chon tay").
Chay: py -3.11 Luu_do_bao_cao/ve_thoi_gian_chu_trinh.py
"""
import csv
import os

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HIST = os.path.join(ROOT, 'UI', 'data', 'history')
NGAY = ['2026-12-03', '2026-12-04', '2026-12-08', '2026-12-09', '2026-12-12', '2026-12-13']
OUT = os.path.join(ROOT, 'Luu_do_bao_cao', 'Hinh_6_32_thoi_gian_chu_trinh.png')

rows = []
for ngay in NGAY:
    with open(os.path.join(HIST, ngay + '.csv'), encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if (r['source'] == 'AUTO' and (r['robot'] or '').startswith('Khay')
                    and 'chọn tay' not in r['note']):
                rows.append((r['result'], float(r['cycle_s'])))

STYLE = {
    'ĐẠT': dict(color='#2b78db', hatch=''),
    'LỖI 1': dict(color='#f07a35', hatch='//'),
    'LỖI 2': dict(color='#1fb58f', hatch='.'),
}

plt.rcParams.update({'font.family': 'Times New Roman', 'font.size': 12,
                     'hatch.color': 'white', 'hatch.linewidth': 1.5})
fig, ax = plt.subplots(figsize=(9.3, 4.6), dpi=200)
ax.axhspan(30, 60, color='#ececec', zorder=0)
ax.axhline(30, ls='--', color='#666', lw=1.3, zorder=1)
ax.axhline(60, ls='--', color='#666', lw=1.3, zorder=1)

x = list(range(1, len(rows) + 1))
for i, (kq, t) in zip(x, rows):
    st = STYLE[kq]
    ax.bar(i, t, width=0.7, color=st['color'], hatch=st['hatch'], edgecolor='white',
           linewidth=0, zorder=2)
    if t > 60:
        ax.text(i, t + 1.2, f'{t:.1f}'.replace('.', ','), ha='center', va='bottom',
                fontsize=10)

ax.set_xlim(0.3, len(rows) + 0.7)
ax.set_ylim(0, 85)
ax.set_yticks([0, 20, 30, 40, 60, 80])
ax.set_xticks(x)
ax.tick_params(axis='x', labelsize=9.5)
ax.set_xlabel('Lượt chạy AUTO hoàn thành (theo thứ tự thời gian)', fontsize=14)
ax.set_ylabel('Thời gian chu trình (s)', fontsize=14)
for s in ('top', 'right'):
    ax.spines[s].set_visible(False)

handles = [Patch(facecolor=STYLE[k]['color'], hatch=STYLE[k]['hatch'], edgecolor='white', label=k)
           for k in STYLE]
handles.append(Patch(facecolor='#ececec', edgecolor='#666', ls='--', label='Mục tiêu 30–60 s'))
ax.legend(handles=handles, ncol=4, loc='lower center', bbox_to_anchor=(0.5, 1.0),
          frameon=False, fontsize=12, handlelength=3)

fig.tight_layout()
fig.savefig(OUT)
ts = [t for _, t in rows]
print(OUT, len(rows), 'luot, TB', round(sum(ts) / len(ts), 1), 's,',
      sum(30 <= t <= 60 for t in ts), 'luot trong 30-60 s')
