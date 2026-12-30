# Wykresy: cechy uczestników, IT, wiek, porównanie AUC
import json, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
exec(open('wykresy.py').read().split('# 1. ROC')[0])   # styl i dane
R = pd.read_csv('out/czynniki_grupy.csv'); T = json.load(open('out/czynniki_testy.json'))['testy']
P = pd.read_csv('out/osoby_metryki.csv')
lab = {'glosniki':'głośniki','2':'dobrze (2)','1':'trochę (1)','0':'wcale (0)','tak':'tak','nie':'nie'}
# 10. Trafność według cech
fig, ax = plt.subplots(figsize=(9.2, 7.4))
y = 0; yt, yl = [], []
for f in R.czynnik.unique():
    sub = R[R.czynnik == f]
    p = T[f]['acc']
    ax.text(0.30, y, f"{f}  (p = {p:.2f})".replace('.', ','), fontweight='bold', fontsize=10, va='center', color=TXT)
    y -= 1
    for _, r in sub.iterrows():
        col = BLUE if p < .05 else GRAY
        hi_=min(r.hi,1.0); ax.errorbar(r.acc, y, xerr=[[r.acc - r.lo], [hi_ - r.acc]], fmt='o', color=col, ms=7, capsize=3, lw=1.8)
        ax.text(min(r.hi,1.0) + .012, y, f"{r.acc*100:.0f}%  (n={r.n})", va='center', fontsize=9, color=TXT)
        yt.append(y); yl.append(lab.get(str(r.grupa), str(r.grupa)))
        y -= 1
    y -= .5
ax.axvline(.5, color=GRAY, ls='--', lw=1); MEAN = P.acc.mean(); ax.axvline(MEAN, color=BLUE, lw=1, alpha=.4)
ax.text(MEAN, .9, f'średnia {MEAN*100:.0f}%', color=BLUE, fontsize=8.5, ha='center')
ax.text(.5, .9, 'zgadywanie', color=TXT2, fontsize=8.5, ha='center')
ax.set_yticks(yt, yl); ax.set_xlim(.3, 1.08); ax.set_ylim(y + .5, 1.4)
ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.grid(axis='y', visible=False)
ax.set_xlabel('Trafność uczestnika (średnia, 95% CI)')
ax.set_title('Kto lepiej rozpoznaje klony? Istotne: związek z IT i doświadczenie z podejrzanym telefonem')
fig.text(0.02, -0.01, 'Niebieskie: różnica między grupami istotna (p < 0,05; Mann–Whitney / Kruskal–Wallis). Szare: nieistotna.', fontsize=8.5, color=TXT2)
fig.savefig(OUT + '10_czynniki_trafnosc.png'); plt.close(fig)

# 11. IT i wariant
d = dl
fig, axes = plt.subplots(1, 2, figsize=(9.6, 4.2), sharey=True)
for ax, (fk, title) in zip(axes, [(1, 'Klony wykryte (trafienia)'), (0, 'Prawdziwe uznane za AI (fałszywe alarmy)')]):
    for k, (v, colr, lb) in enumerate([('N', BLUE, 'Neutralne (N)'), ('SE', ORANGE, 'Socjotechnika (SE)')]):
        vals = [d[(d.it == g) & (d.wariant == v) & (d.fake == fk)].resp_ai.mean() for g in ['tak', 'nie']]
        b = ax.bar(np.arange(2) + (k - .5) * .4, vals, .38, color=colr, label=lb)
        bar_labels(ax, b, dy=.012)
    ax.set_xticks([0, 1], [f'IT (n={int((P.it=="tak").sum())})', f'spoza IT (n={int((P.it=="nie").sum())})']); ax.set_title(title, fontsize=11)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); ax.grid(axis='x', visible=False)
axes[0].set_ylim(0, 1.05)
h,l=axes[0].get_legend_handles_labels(); fig.legend(h,l,loc='upper center',ncol=2,bbox_to_anchor=(.5,.97))
fig.suptitle('Osoby z IT nie dają się „przestawić” presji; osoby spoza IT tak', fontsize=12, fontweight='bold', y=1.06)
fig.tight_layout(); fig.savefig(OUT + '11_IT_x_wariant.png'); plt.close(fig)

# 12. Wiek: trafność i pewność
d['wiek3'] = d.wiek.replace({'35–49': '35+', '50–64': '35+'})
order = ['18–24', '25–34', '35+']
fig, axes = plt.subplots(1, 2, figsize=(9.4, 4))
a = [P[P.wiek3 == g].acc.mean() for g in order]; n = [int((P.wiek3 == g).sum()) for g in order]
b = axes[0].bar(range(3), a, .55, color=BLUE, alpha=1)
for bb, (v, nn) in zip(b, zip(a, n)):
    axes[0].text(bb.get_x() + bb.get_width()/2, v + .015, f"{v*100:.0f}%\n(n={nn})", ha='center', fontsize=9)
axes[0].set_ylim(0, 1); axes[0].axhline(.5, color=GRAY, ls='--', lw=1)
axes[0].yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0)); axes[0].set_title('Trafność', fontsize=11)
pw = [d[d.wiek3 == g].pewnosc.mean() for g in order]
b = axes[1].bar(range(3), pw, .55, color=GRAY)
for bb, v in zip(b, pw):
    axes[1].text(bb.get_x() + bb.get_width()/2, v + .05, f"{v:.2f}".replace('.', ','), ha='center', fontsize=9)
axes[1].set_ylim(1, 5); axes[1].set_title('Deklarowana pewność (1–5)', fontsize=11)
for ax in axes: ax.set_xticks(range(3), order); ax.grid(axis='x', visible=False); ax.set_xlabel('Wiek')
from scipy import stats as _st
_r = _st.spearmanr(P.wiek.map({'18–24':0,'25–34':1,'35–49':2,'50–64':3}), P.acc)
fig.suptitle(f'Najstarsi trafiają najsłabiej, a są najbardziej pewni siebie (ρ wiek–trafność = {_r.statistic:.2f}, p = {_r.pvalue:.2f}; 35+ to tylko 4 osoby)'.replace('.', ',').replace('-', '−'), fontsize=12, fontweight='bold', y=1.03)
fig.tight_layout(); fig.savefig(OUT + '12_wiek.png'); plt.close(fig)

# 13. AUC i EER ludzi i detektorów
names = ['Ludzie –\npojedyncza ocena', 'Ludzie –\ngłos większości', 'AASIST\n(2022)', 'W2V2-AASIST\n(2022)', 'DF Arena 500M\n(2025)']
auc = [DET['Ludzie']['AUC_trial'], DET['Ludzie']['AUC_nagrania'], DET['AASIST']['AUC'], DET['W2V2-AASIST']['AUC'], DET['DF Arena 500M']['AUC']]
cols = [BLUE, BLUE, ORANGE, AQUA, VIOLET]
fig, ax = plt.subplots(figsize=(9.4, 4.3))
b = ax.bar(range(5), auc, .58, color=cols)
for bb, v in zip(b, auc):
    ax.text(bb.get_x() + bb.get_width()/2, v + .012, f"{v:.2f}".replace('.', ','), ha='center', fontsize=10)
ax.axhline(.5, color=GRAY, ls='--', lw=1); ax.text(-0.45, .51, 'losowo (0,5)', fontsize=8.5, color=TXT2, ha='left', va='bottom')
ax.set_xticks(range(5), names, fontsize=9); ax.set_ylim(0, 1.1); ax.set_ylabel('AUC (1 = idealnie, 0,5 = losowo)')
ax.grid(axis='x', visible=False)
ax.set_title('Ludzie vs detektory na tych samych 48 nagraniach (AUC)')
fig.savefig(OUT + '13_auc_ludzie_detektory.png'); plt.close(fig)
print('ok')
